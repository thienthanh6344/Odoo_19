# -*- coding: utf-8 -*-
from datetime import datetime, time
from dateutil.relativedelta import relativedelta
from odoo import models, fields, api, _


class EventPerformanceDashboard(models.Model):
    _name = 'event.performance.dashboard'
    _description = 'Event and Expo Performance Data Provider'
    _auto = False

    @api.model
    def _format_vnd(self, amount):
        if amount is None:
            return "0 ₫"
        try:
            return f"{amount:,.0f} ₫".replace(",", ".")
        except Exception:
            return f"{amount} ₫"

    @api.model
    def _format_compact_vnd(self, amount):
        """Định dạng rút gọn (VD: 1.5 tỷ ₫, 850 tr ₫, 45k ₫)"""
        if not amount:
            return "0 ₫"
        try:
            val = float(amount)
            if abs(val) >= 1e9:
                return f"{val / 1e9:.2f} tỷ ₫"
            elif abs(val) >= 1e6:
                return f"{val / 1e6:.1f} tr ₫"
            elif abs(val) >= 1e3:
                return f"{int(val / 1e3)}k ₫"
            return f"{int(val)} ₫"
        except Exception:
            return f"{amount} ₫"

    @api.model
    def get_filter_options(self):
        """Lấy danh sách các tùy chọn bộ lọc cho Event Dashboard"""
        events = self.env['sgt.event'].search_read(
            [],
            ['id', 'name', 'code', 'location', 'date_start', 'state'],
            order='date_start desc, id desc'
        )

        salespersons = self.env['res.users'].search_read(
            [('share', '=', False)],
            ['id', 'name']
        )

        # Lấy các quốc gia có lead
        countries = self.env['res.country'].search_read(
            [],
            ['id', 'name', 'code'],
            order='name asc'
        )

        return {
            'events': events,
            'salespersons': salespersons,
            'countries': countries,
            'current_user': {
                'id': self.env.user.id,
                'name': self.env.user.name,
            }
        }

    @api.model
    def _get_period_date_range(self, period, custom_from=None, custom_to=None):
        """Tính toán khoảng ngày theo kỳ được chọn"""
        now = datetime.now()
        today = now.date()

        if period == 'today':
            date_from = today
            date_to = today
        elif period == 'this_week':
            date_from = today - relativedelta(days=today.weekday())
            date_to = date_from + relativedelta(days=6)
        elif period == 'last_month':
            first_this_month = today.replace(day=1)
            last_prev_month = first_this_month - relativedelta(days=1)
            date_from = last_prev_month.replace(day=1)
            date_to = last_prev_month
        elif period == 'this_quarter':
            quarter = (today.month - 1) // 3 + 1
            date_from = datetime(today.year, 3 * quarter - 2, 1).date()
            date_to = (date_from + relativedelta(months=3)) - relativedelta(days=1)
        elif period == 'this_year':
            date_from = datetime(today.year, 1, 1).date()
            date_to = datetime(today.year, 12, 31).date()
        elif period == 'custom' and custom_from and custom_to:
            try:
                date_from = fields.Date.from_string(custom_from)
                date_to = fields.Date.from_string(custom_to)
            except Exception:
                date_from = datetime(today.year, 1, 1).date()
                date_to = datetime(today.year, 12, 31).date()
        elif period == 'all':
            date_from = None
            date_to = None
        else: # Mặc định: this_year
            date_from = datetime(today.year, 1, 1).date()
            date_to = datetime(today.year, 12, 31).date()

        return date_from, date_to

    @api.model
    def get_dashboard_data(self, filters=None):
        """
        Phương thức RPC chính gom và tính toán toàn bộ dữ liệu KPI, So sánh Events,
        Chi phí, ROI và Drill-down cho Event Performance Dashboard.
        """
        filters = filters or {}
        event_filter = filters.get('event_id', 'all')
        user_filter = filters.get('user_id', 'all')
        country_filter = filters.get('country_id', 'all')
        period = filters.get('period', 'all')

        date_from, date_to = self._get_period_date_range(
            period,
            filters.get('date_from'),
            filters.get('date_to')
        )

        SgtEvent = self.env['sgt.event']
        CrmLead = self.env['crm.lead']

        # -------------------------------------------------------------
        # XÂY DỰNG DOMAIN LỌC CRM.LEAD
        # -------------------------------------------------------------
        lead_domain = []

        # Lọc ngày tháng tạo lead
        if date_from and date_to:
            dt_start = datetime.combine(date_from, time.min)
            dt_end = datetime.combine(date_to, time.max)
            lead_domain += [('create_date', '>=', dt_start), ('create_date', '<=', dt_end)]

        # Lọc Nhân viên
        if user_filter and user_filter != 'all':
            lead_domain.append(('user_id', '=', int(user_filter)))

        # Lọc Quốc gia
        if country_filter and country_filter != 'all':
            lead_domain.append(('country_id', '=', int(country_filter)))

        # Lọc Event cụ thể nếu chọn
        selected_event = None
        if event_filter and event_filter != 'all':
            e_id = int(event_filter)
            selected_event = SgtEvent.browse(e_id)
            if selected_event.exists():
                # Lọc theo sgt_event_id HOẶC text name
                lead_domain += ['|', ('sgt_event_id', '=', e_id), '|', ('sgt_event', '=', selected_event.name), ('x_event', '=', selected_event.name)]
        else:
            # Nếu xem tất cả event: Lọc những lead có gắn event_id hoặc có tên event
            lead_domain += ['|', ('sgt_event_id', '!=', False), '|', ('sgt_event', '!=', False), ('x_event', '!=', False)]

        leads = CrmLead.with_context(active_test=False).search(lead_domain)

        # -------------------------------------------------------------
        # 1. TÍNH TOÁN CÁC CHỈ SỐ KPI CARDS
        # -------------------------------------------------------------
        total_leads = len(leads)

        # Contacts mới thu hút (Unique partners hoặc email)
        partners = leads.mapped('partner_id').filtered(lambda p: p)
        total_contacts = len(partners)

        # Cơ hội mở (Pipeline đang xử lý)
        open_leads = leads.filtered(lambda l: l.active and l.probability < 100 and (not l.stage_id or not l.stage_id.is_won))
        open_deals_count = len(open_leads)
        open_pipeline_val = sum(open_leads.mapped('expected_revenue'))

        # Won Deals (Đã chốt thành công)
        won_leads = leads.filtered(lambda l: l.active and (l.probability == 100 or (l.stage_id and l.stage_id.is_won)))
        won_count = len(won_leads)
        won_revenue = sum(won_leads.mapped('expected_revenue'))

        # Lost Deals
        lost_leads = leads.filtered(lambda l: not l.active)
        lost_count = len(lost_leads)

        # Tỷ lệ chuyển đổi % (Conversion Rate)
        conversion_rate = round((won_count / total_leads) * 100, 1) if total_leads > 0 else 0.0

        # Tính tổng chi phí tổ chức (Cost)
        if selected_event and selected_event.exists():
            total_cost = selected_event.cost or 0.0
            total_budget = selected_event.budget or 0.0
            event_title = selected_event.name
            event_location = selected_event.location or '---'
            event_dates = f"{selected_event.date_start or '---'} đến {selected_event.date_end or '---'}"
        else:
            all_events = SgtEvent.search([])
            total_cost = sum(all_events.mapped('cost'))
            total_budget = sum(all_events.mapped('budget'))
            event_title = "Tất Cả Sự Kiện & Hội Chợ"
            event_location = f"{len(all_events)} sự kiện tổng hợp"
            event_dates = "Toàn bộ thời gian"

        # Yêu cầu nâng cao: Lợi nhuận ròng & ROI %
        net_profit = won_revenue - total_cost
        roi = round(((won_revenue - total_cost) / total_cost) * 100, 1) if total_cost > 0 else (100.0 if won_revenue > 0 else 0.0)
        cpl = round(total_cost / total_leads, 0) if total_leads > 0 else 0.0
        cpa = round(total_cost / won_count, 0) if won_count > 0 else 0.0

        kpis = [
            {
                'id': 'kpi_leads',
                'label': 'Tổng Số Leads',
                'value': f"{total_leads} Leads",
                'full_value': f"{total_leads} leads thu thập",
                'subtext': f"{total_contacts} liên hệ khách hàng",
                'icon': 'fa-users',
                'bg_class': 'kpi-navy',
                'badge': 'Thu hút',
                'badge_class': 'badge-primary',
                'drill_model': 'crm.lead',
                'drill_name': f"Danh Sách Leads: {event_title}",
                'drill_domain': lead_domain,
            },
            {
                'id': 'kpi_pipeline',
                'label': 'Pipeline Cơ Hội Mở',
                'value': self._format_compact_vnd(open_pipeline_val),
                'full_value': self._format_vnd(open_pipeline_val),
                'subtext': f"{open_deals_count} cơ hội đang xúc tiến",
                'icon': 'fa-filter',
                'bg_class': 'kpi-blue',
                'badge': 'Đang mở',
                'badge_class': 'badge-info',
                'drill_model': 'crm.lead',
                'drill_name': f"Cơ Hội Đang Mở: {event_title}",
                'drill_domain': lead_domain + [('active', '=', True), ('probability', '<', 100)],
            },
            {
                'id': 'kpi_won',
                'label': 'Doanh Thu Chốt Thắng',
                'value': self._format_compact_vnd(won_revenue),
                'full_value': self._format_vnd(won_revenue),
                'subtext': f"{won_count} hợp đồng / deals chốt",
                'icon': 'fa-trophy',
                'bg_class': 'kpi-emerald',
                'badge': 'Thắng',
                'badge_class': 'badge-success',
                'drill_model': 'crm.lead',
                'drill_name': f"Deal Chốt Thắng: {event_title}",
                'drill_domain': lead_domain + [('active', '=', True), '|', ('stage_id.is_won', '=', True), ('probability', '=', 100)],
            },
            {
                'id': 'kpi_conversion',
                'label': 'Tỷ Lệ Chuyển Đổi',
                'value': f"{conversion_rate}%",
                'full_value': f"{conversion_rate}% chuyển đổi thành công",
                'subtext': f"{won_count} thắng / {total_leads} leads",
                'icon': 'fa-pie-chart',
                'bg_class': 'kpi-teal',
                'badge': 'Hiệu quả',
                'badge_class': 'badge-success',
                'drill_model': 'crm.lead',
                'drill_name': f"Cơ Hội Chuyển Đổi: {event_title}",
                'drill_domain': lead_domain,
            },
            {
                'id': 'kpi_cost',
                'label': 'Chi Phí Tổ Chức',
                'value': self._format_compact_vnd(total_cost),
                'full_value': self._format_vnd(total_cost),
                'subtext': f"Ngân sách: {self._format_compact_vnd(total_budget)}",
                'icon': 'fa-money',
                'bg_class': 'kpi-rose',
                'badge': 'Chi phí',
                'badge_class': 'badge-danger',
                'drill_model': 'sgt.event',
                'drill_name': f"Thông Tin Chi Phí: {event_title}",
                'drill_domain': [('id', '=', selected_event.id)] if selected_event else [],
            },
            {
                'id': 'kpi_net_profit',
                'label': 'Lợi Nhuận Ròng (Net)',
                'value': self._format_compact_vnd(net_profit),
                'full_value': self._format_vnd(net_profit),
                'subtext': 'Doanh thu trừ Chi phí thực tế',
                'icon': 'fa-line-chart',
                'bg_class': 'kpi-green' if net_profit >= 0 else 'kpi-rose',
                'badge': 'Lợi nhuận' if net_profit >= 0 else 'Thâm hụt',
                'badge_class': 'badge-success' if net_profit >= 0 else 'badge-danger',
                'drill_model': 'crm.lead',
                'drill_name': f"Doanh Thu & Chi Phí: {event_title}",
                'drill_domain': lead_domain,
            },
            {
                'id': 'kpi_roi',
                'label': 'Chỉ Số ROI (%)',
                'value': f"{roi:+.1f}%",
                'full_value': f"ROI: {roi:+.1f}%",
                'subtext': f"CPL: {self._format_compact_vnd(cpl)} / lead",
                'icon': 'fa-percent',
                'bg_class': 'kpi-amber',
                'badge': 'Hoàn vốn' if roi >= 0 else 'Chưa đạt',
                'badge_class': 'badge-warning',
                'drill_model': 'sgt.event',
                'drill_name': f"Hiệu Suất Đầu Tư ROI: {event_title}",
                'drill_domain': [('id', '=', selected_event.id)] if selected_event else [],
            },
            {
                'id': 'kpi_cpa',
                'label': 'Chi Phí / Khách (CPA)',
                'value': self._format_compact_vnd(cpa),
                'full_value': self._format_vnd(cpa),
                'subtext': f"CPL: {self._format_compact_vnd(cpl)} / lead",
                'icon': 'fa-calculator',
                'bg_class': 'kpi-purple',
                'badge': 'Chi phí chốt',
                'badge_class': 'badge-info',
                'drill_model': 'crm.lead',
                'drill_name': f"Khách Hàng Đã Chốt: {event_title}",
                'drill_domain': lead_domain + [('active', '=', True), '|', ('stage_id.is_won', '=', True), ('probability', '=', 100)],
            },
        ]

        # -------------------------------------------------------------
        # 2. SO SÁNH HIỆU QUẢ CÁC EVENT (EVENT COMPARISON TABLE & CHART)
        # -------------------------------------------------------------
        all_events_list = SgtEvent.search([], order='date_start desc, id desc')
        event_comparison = []

        chart_labels = []
        chart_revenues = []
        chart_costs = []
        chart_rois = []

        for evt in all_events_list:
            e_leads = CrmLead.with_context(active_test=False).search([
                '|', ('sgt_event_id', '=', evt.id),
                '|', ('sgt_event', '=', evt.name),
                ('x_event', '=', evt.name)
            ])
            e_leads_cnt = len(e_leads)
            e_won_leads = e_leads.filtered(lambda l: l.active and (l.probability == 100 or (l.stage_id and l.stage_id.is_won)))
            e_won_cnt = len(e_won_leads)
            e_won_rev = sum(e_won_leads.mapped('expected_revenue'))
            e_cost = evt.cost or 0.0
            e_net = e_won_rev - e_cost
            e_roi = round(((e_won_rev - e_cost) / e_cost) * 100, 1) if e_cost > 0 else (100.0 if e_won_rev > 0 else 0.0)
            e_conv = round((e_won_cnt / e_leads_cnt) * 100, 1) if e_leads_cnt > 0 else 0.0
            e_cpl = round(e_cost / e_leads_cnt, 0) if e_leads_cnt > 0 else 0.0

            evt_dict = {
                'id': evt.id,
                'name': evt.name,
                'code': evt.code or '---',
                'location': evt.location or '---',
                'date_start': str(evt.date_start) if evt.date_start else '---',
                'cost': float(e_cost),
                'cost_formatted': self._format_compact_vnd(e_cost),
                'leads_count': e_leads_cnt,
                'won_count': e_won_cnt,
                'won_revenue': float(e_won_rev),
                'won_revenue_formatted': self._format_compact_vnd(e_won_rev),
                'net_profit': float(e_net),
                'net_profit_formatted': self._format_compact_vnd(e_net),
                'roi': float(e_roi),
                'conversion_rate': float(e_conv),
                'cpl_formatted': self._format_compact_vnd(e_cpl),
                'drill_model': 'crm.lead',
                'drill_name': f"Leads từ {evt.name}",
                'drill_domain': ['|', ('sgt_event_id', '=', evt.id), '|', ('sgt_event', '=', evt.name), ('x_event', '=', evt.name)],
            }
            event_comparison.append(evt_dict)

            # Phục vụ vẽ Chart so sánh
            chart_labels.append(evt.name)
            chart_revenues.append(float(e_won_rev))
            chart_costs.append(float(e_cost))
            chart_rois.append(float(e_roi))

        # -------------------------------------------------------------
        # 3. CƠ CẤU QUỐC GIA CỦA KHÁCH THAM DỰ (COUNTRY BREAKDOWN)
        # -------------------------------------------------------------
        country_dict = {}
        for l in leads:
            c_name = l.country_id.name if l.country_id else 'Việt Nam (Nội địa)'
            c_id = l.country_id.id if l.country_id else False
            if c_name not in country_dict:
                country_dict[c_name] = {'count': 0, 'revenue': 0.0, 'country_id': c_id}
            country_dict[c_name]['count'] += 1
            if l.active and (l.probability == 100 or (l.stage_id and l.stage_id.is_won)):
                country_dict[c_name]['revenue'] += l.expected_revenue

        country_breakdown = []
        for c_name, val in country_dict.items():
            c_domain = list(lead_domain)
            if val['country_id']:
                c_domain.append(('country_id', '=', val['country_id']))
            else:
                c_domain.append(('country_id', '=', False))

            country_breakdown.append({
                'country_name': c_name,
                'count': val['count'],
                'revenue': float(val['revenue']),
                'revenue_formatted': self._format_compact_vnd(val['revenue']),
                'drill_model': 'crm.lead',
                'drill_name': f"Leads Quốc Gia: {c_name}",
                'drill_domain': c_domain,
            })

        country_breakdown.sort(key=lambda x: x['count'], reverse=True)
        country_breakdown = country_breakdown[:6]

        # -------------------------------------------------------------
        # 4. PHỄU CHUYỂN ĐỔI GIAI ĐOẠN (PIPELINE FUNNEL BREAKDOWN)
        # -------------------------------------------------------------
        stages = self.env['crm.stage'].search([], order='sequence asc')
        stage_colors = ['#3b82f6', '#0ea5e9', '#f59e0b', '#10b981', '#8b5cf6']
        pipeline_funnel = []

        for idx, stage in enumerate(stages):
            stg_leads = leads.filtered(lambda l: l.stage_id.id == stage.id)
            stg_rev = sum(stg_leads.mapped('expected_revenue'))
            stg_domain = list(lead_domain) + [('stage_id', '=', stage.id)]

            pipeline_funnel.append({
                'stage_id': stage.id,
                'stage_name': stage.name,
                'is_won': stage.is_won,
                'count': len(stg_leads),
                'revenue': float(stg_rev),
                'revenue_formatted': self._format_compact_vnd(stg_rev),
                'color': stage_colors[idx % len(stage_colors)],
                'drill_model': 'crm.lead',
                'drill_name': f"Leads Giai Đoạn: {stage.name}",
                'drill_domain': stg_domain,
            })

        # -------------------------------------------------------------
        # 5. TOP SALESPERSON TẠI EVENT
        # -------------------------------------------------------------
        sales_users = self.env['res.users'].search([('share', '=', False)])
        top_salespersons = []

        for u in sales_users:
            u_leads = leads.filtered(lambda l: l.user_id.id == u.id)
            if u_leads:
                u_won = u_leads.filtered(lambda l: l.active and (l.probability == 100 or (l.stage_id and l.stage_id.is_won)))
                u_rev = sum(u_won.mapped('expected_revenue'))
                u_domain = list(lead_domain) + [('user_id', '=', u.id)]

                top_salespersons.append({
                    'user_id': u.id,
                    'name': u.name,
                    'leads_count': len(u_leads),
                    'won_count': len(u_won),
                    'revenue': float(u_rev),
                    'revenue_formatted': self._format_compact_vnd(u_rev),
                    'drill_model': 'crm.lead',
                    'drill_name': f"Leads của {u.name}",
                    'drill_domain': u_domain,
                })

        top_salespersons.sort(key=lambda x: x['revenue'], reverse=True)
        top_salespersons = top_salespersons[:5]

        # -------------------------------------------------------------
        # 6. GIAO DỊCH / LEADS GẦN NHẤT TỪ EVENT
        # -------------------------------------------------------------
        recent_leads = []
        for l in leads[:8]:
            if l.active and (l.probability == 100 or (l.stage_id and l.stage_id.is_won)):
                badge_lbl = 'Won (Thành công)'
                badge_cls = 'badge-success'
            elif not l.active:
                badge_lbl = 'Lost (Thất bại)'
                badge_cls = 'badge-danger'
            else:
                badge_lbl = l.stage_id.name if l.stage_id else 'Đang xử lý'
                badge_cls = 'badge-primary'

            recent_leads.append({
                'id': l.id,
                'name': l.name,
                'partner_name': l.partner_id.name if l.partner_id else '---',
                'country_name': l.country_id.name if l.country_id else 'Việt Nam',
                'expected_revenue': self._format_vnd(l.expected_revenue),
                'probability': f"{int(l.probability)}%",
                'date': l.create_date.strftime('%d/%m/%Y') if l.create_date else '---',
                'salesperson': l.user_id.name if l.user_id else '---',
                'event_name': l.sgt_event_id.name or l.sgt_event or l.x_event or '---',
                'stage_label': badge_lbl,
                'stage_class': badge_cls,
                'res_model': 'crm.lead',
            })

        return {
            'event_title': event_title,
            'event_location': event_location,
            'event_dates': event_dates,
            'is_single_event': bool(selected_event),
            'period_label': period.replace('_', ' ').title(),
            'date_from': str(date_from) if date_from else '',
            'date_to': str(date_to) if date_to else '',
            'kpis': kpis,
            'event_comparison': event_comparison,
            'comparison_chart': {
                'labels': chart_labels,
                'revenues': chart_revenues,
                'costs': chart_costs,
                'rois': chart_rois,
            },
            'country_breakdown': country_breakdown,
            'pipeline_funnel': pipeline_funnel,
            'top_salespersons': top_salespersons,
            'recent_leads': recent_leads,
        }

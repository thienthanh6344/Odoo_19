# -*- coding: utf-8 -*-
from datetime import datetime, time
from dateutil.relativedelta import relativedelta
from odoo import models, fields, api, _


class SalesExecutiveDashboard(models.Model):
    _name = 'sales.executive.dashboard'
    _description = 'Executive Sales Dashboard Data Provider'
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
        """Định dạng rút gọn (VD: 1.5 tỷ, 850 tr, 45k)"""
        if not amount:
            return "0 ₫"
        try:
            val = float(amount)
            if val >= 1e9:
                return f"{val / 1e9:.2f} tỷ ₫"
            elif val >= 1e6:
                return f"{val / 1e6:.1f} tr ₫"
            elif val >= 1e3:
                return f"{int(val / 1e3)}k ₫"
            return f"{int(val)} ₫"
        except Exception:
            return f"{amount} ₫"

    @api.model
    def get_filter_options(self):
        """Lấy danh sách các tùy chọn bộ lọc cho Dashboard"""
        teams = self.env['crm.team'].search_read([], ['id', 'name'])
        sources = self.env['utm.source'].search_read([], ['id', 'name'])
        # Lấy danh sách nhân viên kinh doanh
        salespersons = self.env['res.users'].search_read(
            [('share', '=', False)],
            ['id', 'name']
        )
        return {
            'teams': teams,
            'sources': sources,
            'salespersons': salespersons,
            'current_user': {
                'id': self.env.user.id,
                'name': self.env.user.name,
            }
        }

    @api.model
    def _get_period_date_range(self, period, custom_from=None, custom_to=None):
        """Tính toán khoảng ngày hiện tại và khoảng ngày kỳ trước để so sánh delta %"""
        now = datetime.now()
        today = now.date()

        if period == 'today':
            date_from = today
            date_to = today
            prev_date_from = today - relativedelta(days=1)
            prev_date_to = prev_date_from
        elif period == 'this_week':
            date_from = today - relativedelta(days=today.weekday())
            date_to = date_from + relativedelta(days=6)
            prev_date_from = date_from - relativedelta(weeks=1)
            prev_date_to = date_to - relativedelta(weeks=1)
        elif period == 'last_month':
            first_this_month = today.replace(day=1)
            last_prev_month = first_this_month - relativedelta(days=1)
            date_from = last_prev_month.replace(day=1)
            date_to = last_prev_month
            prev_date_from = date_from - relativedelta(months=1)
            prev_date_to = date_from - relativedelta(days=1)
        elif period == 'this_quarter':
            quarter = (today.month - 1) // 3 + 1
            date_from = datetime(today.year, 3 * quarter - 2, 1).date()
            date_to = (date_from + relativedelta(months=3)) - relativedelta(days=1)
            prev_date_from = date_from - relativedelta(months=3)
            prev_date_to = date_from - relativedelta(days=1)
        elif period == 'this_year':
            date_from = datetime(today.year, 1, 1).date()
            date_to = datetime(today.year, 12, 31).date()
            prev_date_from = datetime(today.year - 1, 1, 1).date()
            prev_date_to = datetime(today.year - 1, 12, 31).date()
        elif period == 'custom' and custom_from and custom_to:
            try:
                date_from = fields.Date.from_string(custom_from)
                date_to = fields.Date.from_string(custom_to)
                delta = (date_to - date_from).days + 1
                prev_date_to = date_from - relativedelta(days=1)
                prev_date_from = prev_date_to - relativedelta(days=delta - 1)
            except Exception:
                date_from = today.replace(day=1)
                date_to = (date_from + relativedelta(months=1)) - relativedelta(days=1)
                prev_date_from = date_from - relativedelta(months=1)
                prev_date_to = date_from - relativedelta(days=1)
        elif period == 'all':
            date_from = None
            date_to = None
            prev_date_from = None
            prev_date_to = None
        else: # Mặc định: this_month
            date_from = today.replace(day=1)
            date_to = (date_from + relativedelta(months=1)) - relativedelta(days=1)
            prev_date_from = date_from - relativedelta(months=1)
            prev_date_to = date_from - relativedelta(days=1)

        return date_from, date_to, prev_date_from, prev_date_to

    @api.model
    def get_dashboard_data(self, filters=None):
        """
        Phương thức RPC chính gom và tính toán toàn bộ dữ liệu KPI, Charts, Funnel
        và thông tin Drill-down cho Executive Sales Dashboard.
        """
        filters = filters or {}
        period = filters.get('period', 'this_month')
        team_id = filters.get('team_id', 'all')
        source_id = filters.get('source_id', 'all')
        user_id = filters.get('user_id', 'all')

        date_from, date_to, prev_date_from, prev_date_to = self._get_period_date_range(
            period,
            filters.get('date_from'),
            filters.get('date_to')
        )

        # -------------------------------------------------------------
        # XÂY DỰNG DOMAIN LỌC NGUỒN DỮ LIỆU
        # -------------------------------------------------------------
        so_base_domain = [('state', 'in', ['sale', 'done'])]
        so_prev_domain = [('state', 'in', ['sale', 'done'])]
        lead_base_domain = [('type', '=', 'opportunity')]
        lead_prev_domain = [('type', '=', 'opportunity')]

        # Lọc ngày tháng
        if date_from and date_to:
            dt_start = datetime.combine(date_from, time.min)
            dt_end = datetime.combine(date_to, time.max)
            so_base_domain += [('date_order', '>=', dt_start), ('date_order', '<=', dt_end)]
            lead_base_domain += [('create_date', '>=', dt_start), ('create_date', '<=', dt_end)]

        if prev_date_from and prev_date_to:
            p_dt_start = datetime.combine(prev_date_from, time.min)
            p_dt_end = datetime.combine(prev_date_to, time.max)
            so_prev_domain += [('date_order', '>=', p_dt_start), ('date_order', '<=', p_dt_end)]
            lead_prev_domain += [('create_date', '>=', p_dt_start), ('create_date', '<=', p_dt_end)]

        # Lọc Đội ngũ kinh doanh (Sales Team)
        if team_id and team_id != 'all':
            t_id = int(team_id)
            so_base_domain.append(('team_id', '=', t_id))
            so_prev_domain.append(('team_id', '=', t_id))
            lead_base_domain.append(('team_id', '=', t_id))
            lead_prev_domain.append(('team_id', '=', t_id))

        # Lọc Nhân viên kinh doanh (Salesperson)
        if user_id and user_id != 'all':
            u_id = int(user_id)
            so_base_domain.append(('user_id', '=', u_id))
            so_prev_domain.append(('user_id', '=', u_id))
            lead_base_domain.append(('user_id', '=', u_id))
            lead_prev_domain.append(('user_id', '=', u_id))

        # Lọc Nguồn khách hàng (UTM Source)
        if source_id and source_id != 'all':
            s_id = int(source_id)
            lead_base_domain.append(('source_id', '=', s_id))
            lead_prev_domain.append(('source_id', '=', s_id))

        # -------------------------------------------------------------
        # 1. TÍNH TOÁN CÁC CHỈ SỐ KPI CARDS
        # -------------------------------------------------------------
        SaleOrder = self.env['sale.order']
        CrmLead = self.env['crm.lead']

        # KPI 1: Tổng Doanh Thu Thực Tế (Confirmed Sales Orders)
        confirmed_orders = SaleOrder.search(so_base_domain)
        cur_revenue = sum(confirmed_orders.mapped('amount_total'))
        prev_orders = SaleOrder.search(so_prev_domain)
        prev_revenue = sum(prev_orders.mapped('amount_total'))

        rev_delta = 0.0
        if prev_revenue > 0:
            rev_delta = round(((cur_revenue - prev_revenue) / prev_revenue) * 100, 1)

        # KPI 2: Giá Trị Pipeline Mở (Active Open Pipeline)
        # Leads đang mở trong kỳ (hoặc toàn bộ pipeline nếu xem thời gian thực)
        open_lead_domain = [('type', '=', 'opportunity'), ('active', '=', True), ('probability', '<', 100)]
        if team_id and team_id != 'all':
            open_lead_domain.append(('team_id', '=', int(team_id)))
        if user_id and user_id != 'all':
            open_lead_domain.append(('user_id', '=', int(user_id)))
        if source_id and source_id != 'all':
            open_lead_domain.append(('source_id', '=', int(source_id)))

        open_leads = CrmLead.search(open_lead_domain)
        open_pipeline_val = sum(open_leads.mapped('expected_revenue'))
        open_pipeline_count = len(open_leads)

        # KPI 3: Cơ Hội Won (Won Deals & Won Revenue)
        won_lead_domain = lead_base_domain + [('active', '=', True), '|', ('stage_id.is_won', '=', True), ('probability', '=', 100)]
        won_leads = CrmLead.search(won_lead_domain)
        won_count = len(won_leads)
        won_amount = sum(won_leads.mapped('expected_revenue'))

        won_prev_domain = lead_prev_domain + [('active', '=', True), '|', ('stage_id.is_won', '=', True), ('probability', '=', 100)]
        prev_won_count = CrmLead.search_count(won_prev_domain)
        won_delta = 0.0
        if prev_won_count > 0:
            won_delta = round(((won_count - prev_won_count) / prev_won_count) * 100, 1)

        # KPI 4: Cơ Hội Thất Bại (Lost Deals)
        lost_lead_domain = lead_base_domain + [('active', '=', False)]
        lost_leads = CrmLead.with_context(active_test=False).search(lost_lead_domain)
        lost_count = len(lost_leads)
        lost_amount = sum(lost_leads.mapped('expected_revenue'))

        # KPI 5: Quy Mô Đơn Hàng / Deal Trung Bình (Average Deal Size)
        orders_count = len(confirmed_orders)
        avg_deal_size = round(cur_revenue / orders_count, 0) if orders_count > 0 else (
            round(won_amount / won_count, 0) if won_count > 0 else 0.0
        )

        # KPI 6: Tỷ Lệ Chuyển Đổi (Conversion Rate %)
        closed_deals = won_count + lost_count
        conversion_rate = round((won_count / closed_deals) * 100, 1) if closed_deals > 0 else 0.0

        kpis = [
            {
                'id': 'kpi_revenue',
                'label': 'Tổng Doanh Thu',
                'value': self._format_compact_vnd(cur_revenue),
                'full_value': self._format_vnd(cur_revenue),
                'subtext': f"{orders_count} đơn hàng xác nhận",
                'icon': 'fa-line-chart',
                'bg_class': 'kpi-navy',
                'delta': rev_delta,
                'direction': 'up' if rev_delta >= 0 else 'down',
                'drill_model': 'sale.order',
                'drill_name': 'Đơn Hàng Bán Doanh Thu',
                'drill_domain': so_base_domain,
            },
            {
                'id': 'kpi_pipeline',
                'label': 'Giá Trị Pipeline Mở',
                'value': self._format_compact_vnd(open_pipeline_val),
                'full_value': self._format_vnd(open_pipeline_val),
                'subtext': f"{open_pipeline_count} cơ hội đang mở",
                'icon': 'fa-filter',
                'bg_class': 'kpi-blue',
                'delta': None,
                'direction': 'neutral',
                'drill_model': 'crm.lead',
                'drill_name': 'Cơ Hội Pipeline Đang Mở',
                'drill_domain': open_lead_domain,
            },
            {
                'id': 'kpi_won',
                'label': 'Cơ Hội Thắng (Won)',
                'value': f"{won_count} Deals",
                'full_value': self._format_vnd(won_amount),
                'subtext': f"Doanh số: {self._format_compact_vnd(won_amount)}",
                'icon': 'fa-trophy',
                'bg_class': 'kpi-emerald',
                'delta': won_delta,
                'direction': 'up' if won_delta >= 0 else 'down',
                'drill_model': 'crm.lead',
                'drill_name': 'Cơ Hội Chốt Thắng (Won)',
                'drill_domain': won_lead_domain,
            },
            {
                'id': 'kpi_lost',
                'label': 'Cơ Hội Thất Bại (Lost)',
                'value': f"{lost_count} Deals",
                'full_value': self._format_vnd(lost_amount),
                'subtext': f"Thất thoát: {self._format_compact_vnd(lost_amount)}",
                'icon': 'fa-times-circle',
                'bg_class': 'kpi-rose',
                'delta': None,
                'direction': 'down',
                'drill_model': 'crm.lead',
                'drill_name': 'Cơ Hội Thất Bại (Lost)',
                'drill_domain': lost_lead_domain,
            },
            {
                'id': 'kpi_avg_deal',
                'label': 'Giá Trị TB / Đơn Hàng',
                'value': self._format_compact_vnd(avg_deal_size),
                'full_value': self._format_vnd(avg_deal_size),
                'subtext': 'Quy mô giao dịch trung bình',
                'icon': 'fa-balance-scale',
                'bg_class': 'kpi-amber',
                'delta': None,
                'direction': 'neutral',
                'drill_model': 'sale.order',
                'drill_name': 'Chi Tiết Đơn Hàng Bán',
                'drill_domain': so_base_domain,
            },
            {
                'id': 'kpi_conversion',
                'label': 'Tỷ Lệ Chuyển Đổi',
                'value': f"{conversion_rate}%",
                'full_value': f"{conversion_rate}%",
                'subtext': f"{won_count} thắng / {closed_deals} đã đóng",
                'icon': 'fa-pie-chart',
                'bg_class': 'kpi-teal',
                'delta': None,
                'direction': 'up' if conversion_rate >= 50 else 'neutral',
                'drill_model': 'crm.lead',
                'drill_name': 'Tất Cả Cơ Hội Đã Đóng',
                'drill_domain': ['|', ('active', '=', False), '&', ('active', '=', True), '|', ('stage_id.is_won', '=', True), ('probability', '=', 100)],
            },
        ]

        # -------------------------------------------------------------
        # 2. BIỂU ĐỒ DOANH SỐ (REVENUE TREND CHART)
        # -------------------------------------------------------------
        cur_dt = datetime.now()
        months_trend = []
        for i in range(5, -1, -1):
            m_dt = cur_dt - relativedelta(months=i)
            m_start = datetime(m_dt.year, m_dt.month, 1)
            m_end = m_start + relativedelta(months=1) - relativedelta(seconds=1)
            label = f"T{m_dt.month:02d}/{str(m_dt.year)[2:]}"

            # Lọc theo team/user nếu có
            m_so_domain = [
                ('state', 'in', ['sale', 'done']),
                ('date_order', '>=', m_start),
                ('date_order', '<=', m_end),
            ]
            if team_id and team_id != 'all':
                m_so_domain.append(('team_id', '=', int(team_id)))
            if user_id and user_id != 'all':
                m_so_domain.append(('user_id', '=', int(user_id)))

            m_orders = SaleOrder.search(m_so_domain)
            m_rev = sum(m_orders.mapped('amount_total'))

            # Won deals revenue
            m_won_domain = [
                ('type', '=', 'opportunity'),
                ('create_date', '>=', m_start),
                ('create_date', '<=', m_end),
                ('active', '=', True),
                '|', ('stage_id.is_won', '=', True), ('probability', '=', 100)
            ]
            if team_id and team_id != 'all':
                m_won_domain.append(('team_id', '=', int(team_id)))
            if user_id and user_id != 'all':
                m_won_domain.append(('user_id', '=', int(user_id)))

            m_won_leads = CrmLead.search(m_won_domain)
            m_won_rev = sum(m_won_leads.mapped('expected_revenue'))

            months_trend.append({
                'label': label,
                'revenue': float(m_rev),
                'won_revenue': float(m_won_rev),
                'orders_count': len(m_orders),
                'drill_domain': m_so_domain,
            })

        # -------------------------------------------------------------
        # 3. PIPELINE FUNNEL (PHỄU CƠ HỘI BÁN HÀNG THEO STAGE)
        # -------------------------------------------------------------
        stages = self.env['crm.stage'].search([], order='sequence asc')
        stage_colors = ['#3b82f6', '#0ea5e9', '#f59e0b', '#10b981', '#8b5cf6']
        pipeline_funnel = []

        for idx, stage in enumerate(stages):
            stg_domain = [('type', '=', 'opportunity'), ('active', '=', True), ('stage_id', '=', stage.id)]
            if team_id and team_id != 'all':
                stg_domain.append(('team_id', '=', int(team_id)))
            if user_id and user_id != 'all':
                stg_domain.append(('user_id', '=', int(user_id)))
            if source_id and source_id != 'all':
                stg_domain.append(('source_id', '=', int(source_id)))

            leads_in_stage = CrmLead.search(stg_domain)
            stage_rev = sum(leads_in_stage.mapped('expected_revenue'))
            stage_count = len(leads_in_stage)

            pipeline_funnel.append({
                'stage_id': stage.id,
                'stage_name': stage.name,
                'is_won': stage.is_won,
                'count': stage_count,
                'revenue': float(stage_rev),
                'revenue_formatted': self._format_compact_vnd(stage_rev),
                'color': stage_colors[idx % len(stage_colors)],
                'drill_model': 'crm.lead',
                'drill_name': f"Cơ Hội Giai Đoạn: {stage.name}",
                'drill_domain': stg_domain,
            })

        # -------------------------------------------------------------
        # 4. TOP SALESPERSON RANKING (XẾP HẠNG NHÂN VIÊN KINH DOANH)
        # -------------------------------------------------------------
        sales_users = self.env['res.users'].search([('share', '=', False)])
        top_salespersons = []

        for u in sales_users:
            u_orders = confirmed_orders.filtered(lambda o: o.user_id.id == u.id)
            u_revenue = sum(u_orders.mapped('amount_total'))
            u_won_leads = won_leads.filtered(lambda l: l.user_id.id == u.id)
            u_open_leads = open_leads.filtered(lambda l: l.user_id.id == u.id)
            u_won_count = len(u_won_leads)
            u_open_count = len(u_open_leads)

            # Chỉ đưa vào nếu có doanh số hoặc có deals
            if u_revenue > 0 or u_won_count > 0 or u_open_count > 0:
                u_drill_domain = so_base_domain + [('user_id', '=', u.id)]
                top_salespersons.append({
                    'user_id': u.id,
                    'name': u.name,
                    'revenue': float(u_revenue),
                    'revenue_formatted': self._format_compact_vnd(u_revenue),
                    'orders_count': len(u_orders),
                    'won_count': u_won_count,
                    'open_count': u_open_count,
                    'drill_model': 'sale.order',
                    'drill_name': f"Đơn Hàng: {u.name}",
                    'drill_domain': u_drill_domain,
                })

        # Sắp xếp theo doanh số giảm dần
        top_salespersons.sort(key=lambda x: x['revenue'], reverse=True)
        top_salespersons = top_salespersons[:6]

        # -------------------------------------------------------------
        # 5. SOURCE BREAKDOWN (CƠ CẤU NGUỒN KHÁCH HÀNG)
        # -------------------------------------------------------------
        sources = self.env['utm.source'].search([])
        source_breakdown = []
        all_leads = CrmLead.with_context(active_test=False).search(lead_base_domain)

        for s in sources:
            s_leads = all_leads.filtered(lambda l: l.source_id.id == s.id)
            if s_leads:
                s_amount = sum(s_leads.mapped('expected_revenue'))
                s_drill_domain = lead_base_domain + [('source_id', '=', s.id)]
                source_breakdown.append({
                    'source_id': s.id,
                    'source_name': s.name,
                    'count': len(s_leads),
                    'amount': float(s_amount),
                    'amount_formatted': self._format_compact_vnd(s_amount),
                    'drill_model': 'crm.lead',
                    'drill_name': f"Cơ Hội Nguồn: {s.name}",
                    'drill_domain': s_drill_domain,
                })

        # Bổ sung nhóm "Khác / Trực tiếp" nếu có lead không gán source
        no_source_leads = all_leads.filtered(lambda l: not l.source_id)
        if no_source_leads:
            ns_amount = sum(no_source_leads.mapped('expected_revenue'))
            source_breakdown.append({
                'source_id': False,
                'source_name': 'Trực tiếp / Chưa gán',
                'count': len(no_source_leads),
                'amount': float(ns_amount),
                'amount_formatted': self._format_compact_vnd(ns_amount),
                'drill_model': 'crm.lead',
                'drill_name': 'Cơ Hội Trực Tiếp / Chưa Gán Nguồn',
                'drill_domain': lead_base_domain + [('source_id', '=', False)],
            })

        source_breakdown.sort(key=lambda x: x['count'], reverse=True)
        source_breakdown = source_breakdown[:6]

        # -------------------------------------------------------------
        # 6. RECENT TRANSACTIONS (GIAO DỊCH GẦN NHẤT)
        # -------------------------------------------------------------
        recent_orders = []
        for o in confirmed_orders[:6]:
            recent_orders.append({
                'id': o.id,
                'name': o.name,
                'partner_name': o.partner_id.name or '---',
                'amount_total': self._format_vnd(o.amount_total),
                'date': o.date_order.strftime('%d/%m/%Y') if o.date_order else '---',
                'salesperson': o.user_id.name if o.user_id else '---',
                'state_label': 'Đã xác nhận' if o.state in ('sale', 'done') else 'Báo giá',
                'state_class': 'badge-success',
                'res_model': 'sale.order',
            })

        recent_deals = []
        for l in all_leads[:6]:
            if l.active and (l.probability == 100 or (l.stage_id and l.stage_id.is_won)):
                badge_lbl = 'Thành công'
                badge_cls = 'badge-success'
            elif not l.active:
                badge_lbl = 'Thất bại'
                badge_cls = 'badge-danger'
            else:
                badge_lbl = l.stage_id.name if l.stage_id else 'Đang xử lý'
                badge_cls = 'badge-primary'

            recent_deals.append({
                'id': l.id,
                'name': l.name,
                'partner_name': l.partner_id.name if l.partner_id else '---',
                'expected_revenue': self._format_vnd(l.expected_revenue),
                'probability': f"{int(l.probability)}%",
                'date': l.create_date.strftime('%d/%m/%Y') if l.create_date else '---',
                'salesperson': l.user_id.name if l.user_id else '---',
                'stage_label': badge_lbl,
                'stage_class': badge_cls,
                'res_model': 'crm.lead',
            })

        return {
            'period_label': period.replace('_', ' ').title(),
            'date_from': str(date_from) if date_from else '',
            'date_to': str(date_to) if date_to else '',
            'kpis': kpis,
            'revenue_trend': months_trend,
            'pipeline_funnel': pipeline_funnel,
            'top_salespersons': top_salespersons,
            'source_breakdown': source_breakdown,
            'recent_orders': recent_orders,
            'recent_deals': recent_deals,
        }

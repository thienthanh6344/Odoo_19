# -*- coding: utf-8 -*-
import logging
from datetime import datetime
from odoo import models, fields, api, tools, _
from .ai_keyword_analyzer import LostDealAIAnalyzer

_logger = logging.getLogger(__name__)

class SgtLostDealReport(models.Model):
    _name = 'sgt.lost.deal.report'
    _description = 'Lost Deal Intelligence & Root Cause Analysis'
    _auto = False
    _order = 'lost_date desc, expected_revenue desc, id desc'
    _rec_name = 'lead_name'

    lead_id = fields.Many2one('crm.lead', string='Cơ hội (Deal)', readonly=True)
    lead_name = fields.Char(string='Tên Deal', readonly=True)
    partner_id = fields.Many2one('res.partner', string='Khách hàng', readonly=True)
    user_id = fields.Many2one('res.users', string='Salesperson', readonly=True)
    team_id = fields.Many2one('crm.team', string='Đội ngũ bán hàng', readonly=True)
    company_id = fields.Many2one('res.company', string='Công ty', readonly=True)
    company_currency = fields.Many2one('res.currency', string='Tiền tệ', readonly=True)
    lost_reason_id = fields.Many2one('crm.lost.reason', string='Lý do thất bại', readonly=True)
    competitor_id = fields.Many2one('crm.competitor', string='Đối thủ cạnh tranh', readonly=True)
    lost_category = fields.Selection([
        ('pricing', 'Giá cả & Ngân sách (Pricing & Budget)'),
        ('product_fit', 'Tính năng & Sản phẩm (Product Fit & Features)'),
        ('competitor', 'Thua Đối thủ cạnh tranh (Competitor Advantage)'),
        ('timing', 'Thời điểm & Hoãn dự án (Timing & Postponed)'),
        ('service', 'Dịch vụ & Tư vấn (Service & Responsiveness)'),
        ('authority', 'Thẩm quyền & Phê duyệt (Authority & BOD)'),
        ('other', 'Nguyên nhân khác (Other / Miscellaneous)'),
    ], string='Phân nhóm AI', readonly=True)
    lost_sentiment = fields.Selection([
        ('negative', 'Tiêu cực'),
        ('neutral', 'Khách quan'),
        ('constructive', 'Tích cực / Hẹn dịp khác'),
    ], string='Sắc thái phản hồi', readonly=True)
    lost_keywords = fields.Char(string='Từ khóa cốt lõi (AI)', readonly=True)
    source_id = fields.Many2one('utm.source', string='Nguồn (Source)', readonly=True)
    event_name = fields.Char(string='Sự kiện (Event)', readonly=True)
    expected_revenue = fields.Monetary(string='Doanh thu thất thoát', currency_field='company_currency', readonly=True, aggregator='sum')
    lost_date = fields.Datetime(string='Ngày thất bại', readonly=True)
    lost_notes = fields.Text(string='Ghi chú khách hàng', readonly=True)
    lost_month = fields.Char(string='Tháng thất bại', readonly=True)
    lost_year = fields.Char(string='Năm thất bại', readonly=True)
    deal_count = fields.Integer(string='Số lượng Deal', readonly=True, aggregator='sum')

    def init(self):
        tools.drop_view_if_exists(self.env.cr, self._table)
        self.env.cr.execute("""
            CREATE or REPLACE VIEW %s AS (
                SELECT
                    l.id AS id,
                    l.id AS lead_id,
                    l.name AS lead_name,
                    l.partner_id AS partner_id,
                    l.user_id AS user_id,
                    l.team_id AS team_id,
                    l.company_id AS company_id,
                    c.currency_id AS company_currency,
                    l.lost_reason_id AS lost_reason_id,
                    l.competitor_id AS competitor_id,
                    COALESCE(l.lost_category, 'other') AS lost_category,
                    COALESCE(l.lost_sentiment, 'neutral') AS lost_sentiment,
                    COALESCE(l.lost_keywords, '') AS lost_keywords,
                    l.source_id AS source_id,
                    COALESCE(l.sgt_event, l.x_event, '') AS event_name,
                    COALESCE(l.expected_revenue, 0.0) AS expected_revenue,
                    COALESCE(l.lost_date, l.date_closed, l.write_date) AS lost_date,
                    COALESCE(l.lost_notes, '') AS lost_notes,
                    TO_CHAR(COALESCE(l.lost_date, l.date_closed, l.write_date), 'YYYY-MM') AS lost_month,
                    TO_CHAR(COALESCE(l.lost_date, l.date_closed, l.write_date), 'YYYY') AS lost_year,
                    1 AS deal_count
                FROM crm_lead l
                LEFT JOIN res_company c ON l.company_id = c.id
                WHERE (l.active = FALSE AND (l.probability IS NULL OR l.probability = 0.0))
                   OR (l.lost_reason_id IS NOT NULL)
            )
        """ % self._table)

    def action_open_deal(self):
        self.ensure_one()
        return {
            'type': 'ir.actions.act_window',
            'name': self.lead_name or _("Chi tiết Deal Thất bại"),
            'res_model': 'crm.lead',
            'res_id': self.lead_id.id,
            'views': [[False, 'form']],
            'target': 'current',
            'context': {'active_test': False},
        }

    # =========================================================================
    # DASHBOARD AGGREGATION API
    # =========================================================================

    @api.model
    def get_dashboard_data(self, filters=None):
        """
        Calculates KPIs, Charts and Root-Cause AI Insights for OWL Dashboard.
        Guarantees zero-division safety and no None values.
        """
        filters = filters or {}
        Lead = self.env['crm.lead'].with_context(active_test=False)

        # Domain for lost deals
        domain = [
            '|',
            '&', ('active', '=', False), ('probability', '=', 0.0),
            ('lost_reason_id', '!=', False)
        ]

        if filters.get('salesperson_id'):
            domain.append(('user_id', '=', int(filters['salesperson_id'])))
        if filters.get('lost_reason_id'):
            domain.append(('lost_reason_id', '=', int(filters['lost_reason_id'])))
        if filters.get('competitor_id'):
            domain.append(('competitor_id', '=', int(filters['competitor_id'])))
        if filters.get('lost_category'):
            domain.append(('lost_category', '=', str(filters['lost_category'])))
        if filters.get('source_id'):
            domain.append(('source_id', '=', int(filters['source_id'])))

        lost_leads = Lead.search(domain, order='expected_revenue desc, id desc')
        total_lost_deals = len(lost_leads)
        total_lost_revenue = sum(lost_leads.mapped('expected_revenue') or [0.0])
        avg_lost_value = round(total_lost_revenue / total_lost_deals, 0) if total_lost_deals > 0 else 0.0

        # Win-loss comparison
        won_deals_count = Lead.search_count([('active', '=', True), '|', ('stage_id.is_won', '=', True), ('probability', '=', 100.0)])
        total_closed = won_deals_count + total_lost_deals
        win_rate = round((won_deals_count / total_closed * 100.0), 1) if total_closed > 0 else 0.0
        loss_rate = round((total_lost_deals / total_closed * 100.0), 1) if total_closed > 0 else 0.0

        # 1. Top Lost Reason
        reason_map = {}
        for l in lost_leads:
            r_name = l.lost_reason_id.name if l.lost_reason_id else _('Chưa rõ lý do')
            if r_name not in reason_map:
                reason_map[r_name] = {'count': 0, 'revenue': 0.0}
            reason_map[r_name]['count'] += 1
            reason_map[r_name]['revenue'] += (l.expected_revenue or 0.0)

        sorted_reasons = sorted(reason_map.items(), key=lambda x: x[1]['count'], reverse=True)
        top_reason_str = f"{sorted_reasons[0][0]} ({sorted_reasons[0][1]['count']} deals)" if sorted_reasons else _("Không có")

        # 2. Top Competitor
        comp_map = {}
        for l in lost_leads:
            c_name = l.competitor_id.name if l.competitor_id else _('Không xác định / Khác')
            if c_name not in comp_map:
                comp_map[c_name] = {'count': 0, 'revenue': 0.0}
            comp_map[c_name]['count'] += 1
            comp_map[c_name]['revenue'] += (l.expected_revenue or 0.0)

        sorted_comps = sorted(
            [(k, v) for k, v in comp_map.items() if k != _('Không xác định / Khác')],
            key=lambda x: x[1]['revenue'],
            reverse=True
        )
        top_competitor_str = f"{sorted_comps[0][0]} ({sorted_comps[0][1]['revenue']:,.0f} ₫)" if sorted_comps else _("Không có")

        # 3. Chart 1: Lost Deals by Reason (Top 6)
        reason_labels = [r[0] for r in sorted_reasons[:6]]
        reason_counts = [r[1]['count'] for r in sorted_reasons[:6]]
        reason_revenues = [r[1]['revenue'] for r in sorted_reasons[:6]]

        # 4. Chart 2: Lost Revenue by Competitor (Top 6)
        all_sorted_comps = sorted(comp_map.items(), key=lambda x: x[1]['revenue'], reverse=True)[:6]
        comp_labels = [c[0] for c in all_sorted_comps]
        comp_revenues = [c[1]['revenue'] for c in all_sorted_comps]
        comp_counts = [c[1]['count'] for c in all_sorted_comps]

        # 5. Chart 3: Lost by Salesperson (Top 6)
        sp_map = {}
        for l in lost_leads:
            sp_name = l.user_id.name if l.user_id else _('Chưa phân công')
            if sp_name not in sp_map:
                sp_map[sp_name] = {'count': 0, 'revenue': 0.0}
            sp_map[sp_name]['count'] += 1
            sp_map[sp_name]['revenue'] += (l.expected_revenue or 0.0)

        sorted_sps = sorted(sp_map.items(), key=lambda x: x[1]['revenue'], reverse=True)[:6]
        sp_labels = [s[0] for s in sorted_sps]
        sp_counts = [s[1]['count'] for s in sorted_sps]
        sp_revenues = [s[1]['revenue'] for s in sorted_sps]

        # 6. Chart 4: AI Root-Cause Distribution
        cat_labels_map = {
            'pricing': _('Giá & Ngân sách'),
            'product_fit': _('Tính năng & SP'),
            'competitor': _('Thua Đối thủ'),
            'timing': _('Thời điểm & Hoãn'),
            'service': _('Dịch vụ & Tư vấn'),
            'authority': _('Thẩm quyền duyệt'),
            'other': _('Khác'),
        }
        cat_counts = {k: 0 for k in cat_labels_map}
        for l in lost_leads:
            c = l.lost_category or 'other'
            cat_counts[c] = cat_counts.get(c, 0) + 1

        ai_cat_labels = [cat_labels_map[k] for k in cat_labels_map]
        ai_cat_values = [cat_counts[k] for k in cat_labels_map]

        # 7. Extract Top Keywords & Complaints Cloud
        kw_frequency = {}
        for l in lost_leads:
            kws = l.lost_keywords or ''
            if kws:
                for kw in [k.strip() for k in kws.split(',') if k.strip()]:
                    kw_frequency[kw] = kw_frequency.get(kw, 0) + 1

        sorted_kws = sorted(kw_frequency.items(), key=lambda x: x[1], reverse=True)[:10]
        keyword_cloud = [{'keyword': k[0], 'count': k[1]} for k in sorted_kws]

        # 8. AI Recommendations & Strategic Insights
        recommendations = []
        if cat_counts.get('pricing', 0) > total_lost_deals * 0.25:
            recommendations.append({
                'type': 'warning',
                'title': _('Tối ưu hóa chính sách định giá'),
                'desc': _('Có tới %d%% deal thất bại vì Giá & Ngân sách. Cần xem xét chính sách chiết khấu linh hoạt hoặc gói tính năng phân khúc SME.') % int(cat_counts['pricing'] / max(total_lost_deals, 1) * 100)
            })
        if cat_counts.get('competitor', 0) > 0 and sorted_comps:
            recommendations.append({
                'type': 'danger',
                'title': _('Chiến dịch cạnh tranh trực diện với %s') % sorted_comps[0][0],
                'desc': _('Đối thủ %s đang gây thiệt hại %s cho pipeline. Đề xuất tổ chức đào tạo Battle-card so sánh trực tiếp thế mạnh của SaigonTrade.') % (sorted_comps[0][0], f"{sorted_comps[0][1]['revenue']:,.0f} ₫")
            })
        if cat_counts.get('product_fit', 0) > 0:
            recommendations.append({
                'type': 'info',
                'title': _('Cải thiện tính năng & trải nghiệm Demo'),
                'desc': _('Ghi nhận %d deal phàn nàn về tính năng hoặc khả năng tùy biến. Cần chuyển phản hồi cho bộ phận Product để bổ sung roadmap.') % cat_counts['product_fit']
            })
        if not recommendations:
            recommendations.append({
                'type': 'success',
                'title': _('Quy trình bán hàng ổn định'),
                'desc': _('Tỷ lệ thất bại đang được kiểm soát đồng đều giữa các nhóm nguyên nhân.')
            })

        # 9. Top 10 High-Value Lost Deals Table
        top_lost_table = []
        for l in lost_leads[:10]:
            currency = l.company_currency or self.env.company.currency_id
            top_lost_table.append({
                'id': l.id,
                'name': l.name,
                'customer': l.partner_id.name if l.partner_id else _('Không có thông tin'),
                'reason': l.lost_reason_id.name if l.lost_reason_id else _('Chưa rõ'),
                'competitor': l.competitor_id.name if l.competitor_id else '-',
                'category_label': cat_labels_map.get(l.lost_category, _('Khác')),
                'category_key': l.lost_category or 'other',
                'revenue': l.expected_revenue or 0.0,
                'currency_symbol': currency.symbol or '₫',
                'owner': l.user_id.name if l.user_id else _('Chưa gán'),
                'lost_date': l.lost_date.strftime('%Y-%m-%d') if l.lost_date else (l.write_date.strftime('%Y-%m-%d') if l.write_date else '-'),
                'notes': l.lost_notes or '',
                'sentiment': l.lost_sentiment or 'neutral',
            })

        # Filter Options
        all_reasons = [{'id': r.id, 'name': r.name} for r in self.env['crm.lost.reason'].search([], order='name asc')]
        all_competitors = [{'id': c.id, 'name': c.name} for c in self.env['crm.competitor'].search([], order='name asc')]
        all_reps = [{'id': u.id, 'name': u.name} for u in self.env['res.users'].search([('share', '=', False)], order='name asc')]
        all_sources = [{'id': s.id, 'name': s.name} for s in self.env['utm.source'].search([], order='name asc')]

        currency = self.env.company.currency_id

        return {
            'kpi': {
                'total_lost_deals': total_lost_deals,
                'total_lost_revenue': total_lost_revenue,
                'avg_lost_value': avg_lost_value,
                'win_rate': win_rate,
                'loss_rate': loss_rate,
                'won_deals_count': won_deals_count,
                'top_reason': top_reason_str,
                'top_competitor': top_competitor_str,
                'currency_symbol': currency.symbol or '₫',
            },
            'charts': {
                'reasons': {
                    'labels': reason_labels,
                    'counts': reason_counts,
                    'revenues': reason_revenues,
                },
                'competitors': {
                    'labels': comp_labels,
                    'revenues': comp_revenues,
                    'counts': comp_counts,
                },
                'salespeople': {
                    'labels': sp_labels,
                    'counts': sp_counts,
                    'revenues': sp_revenues,
                },
                'ai_categories': {
                    'labels': ai_cat_labels,
                    'values': ai_cat_values,
                },
            },
            'keyword_cloud': keyword_cloud,
            'recommendations': recommendations,
            'top_lost_table': top_lost_table,
            'filter_options': {
                'reasons': all_reasons,
                'competitors': all_competitors,
                'salespeople': all_reps,
                'sources': all_sources,
                'categories': [{'id': k, 'name': v} for k, v in cat_labels_map.items()],
            }
        }

    # =========================================================================
    # DEMO BENCHMARK GENERATOR
    # =========================================================================

    @api.model
    def action_generate_demo_data(self):
        """
        Creates benchmark competitors, lost reasons, and lost opportunities
        with realistic customer feedback and pricing to showcase the Analysis Dashboard.
        """
        admin = self.env.ref('base.user_admin')
        user_demo = self.env.ref('base.user_demo', raise_if_not_found=False) or admin

        Competitor = self.env['crm.competitor']
        Reason = self.env['crm.lost.reason']
        Partner = self.env['res.partner']
        Lead = self.env['crm.lead']

        # 1. Setup Competitors
        comps = {
            'MISA': Competitor.search([('name', '=', 'MISA')], limit=1) or Competitor.create({
                'name': 'MISA',
                'website': 'https://misa.vn',
                'market_share_tier': 'tier_1',
                'strengths': 'Thương hiệu kế toán phổ biến, giá thành gói SME rất rẻ.',
                'weaknesses': 'Tính năng tùy biến CRM sâu kém, giao diện nhiều module rời rạc.'
            }),
            'Viettel': Competitor.search([('name', '=', 'Viettel Solutions')], limit=1) or Competitor.create({
                'name': 'Viettel Solutions',
                'website': 'https://solutions.viettel.vn',
                'market_share_tier': 'tier_1',
                'strengths': 'Uy tín tập đoàn nhà nước lớn, hạ tầng đám mây mạnh mẽ.',
                'weaknesses': 'Chi phí duy trì cao, quy trình hỗ trợ cứng nhắc.'
            }),
            'Base': Competitor.search([('name', '=', 'Base.vn')], limit=1) or Competitor.create({
                'name': 'Base.vn',
                'website': 'https://base.vn',
                'market_share_tier': 'tier_1',
                'strengths': 'Giao diện hiện đại, truyền thông thương hiệu mạnh.',
                'weaknesses': 'Không tích hợp sâu quy trình bán hàng đa kênh & kho vận.'
            }),
            '1Office': Competitor.search([('name', '=', '1Office')], limit=1) or Competitor.create({
                'name': '1Office',
                'website': 'https://1office.vn',
                'market_share_tier': 'tier_2',
                'strengths': 'Gói All-in-one HRM + CRM giá vừa phải.',
                'weaknesses': 'Tốc độ load đôi lúc chậm, tính năng CRM cơ bản.'
            }),
        }

        # 2. Setup Lost Reasons
        reasons = {
            'expensive': Reason.search([('name', 'ilike', 'Too expensive')], limit=1) or Reason.create({'name': 'Giá quá cao / Vượt ngân sách'}),
            'competitor': Reason.search([('name', 'ilike', 'We do not have the people')], limit=1) or Reason.create({'name': 'Chọn đối thủ cạnh tranh khác'}),
            'features': Reason.search([('name', 'ilike', 'Not enough features')], limit=1) or Reason.create({'name': 'Thiếu tính năng quan trọng'}),
            'timing': Reason.search([('name', 'ilike', 'project postponed')], limit=1) or Reason.create({'name': 'Khách hàng hoãn / Hủy dự án'}),
        }

        # 3. Create Benchmark Lost Opportunities
        benchmarks = [
            {
                'name': 'Hệ Thống CRM Phân Phối Dược - Dược Hậu Giang',
                'partner': 'Dược Phẩm DHG Corp',
                'revenue': 380000000.0,
                'reason': reasons['expensive'],
                'competitor': comps['MISA'],
                'notes': 'Khách hàng phản hồi giá báo quá đắt so với budget năm nay. Bên MISA chiết khấu 35% nên khách đã ký hợp đồng bên họ.',
                'user': admin,
                'event': 'Vietnam Expo 2026',
            },
            {
                'name': 'Triển Khai POS & CRM Đa Kênh - Chuỗi F88 Express',
                'partner': 'Tập Đoàn F88',
                'revenue': 520000000.0,
                'reason': reasons['competitor'],
                'competitor': comps['Viettel'],
                'notes': 'Tập đoàn ưu tiên hạ tầng bảo mật dữ liệu cấp nhà nước của Viettel Solutions. Rất tiếc hẹn hợp tác cùng SaigonTrade vào dự án sau.',
                'user': user_demo,
                'event': 'AI Summit 2026',
            },
            {
                'name': 'Quản Trị Quan Hệ Khách Hàng - Tập Đoàn Hòa Phát',
                'partner': 'Hòa Phát Group',
                'revenue': 750000000.0,
                'reason': reasons['features'],
                'competitor': comps['Base'],
                'notes': 'Khách chê giao diện demo phức tạp, thiếu tính năng mobile app phê duyệt tức thời mà bên Base.vn đang hỗ trợ rất mượt.',
                'user': admin,
                'event': 'Saigon Business Forum',
            },
            {
                'name': 'Tư Vấn Tự Động Hóa Bán Hàng - Tân Á Đại Thành',
                'partner': 'Tân Á Đại Thành Corp',
                'revenue': 290000000.0,
                'reason': reasons['timing'],
                'competitor': False,
                'notes': 'Hội đồng quản trị quyết định tái cơ cấu bộ máy và đóng băng chi tiêu công nghệ thông tin. Tạm hoãn dự án sang quý 2 năm sau.',
                'user': user_demo,
                'event': 'GEAREA Expo',
            },
            {
                'name': 'Gói CRM Tích Hợp Zalo & TikTok - Mỹ Phẩm Cỏ Mềm',
                'partner': 'Cỏ Mềm HomeLab',
                'revenue': 145000000.0,
                'reason': reasons['expensive'],
                'competitor': comps['1Office'],
                'notes': 'Chi phí triển khai cao hơn ngân sách dự kiến của shop. Bên 1Office chào gói trọn gói rẻ hơn 30 triệu đồng.',
                'user': admin,
                'event': 'Vietnam Expo 2026',
            },
        ]

        created_count = 0
        now = fields.Datetime.now()
        for item in benchmarks:
            partner = Partner.search([('name', '=', item['partner'])], limit=1)
            if not partner:
                partner = Partner.create({'name': item['partner'], 'is_company': True})

            lead = Lead.create({
                'name': item['name'],
                'partner_id': partner.id,
                'expected_revenue': item['revenue'],
                'probability': 0.0,
                'active': False,
                'user_id': item['user'].id,
                'lost_reason_id': item['reason'].id,
                'competitor_id': item['competitor'].id if item['competitor'] else False,
                'lost_notes': item['notes'],
                'lost_date': now,
                'sgt_event': item['event'],
            })
            lead.with_context(bypass_lost_validation=True)._analyze_and_apply_ai_insights(item['notes'])
            created_count += 1

        # Refresh competitor statistics
        Competitor.search([]).recompute_stats()

        return {
            'type': 'ir.actions.client',
            'tag': 'display_notification',
            'params': {
                'title': _('Khởi Tạo Dữ Liệu Benchmark Thành Công'),
                'message': _('Đã tạo %d cơ hội Lost mẫu với đầy đủ phân tích AI từ khóa, đối thủ cạnh tranh và nguyên nhân!') % created_count,
                'type': 'success',
                'sticky': False,
            }
        }

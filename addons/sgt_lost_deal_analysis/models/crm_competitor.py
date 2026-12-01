# -*- coding: utf-8 -*-
from odoo import models, fields, api, _

class CrmCompetitor(models.Model):
    _name = 'crm.competitor'
    _description = 'Competitor Profile'
    _order = 'name asc'

    name = fields.Char(
        string='Competitor Name',
        required=True,
        index=True,
        help="Name of the competitor business/product (e.g. MISA, Viettel, Base.vn)."
    )
    website = fields.Char(
        string='Website',
        help="Competitor website or portal."
    )
    market_share_tier = fields.Selection([
        ('tier_1', 'Tier 1 - Thị phần dẫn đầu / Đại diện lớn'),
        ('tier_2', 'Tier 2 - Đang phát triển mạnh / SME'),
        ('tier_3', 'Tier 3 - Đối thủ ngách / Giá rẻ'),
    ], string='Phân khúc thị phần', default='tier_2')
    strengths = fields.Text(
        string='Điểm mạnh cạnh tranh',
        help="Những lợi thế cốt lõi của đối thủ này (giá rẻ, thương hiệu mạnh, hệ sinh thái,...)"
    )
    weaknesses = fields.Text(
        string='Điểm yếu / Cơ hội khai thác',
        help="Những hạn chế của đối thủ (hỗ trợ chậm, tính năng cứng nhắc, thiếu tùy biến,...)"
    )
    color = fields.Integer(string='Color Index', default=0)
    active = fields.Boolean(string='Active', default=True)

    lost_lead_ids = fields.One2many(
        comodel_name='crm.lead',
        inverse_name='competitor_id',
        string='Lost Deals Against Competitor'
    )
    lost_lead_count = fields.Integer(
        string='Số Deal thất bại',
        compute='_compute_lost_stats',
        store=True,
        help="Số lượng cơ hội kinh doanh bị mất trước đối thủ này."
    )
    lost_revenue_total = fields.Monetary(
        string='Tổng doanh thu thất thoát',
        compute='_compute_lost_stats',
        store=True,
        currency_field='currency_id',
        help="Tổng giá trị doanh thu dự kiến của các deal bị mất trước đối thủ này."
    )
    currency_id = fields.Many2one(
        comodel_name='res.currency',
        string='Tiền tệ',
        default=lambda self: self.env.company.currency_id
    )

    @api.depends('lost_lead_ids.competitor_id', 'lost_lead_ids.expected_revenue', 'lost_lead_ids.active')
    def _compute_lost_stats(self):
        Lead = self.env['crm.lead'].with_context(active_test=False)
        for comp in self:
            leads = Lead.search([('competitor_id', '=', comp.id)])
            comp.lost_lead_count = len(leads)
            comp.lost_revenue_total = sum(leads.mapped('expected_revenue') or [0.0])

    def recompute_stats(self):
        """Force update statistics directly into records."""
        Lead = self.env['crm.lead'].with_context(active_test=False)
        for comp in self:
            leads = Lead.search([('competitor_id', '=', comp.id)])
            comp.write({
                'lost_lead_count': len(leads),
                'lost_revenue_total': sum(leads.mapped('expected_revenue') or [0.0]),
            })
        return True

    def action_view_lost_deals(self):
        self.ensure_one()
        return {
            'name': _("Deals Lost to %s", self.name),
            'type': 'ir.actions.act_window',
            'res_model': 'crm.lead',
            'view_mode': 'list,form,pivot,graph',
            'domain': [('competitor_id', '=', self.id)],
            'context': {'default_competitor_id': self.id, 'active_test': False},
        }

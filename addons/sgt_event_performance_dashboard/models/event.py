# -*- coding: utf-8 -*-
from odoo import models, fields, api, _


class SgtEvent(models.Model):
    _name = 'sgt.event'
    _description = 'SaigonTrade Event / Expo'
    _order = 'date_start desc, id desc'

    name = fields.Char(string='Tên sự kiện / Hội chợ', required=True, index=True)
    code = fields.Char(string='Mã sự kiện', index=True)
    date_start = fields.Date(string='Ngày bắt đầu', index=True)
    date_end = fields.Date(string='Ngày kết thúc')
    location = fields.Char(string='Địa điểm tổ chức')
    country_id = fields.Many2one('res.country', string='Quốc gia tổ chức')
    budget = fields.Float(string='Ngân sách dự toán (VNĐ)', default=0.0)
    cost = fields.Float(string='Chi phí thực tế (VNĐ)', default=0.0, help='Chi phí tổng hợp để tính toán ROI sự kiện')
    user_id = fields.Many2one('res.users', string='Người phụ trách', default=lambda self: self.env.user)
    state = fields.Selection([
        ('draft', 'Dự thảo'),
        ('planned', 'Đã lên kế hoạch'),
        ('in_progress', 'Đang diễn ra'),
        ('done', 'Đã kết thúc'),
        ('cancelled', 'Đã hủy'),
    ], string='Trạng thái', default='done', index=True)
    description = fields.Text(string='Ghi chú / Đánh giá')

    # Liên kết với Leads
    lead_ids = fields.One2many('crm.lead', 'sgt_event_id', string='Cơ hội & Đầu mối từ sự kiện')

    # Computed KPI Metrics
    lead_count = fields.Integer(string='Tổng số Leads', compute='_compute_metrics', store=False)
    contact_count = fields.Integer(string='Số liên hệ mới', compute='_compute_metrics', store=False)
    won_count = fields.Integer(string='Số Deals Won', compute='_compute_metrics', store=False)
    won_revenue = fields.Float(string='Doanh thu Won (VNĐ)', compute='_compute_metrics', store=False)
    conversion_rate = fields.Float(string='Tỷ lệ chuyển đổi (%)', compute='_compute_metrics', store=False)
    net_profit = fields.Float(string='Lợi nhuận ròng (VNĐ)', compute='_compute_metrics', store=False)
    roi = fields.Float(string='ROI (%)', compute='_compute_metrics', store=False)
    cost_per_lead = fields.Float(string='Chi phí / Lead (VNĐ)', compute='_compute_metrics', store=False)

    @api.depends('cost')
    def _compute_metrics(self):
        CrmLead = self.env['crm.lead'].with_context(active_test=False)
        for rec in self:
            leads = CrmLead.search([('sgt_event_id', '=', rec.id)])
            rec.lead_count = len(leads)
            # Đếm số contact liên hệ (partner_id duy nhất)
            partners = leads.mapped('partner_id').filtered(lambda p: p)
            rec.contact_count = len(partners)

            # Deals won
            won_leads = leads.filtered(lambda l: l.active and (l.probability == 100 or (l.stage_id and l.stage_id.is_won)))
            rec.won_count = len(won_leads)
            won_rev = sum(won_leads.mapped('expected_revenue'))
            rec.won_revenue = won_rev

            # Tỷ lệ chuyển đổi
            rec.conversion_rate = round((rec.won_count / rec.lead_count) * 100, 1) if rec.lead_count > 0 else 0.0

            # Lợi nhuận ròng = Doanh thu - Chi phí
            actual_cost = rec.cost or 0.0
            rec.net_profit = won_rev - actual_cost

            # ROI % = ((Doanh thu - Chi phí) / Chi phí) * 100
            if actual_cost > 0:
                rec.roi = round(((won_rev - actual_cost) / actual_cost) * 100, 1)
            else:
                rec.roi = 100.0 if won_rev > 0 else 0.0

            # Cost per Lead (CPL)
            rec.cost_per_lead = round(actual_cost / rec.lead_count, 0) if rec.lead_count > 0 else 0.0

    def action_view_leads(self):
        """Action nút bấm xem danh sách leads của sự kiện"""
        self.ensure_one()
        return {
            'type': 'ir.actions.act_window',
            'name': f'Leads từ sự kiện: {self.name}',
            'res_model': 'crm.lead',
            'view_mode': 'list,kanban,form',
            'domain': [('sgt_event_id', '=', self.id)],
            'context': {'default_sgt_event_id': self.id},
            'target': 'current',
        }

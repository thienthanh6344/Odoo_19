# -*- coding: utf-8 -*-
from odoo import api, fields, models, _

class CalendarEvent(models.Model):
    _inherit = 'calendar.event'

    evaluation_ids = fields.One2many('meeting.evaluation', 'calendar_event_id', string='Phiếu Đánh Giá Tác Phong')
    evaluation_count = fields.Integer(string='Số Lượng Đánh Giá', compute='_compute_evaluation_stats')
    latest_score = fields.Float(string='Điểm Tác Phong Gần Nhất', compute='_compute_evaluation_stats')
    latest_rating = fields.Selection([
        ('excellent', 'Xuất sắc (90-100đ)'),
        ('pass', 'Đạt chuẩn (70-89đ)'),
        ('warning', 'Cần cải thiện (50-69đ)'),
        ('fail', 'Không đạt (<50đ)'),
    ], string='Xếp Loại Tác Phong Gần Nhất', compute='_compute_evaluation_stats')

    @api.depends('evaluation_ids', 'evaluation_ids.total_score', 'evaluation_ids.rating')
    def _compute_evaluation_stats(self):
        for rec in self:
            rec.evaluation_count = len(rec.evaluation_ids)
            if rec.evaluation_ids:
                latest = rec.evaluation_ids.sorted(key=lambda r: r.id, reverse=True)[0]
                rec.latest_score = latest.total_score
                rec.latest_rating = latest.rating
            else:
                rec.latest_score = 0.0
                rec.latest_rating = False

    def action_view_evaluations(self):
        self.ensure_one()
        action = self.env.ref('sgt_meeting_evaluation.action_meeting_evaluation').read()[0]
        action['domain'] = [('calendar_event_id', '=', self.id)]
        action['context'] = {
            'default_calendar_event_id': self.id,
            'default_meeting_title': self.name,
            'default_meeting_date': self.start,
            'default_partner_id': self.partner_ids[0].id if self.partner_ids else False,
            'default_meeting_url': self.videocall_location or '',
        }
        return action

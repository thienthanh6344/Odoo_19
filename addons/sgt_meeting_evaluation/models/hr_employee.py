# -*- coding: utf-8 -*-
from odoo import api, fields, models, _

class HrEmployee(models.Model):
    _inherit = 'hr.employee'

    meeting_evaluation_ids = fields.One2many('meeting.evaluation', 'employee_id', string='Lịch Sử Đánh Giá Meeting')
    meeting_evaluation_count = fields.Integer(string='Số Cuộc Họp Đã Đánh Giá', compute='_compute_meeting_evaluation_stats')
    avg_meeting_compliance_score = fields.Float(string='Điểm Tác Phong Trung Bình', compute='_compute_meeting_evaluation_stats')

    @api.depends('meeting_evaluation_ids', 'meeting_evaluation_ids.total_score')
    def _compute_meeting_evaluation_stats(self):
        for rec in self:
            rec.meeting_evaluation_count = len(rec.meeting_evaluation_ids)
            if rec.meeting_evaluation_ids:
                total = sum(rec.meeting_evaluation_ids.mapped('total_score'))
                rec.avg_meeting_compliance_score = round(total / len(rec.meeting_evaluation_ids), 1)
            else:
                rec.avg_meeting_compliance_score = 0.0

    def action_view_meeting_evaluations(self):
        self.ensure_one()
        action = self.env.ref('sgt_meeting_evaluation.action_meeting_evaluation').read()[0]
        action['domain'] = [('employee_id', '=', self.id)]
        action['context'] = {'default_employee_id': self.id}
        return action

# -*- coding: utf-8 -*-
from odoo import api, fields, models

class MeetingEvaluationLine(models.Model):
    _name = 'meeting.evaluation.line'
    _description = 'Chi Tiết Tiêu Chí Đánh Giá Meeting (Evaluation Line)'
    _order = 'sequence, id'

    evaluation_id = fields.Many2one('meeting.evaluation', string='Phiếu Đánh Giá', ondelete='cascade', required=True, index=True)
    sequence = fields.Integer(string='Thứ Tự', default=10)
    criterion_type = fields.Selection([
        ('uniform', '1. Đồng phục công ty (Company Uniform)'),
        ('badge', '2. Thẻ đeo nhân viên (Employee Badge / Lanyard)'),
        ('logo', '3. Logo công ty (Company Logo Presence)'),
        ('background', '4. Background công ty (Company Background)'),
        ('other', 'Tiêu chí bổ sung khác'),
    ], string='Phân Loại Tiêu Chí', required=True, default='uniform')
    name = fields.Char(string='Tên Tiêu Chí', required=True)
    standard_requirement = fields.Text(string='Yêu Cầu Quy Chuẩn')
    
    status = fields.Selection([
        ('compliant', 'Đạt chuẩn (Compliant)'),
        ('partial', 'Đạt một phần (Partial)'),
        ('non_compliant', 'Không đạt (Non-compliant)'),
    ], string='Kết Quả', required=True, default='non_compliant')

    max_score = fields.Float(string='Điểm Tối Đa', default=25.0)
    score = fields.Float(string='Điểm Đạt Được', default=0.0)
    compliance_percent = fields.Float(string='Tỷ Lệ Tuân Thủ (%)', compute='_compute_compliance_percent', store=True)

    evidence_text = fields.Text(string='Căn Cứ / Bằng Chứng Đánh Giá')
    notes = fields.Text(string='Ghi Chú Khắc Phục / Đề Xuất')
    evidence_image = fields.Binary(string='Ảnh Bằng Chứng Cắt Lọc', attachment=True)

    @api.depends('score', 'max_score')
    def _compute_compliance_percent(self):
        for rec in self:
            rec.compliance_percent = (rec.score / rec.max_score * 100.0) if rec.max_score > 0 else 0.0

    @api.onchange('status', 'max_score')
    def _onchange_status(self):
        for rec in self:
            if rec.status == 'compliant':
                rec.score = rec.max_score
            elif rec.status == 'partial':
                rec.score = round(rec.max_score * 0.5, 1)
            else:
                rec.score = 0.0

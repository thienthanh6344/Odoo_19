# -*- coding: utf-8 -*-
from odoo import fields, models

class MeetingEvaluationCriteria(models.Model):
    _name = 'meeting.evaluation.criteria'
    _description = 'Tiêu Chuẩn Đánh Giá Cuộc Họp (Meeting Evaluation Criteria)'
    _order = 'sequence, id'

    name = fields.Char(string='Tên Tiêu Chí', required=True, translate=True)
    code = fields.Selection([
        ('uniform', 'Đồng phục công ty (Company Uniform)'),
        ('badge', 'Thẻ đeo nhân viên (Employee Badge / Lanyard)'),
        ('logo', 'Logo công ty (Company Logo Presence)'),
        ('background', 'Background công ty (Company Background)'),
        ('other', 'Tiêu chí mở rộng khác'),
    ], string='Mã Tiêu Chí', required=True, default='uniform')
    sequence = fields.Integer(string='Thứ tự', default=10)
    max_score = fields.Float(string='Điểm Tối Đa', default=25.0)
    standard_requirement = fields.Text(string='Yêu Cầu Quy Chuẩn Chuẩn SGT')
    description = fields.Text(string='Mô Tả Hướng Dẫn Chấm Điểm')
    active = fields.Boolean(string='Đang áp dụng', default=True)

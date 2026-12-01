# -*- coding: utf-8 -*-
from odoo import fields, models

class MeetingEvaluationScreenshot(models.Model):
    _name = 'meeting.evaluation.screenshot'
    _description = 'Ảnh Chụp Bằng Chứng Cuộc Họp (Meeting Evaluation Screenshot)'
    _order = 'timestamp_sec, id'

    evaluation_id = fields.Many2one('meeting.evaluation', string='Phiếu Đánh Giá', ondelete='cascade', required=True, index=True)
    name = fields.Char(string='Mô Tả Bằng Chứng', default='Ảnh chụp từ cuộc họp')
    timestamp_sec = fields.Integer(string='Thời Điểm (Giây)', default=0, help='Giây thứ mấy trong video cuộc họp')
    timestamp_formatted = fields.Char(string='Mốc Thời Gian', compute='_compute_timestamp_formatted', store=True)

    image = fields.Binary(string='Hình Ảnh Bằng Chứng', attachment=True, required=True)
    image_filename = fields.Char(string='Tên File Ảnh', default='meeting_snapshot.jpg')

    participant_type = fields.Selection([
        ('employee', '👤 Nhân viên Saigon Trade'),
        ('partner', '🤝 Khách hàng / Đối tác'),
        ('presentation', '🖥️ Slide / Trình chiếu'),
    ], string='Đối Tượng', default='employee', required=True, index=True)
    person_name = fields.Char(string='Họ & Tên Người Trong Ảnh', help='Tên của nhân viên hoặc khách hàng trong khung hình')
    is_evaluated = fields.Boolean(string='Chấm Điểm Tác Phong', default=True, help='Chỉ những ảnh của nhân viên mới được đưa vào tính điểm tác phong SGT')

    detected_uniform = fields.Boolean(string='Phát Hiện Đồng Phục (Đỏ SGT)', default=False)
    detected_badge = fields.Boolean(string='Phát Hiện Thẻ Đeo', default=False)
    detected_logo = fields.Boolean(string='Phát Hiện Logo SGT', default=False)
    detected_background = fields.Boolean(string='Phát Hiện Background SGT', default=False)
    ai_detection_notes = fields.Text(string='Ghi Chú Phân Tích Khung Hình')

    def _compute_timestamp_formatted(self):
        for rec in self:
            mins = rec.timestamp_sec // 60
            secs = rec.timestamp_sec % 60
            rec.timestamp_formatted = f"{mins:02d}:{secs:02d}"

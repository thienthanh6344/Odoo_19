# -*- coding: utf-8 -*-
from odoo import fields, models

class ResConfigSettings(models.TransientModel):
    _inherit = 'res.config.settings'

    meeting_uniform_weight = fields.Float(
        string='Trọng số Đồng phục (%)',
        default=25.0,
        config_parameter='sgt_meeting_evaluation.uniform_weight'
    )
    meeting_badge_weight = fields.Float(
        string='Trọng số Thẻ đeo (%)',
        default=25.0,
        config_parameter='sgt_meeting_evaluation.badge_weight'
    )
    meeting_logo_weight = fields.Float(
        string='Trọng số Logo (%)',
        default=25.0,
        config_parameter='sgt_meeting_evaluation.logo_weight'
    )
    meeting_background_weight = fields.Float(
        string='Trọng số Background (%)',
        default=25.0,
        config_parameter='sgt_meeting_evaluation.background_weight'
    )

    meeting_pass_score = fields.Float(
        string='Điểm Sàn Đạt Chuẩn',
        default=70.0,
        config_parameter='sgt_meeting_evaluation.pass_score'
    )
    meeting_excellent_score = fields.Float(
        string='Điểm Xếp Loại Xuất Sắc',
        default=90.0,
        config_parameter='sgt_meeting_evaluation.excellent_score'
    )

    meeting_gemini_api_key = fields.Char(
        string='Gemini API Key (Chấm điểm Vision AI)',
        config_parameter='sgt_meeting_evaluation.gemini_api_key',
        help='API Key của Google Gemini dùng phân tích thị giác hình ảnh và video cuộc họp.'
    )
    meeting_gemini_model = fields.Char(
        string='Mô hình Gemini (Meeting Evaluation)',
        default='gemini-2.5-flash',
        config_parameter='sgt_meeting_evaluation.gemini_model'
    )

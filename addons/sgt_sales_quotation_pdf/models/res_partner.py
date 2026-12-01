# -*- coding: utf-8 -*-
from odoo import models, fields


class ResPartner(models.Model):
    _inherit = 'res.partner'

    customer_segment = fields.Selection(
        selection=[
            ('standard', 'Doanh Nghiệp Tiêu Chuẩn (Standard B2B)'),
            ('vip', 'Khách Hàng VIP / Tập Đoàn (VIP & Enterprise)'),
            ('tech', 'Đối Tác Công Nghệ / SaaS (Tech & Digital)'),
        ],
        string='Phân Khúc Khách Hàng',
        default='standard',
        tracking=True,
        help='Phân khúc khách hàng quyết định phong cách mẫu Báo giá tự động (Template Style).'
    )

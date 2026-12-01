# -*- coding: utf-8 -*-
from odoo import models, fields, api


class CrmLead(models.Model):
    _inherit = 'crm.lead'

    sgt_event_id = fields.Many2one(
        'sgt.event',
        string='Sự kiện / Hội chợ (Sgt Event)',
        index=True,
        help='Sự kiện hoặc hội chợ triển lãm thu hút đầu mối / cơ hội này'
    )

    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            # Tự động gán sgt_event_id nếu người dùng nhập sgt_event hoặc x_event dạng text
            if not vals.get('sgt_event_id'):
                event_name = vals.get('sgt_event') or vals.get('x_event')
                if event_name:
                    event = self.env['sgt.event'].search([('name', '=', event_name)], limit=1)
                    if event:
                        vals['sgt_event_id'] = event.id
            elif vals.get('sgt_event_id'):
                event = self.env['sgt.event'].browse(vals['sgt_event_id'])
                if event.exists():
                    if not vals.get('sgt_event'):
                        vals['sgt_event'] = event.name
                    if not vals.get('x_event'):
                        vals['x_event'] = event.name
                    if event.location and not vals.get('sgt_event_location'):
                        vals['sgt_event_location'] = event.location
        return super().create(vals_list)

    def write(self, vals):
        # Đồng bộ ngược tên sự kiện text nếu chọn sgt_event_id
        if 'sgt_event_id' in vals and vals['sgt_event_id']:
            event = self.env['sgt.event'].browse(vals['sgt_event_id'])
            if event.exists():
                vals['sgt_event'] = event.name
                vals['x_event'] = event.name
                if event.location and not vals.get('sgt_event_location'):
                    vals['sgt_event_location'] = event.location
        return super().write(vals)

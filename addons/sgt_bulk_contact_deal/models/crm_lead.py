from odoo import fields, models


class CrmLead(models.Model):
    _inherit = "crm.lead"

    sgt_event = fields.Char(string="Event", index=True, copy=False)
    sgt_event_location = fields.Char(string="Event Location", copy=False)

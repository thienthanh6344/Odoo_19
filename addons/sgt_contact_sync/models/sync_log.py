from odoo import fields, models


class SgtContactSyncLog(models.Model):
    _name = "sgt.contact.sync.log"
    _description = "SGT Contact Synchronization Log"
    _order = "attempted_at desc, id desc"

    lead_id = fields.Many2one("crm.lead", required=True, ondelete="cascade", index=True)
    remote_config_id = fields.Many2one("sgt.remote.odoo", ondelete="set null")
    local_partner_id = fields.Many2one("res.partner", ondelete="set null")
    remote_partner_id = fields.Integer(readonly=True)
    status = fields.Selection(
        [("started", "Started"), ("success", "Success"), ("error", "Error")],
        required=True,
        default="started",
        index=True,
    )
    attempted_at = fields.Datetime(required=True, default=fields.Datetime.now, readonly=True)
    payload_json = fields.Text(readonly=True)
    error_message = fields.Text(readonly=True)

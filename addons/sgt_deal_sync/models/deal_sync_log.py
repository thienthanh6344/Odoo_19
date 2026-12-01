from odoo import fields, models


class SgtDealSyncLog(models.Model):
    _name = "sgt.deal.sync.log"
    _description = "SGT Deal Sync Attempt Log"
    _order = "attempt_date desc, id desc"

    lead_id = fields.Many2one(
        "crm.lead",
        string="CRM Deal",
        required=True,
        ondelete="cascade",
        index=True,
    )
    attempt_date = fields.Datetime(
        string="Attempt Date",
        default=fields.Datetime.now,
        readonly=True,
    )
    status = fields.Selection(
        [
            ("success", "Success"),
            ("error", "Error"),
        ],
        string="Status",
        required=True,
        readonly=True,
    )
    remote_deal_id = fields.Integer(
        string="Remote Deal ID",
        readonly=True,
    )
    error_message = fields.Text(
        string="Error Details",
        readonly=True,
    )
    sync_type = fields.Selection(
        [
            ("auto", "Automatic on Create"),
            ("manual", "Manual Retry"),
            ("cron", "Cron Auto-Retry"),
        ],
        string="Sync Type",
        default="auto",
        readonly=True,
    )

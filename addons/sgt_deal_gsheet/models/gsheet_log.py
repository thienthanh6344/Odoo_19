# -*- coding: utf-8 -*-
from odoo import fields, models


class SgtDealGSheetLog(models.Model):
    _name = "sgt.deal.gsheet.log"
    _description = "Google Sheet Deal Sync Log"
    _order = "create_date desc, id desc"

    queue_id = fields.Many2one(
        "sgt.deal.gsheet.queue",
        string="Queue Entry",
        ondelete="cascade",
        index=True,
    )
    lead_id = fields.Many2one(
        "crm.lead",
        string="CRM Deal",
        ondelete="cascade",
        index=True,
    )
    sync_time = fields.Datetime(
        string="Sync Timestamp",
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
    mode = fields.Char(
        string="Sync Mode",
        readonly=True,
    )
    payload = fields.Text(
        string="Payload Sent (JSON Row)",
        readonly=True,
    )
    response = fields.Text(
        string="Response Received",
        readonly=True,
    )
    error_message = fields.Text(
        string="Error Details",
        readonly=True,
    )

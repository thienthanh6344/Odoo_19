# -*- coding: utf-8 -*-
from odoo import fields, models


class SgtHubSpotSyncLog(models.Model):
    _name = "sgt.hubspot.sync.log"
    _description = "SGT HubSpot Contact Sync Log"
    _order = "create_date desc, id desc"

    sync_date = fields.Datetime(
        string="Execution Time",
        default=fields.Datetime.now,
        readonly=True,
    )
    sync_mode = fields.Selection(
        [
            ("incremental", "Incremental"),
            ("full", "Full Sync"),
        ],
        string="Sync Mode",
        required=True,
        default="incremental",
        readonly=True,
    )
    status = fields.Selection(
        [
            ("success", "Success"),
            ("error", "Error"),
        ],
        string="Status",
        required=True,
        default="success",
        readonly=True,
    )
    fetched = fields.Integer(string="Fetched Contacts", readonly=True, default=0)
    created = fields.Integer(string="Created Contacts", readonly=True, default=0)
    updated = fields.Integer(string="Updated Contacts", readonly=True, default=0)
    skipped = fields.Integer(string="Skipped Contacts", readonly=True, default=0)
    errors = fields.Integer(string="Error Count", readonly=True, default=0)
    message = fields.Text(string="Summary / Error Message", readonly=True)
    details = fields.Text(string="Detailed Log", readonly=True)

# -*- coding: utf-8 -*-
from odoo import fields, models


class SgtGSheetImportRowLog(models.Model):
    _name = "sgt.gsheet.import.row.log"
    _description = "Google Sheet Import Row Log"
    _order = "create_date desc, id desc"

    job_id = fields.Many2one(
        "sgt.gsheet.import.job",
        string="Import Job",
        ondelete="cascade",
        index=True,
    )
    row_index = fields.Integer(
        string="Sheet Row Index",
        readonly=True,
    )
    row_id = fields.Char(
        string="Queue ID / Key",
        readonly=True,
        index=True,
    )
    status = fields.Selection(
        [
            ("success", "Success"),
            ("error", "Error"),
            ("skipped", "Skipped / Duplicate"),
        ],
        string="Result Status",
        readonly=True,
    )
    deal_name = fields.Char(
        string="Deal Name",
        readonly=True,
    )
    contact_name = fields.Char(
        string="Contact Name",
        readonly=True,
    )
    phone = fields.Char(
        string="Phone",
        readonly=True,
    )
    email = fields.Char(
        string="Email",
        readonly=True,
    )
    event = fields.Char(
        string="Event",
        readonly=True,
    )
    amount = fields.Float(
        string="Expected Revenue",
        readonly=True,
    )
    lead_id = fields.Many2one(
        "crm.lead",
        string="Created Deal",
        readonly=True,
    )
    lead_deal_id = fields.Char(
        string="External Deal ID",
        related="lead_id.x_deal_id",
        store=True,
        readonly=True,
    )
    error_details = fields.Text(
        string="Error Details",
        readonly=True,
    )
    retry_count = fields.Integer(
        string="Retry Count",
        readonly=True,
    )

# -*- coding: utf-8 -*-
from odoo import fields, models


class CrmLead(models.Model):
    _inherit = "crm.lead"

    x_queue_id = fields.Char(
        string="Queue ID",
        index=True,
        copy=False,
        help="Unique identifier from Google Sheet Queue row (e.g. Q0001) for concurrency locking and idempotency",
    )
    x_gsheet_row_id = fields.Char(
        string="Google Sheet Queue ID",
        index=True,
        copy=False,
        help="Unique identifier from Google Sheet Queue row used for concurrency locking and idempotency",
    )
    x_gsheet_imported = fields.Boolean(
        string="Imported from Google Sheet",
        default=False,
        copy=False,
        index=True,
    )

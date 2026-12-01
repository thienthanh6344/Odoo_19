# -*- coding: utf-8 -*-
from odoo import fields, models


class ResConfigSettings(models.TransientModel):
    _inherit = "res.config.settings"

    gsheet_import_spreadsheet_id = fields.Char(
        string="Import Spreadsheet ID",
        config_parameter="sgt_gsheet_importer.spreadsheet_id",
        help="Google Sheets ID where CRM Deal queue rows are stored",
    )
    gsheet_import_sheet_name = fields.Char(
        string="Import Sheet Tab Name",
        default="Import Queue",
        config_parameter="sgt_gsheet_importer.sheet_name",
        help="Tab name in the spreadsheet containing queue rows (default: Import Queue)",
    )
    gsheet_import_mode = fields.Selection(
        [
            ("mock", "Mock / Simulator (Local)"),
            ("webhook", "Google Apps Script Webhook"),
            ("api", "Google Sheets REST API v4"),
        ],
        string="Import Sync Mode",
        default="mock",
        config_parameter="sgt_gsheet_importer.mode",
        help="Queue communication mode",
    )
    gsheet_import_webhook_url = fields.Char(
        string="Import Webhook URL",
        config_parameter="sgt_gsheet_importer.webhook_url",
        help="Google Apps Script Web App URL for reading & updating rows",
    )
    gsheet_import_service_account_json = fields.Text(
        string="Google Service Account JSON",
        help="GCP Service Account credentials for API v4",
    )
    gsheet_import_batch_size = fields.Integer(
        string="Max Rows per Batch",
        default=20,
        config_parameter="sgt_gsheet_importer.batch_size",
        help="Maximum rows to fetch and process in a single execution",
    )
    gsheet_import_max_retries = fields.Integer(
        string="Max Retries for ERROR Rows",
        default=3,
        config_parameter="sgt_gsheet_importer.max_retries",
        help="Maximum attempts to process a failing row before abandoning",
    )
    gsheet_import_auto_create_partner = fields.Boolean(
        string="Auto Create / Match Contact",
        default=True,
        config_parameter="sgt_gsheet_importer.auto_create_partner",
        help="Automatically search and link or create res.partner from phone/email",
    )

    def get_values(self):
        res = super(ResConfigSettings, self).get_values()
        params = self.env["ir.config_parameter"].sudo()
        res.update(
            gsheet_import_service_account_json=params.get_param("sgt_gsheet_importer.service_account_json", default=""),
        )
        return res

    def set_values(self):
        super(ResConfigSettings, self).set_values()
        params = self.env["ir.config_parameter"].sudo()
        params.set_param("sgt_gsheet_importer.service_account_json", self.gsheet_import_service_account_json or "")

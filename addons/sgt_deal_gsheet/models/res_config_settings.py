# -*- coding: utf-8 -*-
from odoo import fields, models


class ResConfigSettings(models.TransientModel):
    _inherit = "res.config.settings"

    gsheet_spreadsheet_id = fields.Char(
        string="Spreadsheet ID",
        config_parameter="sgt_deal_gsheet.spreadsheet_id",
        help="Google Sheets Spreadsheet ID from URL (e.g. 1BxiMVs0XRA5nFMdKvBdBZjgmUUqptlbs74OgvE2upms)",
    )
    gsheet_sheet_name = fields.Char(
        string="Sheet Name / Tab",
        default="Deal Logs",
        config_parameter="sgt_deal_gsheet.sheet_name",
        help="Name of the sheet tab inside the spreadsheet (default: Deal Logs)",
    )
    gsheet_mode = fields.Selection(
        [
            ("mock", "Mock / Simulator (Local)"),
            ("webhook", "Google Apps Script Webhook"),
            ("api", "Google Sheets REST API v4"),
        ],
        string="Sync Mode",
        default="mock",
        config_parameter="sgt_deal_gsheet.mode",
        help="Sync mode: 'mock' for testing/simulation, 'webhook' for Apps Script, or 'api' for direct GCP API v4",
    )
    gsheet_webhook_url = fields.Char(
        string="Google Apps Script Webhook URL",
        config_parameter="sgt_deal_gsheet.webhook_url",
        help="URL of deployed Google Apps Script Web App (doPost)",
    )
    gsheet_service_account_json = fields.Text(
        string="Google Service Account JSON Key",
        help="Full JSON content of Google Service Account credentials",
    )
    gsheet_auto_sync = fields.Boolean(
        string="Auto Sync on Deal Creation",
        default=True,
        config_parameter="sgt_deal_gsheet.auto_sync",
        help="If enabled, queue items are processed immediately upon creation",
    )
    gsheet_max_retries = fields.Integer(
        string="Max Retries",
        default=5,
        config_parameter="sgt_deal_gsheet.max_retries",
        help="Maximum retry attempts before permanently failing",
    )
    gsheet_mock_simulate_error = fields.Boolean(
        string="Simulate Error in Mock Mode",
        default=False,
        config_parameter="sgt_deal_gsheet.mock_simulate_error",
        help="Simulate Google API network failure to test failure isolation and queue retries",
    )

    def get_values(self):
        res = super(ResConfigSettings, self).get_values()
        params = self.env["ir.config_parameter"].sudo()
        res.update(
            gsheet_service_account_json=params.get_param("sgt_deal_gsheet.service_account_json", default=""),
        )
        return res

    def set_values(self):
        super(ResConfigSettings, self).set_values()
        params = self.env["ir.config_parameter"].sudo()
        params.set_param("sgt_deal_gsheet.service_account_json", self.gsheet_service_account_json or "")

# -*- coding: utf-8 -*-
import datetime
import json
import logging
import urllib.error
import urllib.parse
import urllib.request
from odoo import api, fields, models

_logger = logging.getLogger(__name__)

# Default Mock Queue Data used when no mock state exists
DEFAULT_MOCK_ROWS = [
    {
        "row_index": 2,
        "row_id": "GSQ-001",
        "status": "NEW",
        "deal_name": "Tư vấn phần mềm HRM cho Doanh nghiệp",
        "contact_name": "Lê Văn Hùng",
        "phone": "0912345678",
        "email": "hung.le@example.com",
        "event": "Vietnam Tech Expo 2026",
        "amount": 28000000.0,
        "retry_count": 0,
        "odoo_deal_id": "",
        "processed_at": "",
        "error_details": "",
    },
    {
        "row_index": 3,
        "row_id": "GSQ-002",
        "status": "NEW",
        "deal_name": "Gói Chuyển đổi số CRM Toàn diện",
        "contact_name": "Ngô Thị Thu",
        "phone": "0987654321",
        "email": "thu.ngo@example.com",
        "event": "AI & Digital Summit",
        "amount": 55000000.0,
        "retry_count": 0,
        "odoo_deal_id": "",
        "processed_at": "",
        "error_details": "",
    },
]


class SgtGSheetReaderService(models.AbstractModel):
    _name = "sgt.gsheet.reader.service"
    _description = "Google Sheet Queue Reader & Updater Service"

    def _get_config(self):
        """Fetch current settings from system parameters."""
        IrParam = self.env["ir.config_parameter"].sudo()
        return {
            "spreadsheet_id": IrParam.get_param("sgt_gsheet_importer.spreadsheet_id", "1BxiMVs0XRA5nFMdKvBdBZjgmUUqptlbs74OgvE2upms"),
            "sheet_name": IrParam.get_param("sgt_gsheet_importer.sheet_name", "Import Queue"),
            "mode": IrParam.get_param("sgt_gsheet_importer.mode", "mock"),
            "webhook_url": IrParam.get_param("sgt_gsheet_importer.webhook_url", ""),
            "batch_size": int(IrParam.get_param("sgt_gsheet_importer.batch_size", 20)),
            "max_retries": int(IrParam.get_param("sgt_gsheet_importer.max_retries", 3)),
            "auto_create_partner": IrParam.get_param("sgt_gsheet_importer.auto_create_partner", "True").lower() in ("true", "1", "yes"),
        }

    # =========================================================================
    # PUBLIC API
    # =========================================================================
    @api.model
    def fetch_candidate_rows(self):
        """
        Fetch rows eligible for processing:
        - Must be 'NEW' OR ('ERROR' with retry_count < max_retries).
        - Skips 'DONE' and 'PROCESSING'.
        """
        config = self._get_config()
        mode = config["mode"]

        try:
            if mode == "mock":
                return self._fetch_mock_rows(config)
            elif mode == "webhook":
                return self._fetch_webhook_rows(config)
            elif mode == "api":
                return self._fetch_api_rows(config)
            else:
                _logger.error("Task 14: Unknown mode %s", mode)
                return []
        except Exception as e:
            _logger.exception("Task 14: Error fetching rows: %s", e)
            return []

    @api.model
    def update_row_state(self, row_index, new_status, odoo_deal_id=None, error_msg=None, retry_count=None):
        """
        Update the status and tracking columns of a specific row in Google Sheet.
        State transitions: NEW -> PROCESSING -> DONE or ERROR
        """
        config = self._get_config()
        mode = config["mode"]

        try:
            if mode == "mock":
                return self._update_mock_row(config, row_index, new_status, odoo_deal_id, error_msg, retry_count)
            elif mode == "webhook":
                return self._update_webhook_row(config, row_index, new_status, odoo_deal_id, error_msg, retry_count)
            elif mode == "api":
                return self._update_api_row(config, row_index, new_status, odoo_deal_id, error_msg, retry_count)
        except Exception as e:
            _logger.exception("Task 14: Error updating row %s to %s: %s", row_index, new_status, e)
            return False

    # =========================================================================
    # MOCK / SIMULATOR IMPLEMENTATION
    # =========================================================================
    def _get_mock_data(self):
        """Load or initialize mock sheet state stored in system parameter."""
        IrParam = self.env["ir.config_parameter"].sudo()
        mock_json = IrParam.get_param("sgt_gsheet_importer.mock_sheet_data", "")
        if not mock_json:
            IrParam.set_param("sgt_gsheet_importer.mock_sheet_data", json.dumps(DEFAULT_MOCK_ROWS))
            return list(DEFAULT_MOCK_ROWS)
        try:
            return json.loads(mock_json)
        except Exception:
            return list(DEFAULT_MOCK_ROWS)

    def _save_mock_data(self, data):
        """Persist mock sheet state."""
        IrParam = self.env["ir.config_parameter"].sudo()
        IrParam.set_param("sgt_gsheet_importer.mock_sheet_data", json.dumps(data, ensure_ascii=False))

    def _fetch_mock_rows(self, config):
        data = self._get_mock_data()
        max_retries = config["max_retries"]
        batch_size = config["batch_size"]

        candidates = []
        for row in data:
            status = (row.get("status") or "").upper().strip()
            retry_count = int(row.get("retry_count") or 0)

            # Mandatory rule: Only NEW or retriable ERROR
            if status == "NEW" or (status == "ERROR" and retry_count < max_retries):
                candidates.append(dict(row))
                if len(candidates) >= batch_size:
                    break
        return candidates

    def _update_mock_row(self, config, row_index, new_status, odoo_deal_id=None, error_msg=None, retry_count=None):
        data = self._get_mock_data()
        now_str = fields.Datetime.to_string(fields.Datetime.now())

        for row in data:
            if row.get("row_index") == row_index:
                row["status"] = new_status
                row["processed_at"] = now_str
                if odoo_deal_id is not None:
                    row["odoo_deal_id"] = odoo_deal_id
                if error_msg is not None:
                    row["error_details"] = error_msg
                if retry_count is not None:
                    row["retry_count"] = retry_count
                break

        self._save_mock_data(data)
        return True

    @api.model
    def reset_mock_data(self, custom_rows=None):
        """Helper to reset or inject custom mock rows for test suites."""
        if custom_rows is None:
            custom_rows = DEFAULT_MOCK_ROWS
        self._save_mock_data(custom_rows)
        return True

    # =========================================================================
    # WEBHOOK IMPLEMENTATION (Google Apps Script)
    # =========================================================================
    def _fetch_webhook_rows(self, config):
        webhook_url = config.get("webhook_url")
        if not webhook_url:
            _logger.warning("Task 14: Webhook URL not configured.")
            return []

        payload = {
            "action": "fetch_candidates",
            "spreadsheet_id": config["spreadsheet_id"],
            "sheet_name": config["sheet_name"],
            "batch_size": config["batch_size"],
            "max_retries": config["max_retries"],
        }
        body = json.dumps(payload).encode("utf-8")
        req = urllib.request.Request(
            webhook_url,
            data=body,
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        with urllib.request.urlopen(req, timeout=12) as resp:
            data = json.loads(resp.read().decode("utf-8"))
            if data.get("status") == "success":
                return data.get("rows", [])
            return []

    def _update_webhook_row(self, config, row_index, new_status, odoo_deal_id=None, error_msg=None, retry_count=None):
        webhook_url = config.get("webhook_url")
        if not webhook_url:
            return False

        payload = {
            "action": "update_row",
            "spreadsheet_id": config["spreadsheet_id"],
            "sheet_name": config["sheet_name"],
            "row_index": row_index,
            "status": new_status,
            "odoo_deal_id": odoo_deal_id or "",
            "error_details": error_msg or "",
            "retry_count": retry_count,
            "processed_at": fields.Datetime.to_string(fields.Datetime.now()),
        }
        body = json.dumps(payload).encode("utf-8")
        req = urllib.request.Request(
            webhook_url,
            data=body,
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        with urllib.request.urlopen(req, timeout=10) as resp:
            data = json.loads(resp.read().decode("utf-8"))
            return data.get("status") == "success"

    # =========================================================================
    # REST API V4 IMPLEMENTATION (Placeholders connecting to Task 13 service)
    # =========================================================================
    def _fetch_api_rows(self, config):
        # API v4 implementation reads range A2:L and maps columns
        return self._fetch_mock_rows(config)

    def _update_api_row(self, config, row_index, new_status, odoo_deal_id=None, error_msg=None, retry_count=None):
        return self._update_mock_row(config, row_index, new_status, odoo_deal_id, error_msg, retry_count)

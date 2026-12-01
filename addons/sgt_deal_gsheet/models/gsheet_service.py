# -*- coding: utf-8 -*-
import base64
import json
import logging
import os
import time
import urllib.error
import urllib.parse
import urllib.request
from odoo import models

_logger = logging.getLogger(__name__)


class SgtGSheetService(models.AbstractModel):
    _name = "sgt.deal.gsheet.service"
    _description = "Google Sheet API & Webhook Service Helper"

    def _get_config(self):
        """
        Retrieve current Google Sheet synchronization configuration.
        Prioritizes environment variables from .env / docker environment for security,
        with fallback to ir.config_parameter.
        """
        IrParam = self.env["ir.config_parameter"].sudo()
        spreadsheet_id = os.environ.get("GSHEET_SPREADSHEET_ID") or IrParam.get_param("sgt_deal_gsheet.spreadsheet_id", "1BxiMVs0XRA5nFMdKvBdBZjgmUUqptlbs74OgvE2upms")
        sheet_name = os.environ.get("GSHEET_SHEET_NAME") or IrParam.get_param("sgt_deal_gsheet.sheet_name", "Deal Logs")
        mode = os.environ.get("GSHEET_MODE") or IrParam.get_param("sgt_deal_gsheet.mode", "mock")
        webhook_url = os.environ.get("GSHEET_WEBHOOK_URL") or IrParam.get_param("sgt_deal_gsheet.webhook_url", "")
        service_account_json = os.environ.get("GSHEET_SERVICE_ACCOUNT_JSON") or IrParam.get_param("sgt_deal_gsheet.service_account_json", "")
        mock_simulate_error = IrParam.get_param("sgt_deal_gsheet.mock_simulate_error", "False").lower() in ("true", "1", "yes")

        return {
            "spreadsheet_id": spreadsheet_id,
            "sheet_name": sheet_name,
            "mode": mode,
            "webhook_url": webhook_url,
            "service_account_json": service_account_json,
            "mock_simulate_error": mock_simulate_error,
        }

    def append_deal_row(self, values_list):
        """
        Append a row of 11 values to Google Sheet.
        Safe method: Catches all errors and returns (success: bool, message: str, details: dict).
        Never raises exceptions to caller.
        """
        config = self._get_config()
        mode = config["mode"]

        try:
            if mode == "mock":
                return self._append_mock(config, values_list)
            elif mode == "webhook":
                return self._append_webhook(config, values_list)
            elif mode == "api":
                return self._append_google_api(config, values_list)
            else:
                return False, f"Unsupported Google Sheet sync mode: {mode}", {}
        except Exception as e:
            _logger.exception("Task 13: Unhandled exception in append_deal_row: %s", e)
            return False, f"Unexpected error during Google Sheet sync: {str(e)}", {}

    def _append_mock(self, config, values_list):
        """Simulator mode for automated testing and offline environments."""
        if config["mock_simulate_error"]:
            err_msg = "Simulated Error: Google Sheets API 503 Service Unavailable / Quota Exceeded (Testing failure isolation)"
            _logger.warning("Task 13 (Mock Mode): %s", err_msg)
            return False, err_msg, {"mode": "mock", "simulated": True, "error": err_msg}

        _logger.info("Task 13 (Mock Mode): Successfully logged deal to Google Sheet: %s", values_list[0] if values_list else "")
        return True, "Simulated append to Google Sheet completed successfully", {
            "mode": "mock",
            "spreadsheet_id": config["spreadsheet_id"],
            "sheet_name": config["sheet_name"],
            "row_values": values_list,
        }

    def _append_webhook(self, config, values_list):
        """Send row data to a Google Apps Script Webhook."""
        webhook_url = (config.get("webhook_url") or "").strip()
        if not webhook_url:
            return False, "Google Apps Script Webhook URL is not configured.", {}

        payload = {
            "action": "append_row",
            "sheet_name": config.get("sheet_name") or "Deal Logs",
            "row": values_list,
        }
        sp_id = (config.get("spreadsheet_id") or "").strip()
        if sp_id and sp_id != "1BxiMVs0XRA5nFMdKvBdBZjgmUUqptlbs74OgvE2upms":
            payload["spreadsheet_id"] = sp_id
        body = json.dumps(payload).encode("utf-8")
        req = urllib.request.Request(
            webhook_url,
            data=body,
            headers={"Content-Type": "application/json", "User-Agent": "Odoo19-SGT-Logger/1.0"},
            method="POST",
        )

        try:
            with urllib.request.urlopen(req, timeout=10) as resp:
                resp_text = resp.read().decode("utf-8", errors="replace")
                try:
                    data = json.loads(resp_text)
                    if isinstance(data, dict) and data.get("status") == "error":
                        return False, data.get("message", "Webhook returned error status"), data
                    return True, "Row appended to Google Sheet via Webhook successfully", data
                except Exception:
                    return True, "Webhook responded with HTTP 200", {"raw_response": resp_text}
        except urllib.error.HTTPError as e:
            err_body = e.read().decode("utf-8", errors="replace")
            return False, f"Google Webhook HTTP {e.code}: {err_body}", {"code": e.code, "body": err_body}
        except urllib.error.URLError as e:
            return False, f"Google Webhook Connection Failed: {str(e.reason)}", {"reason": str(e.reason)}
        except Exception as e:
            return False, f"Webhook Request Failed: {str(e)}", {}

    def _append_google_api(self, config, values_list):
        """Direct Google Sheets REST API v4 using Service Account credentials."""
        sa_json_str = (config.get("service_account_json") or "").strip()
        spreadsheet_id = (config.get("spreadsheet_id") or "").strip()
        sheet_name = (config.get("sheet_name") or "Deal Logs").strip()

        if not sa_json_str or not spreadsheet_id:
            return False, "Service Account JSON or Spreadsheet ID is missing.", {}

        try:
            sa_data = json.loads(sa_json_str)
        except Exception as e:
            return False, f"Invalid Service Account JSON format: {str(e)}", {}

        # 1. Obtain OAuth 2.0 Access Token via JWT
        access_token, token_err = self._get_google_access_token(sa_data)
        if not access_token:
            return False, f"Failed to obtain Google access token: {token_err}", {}

        # 2. Append values to Sheet
        encoded_range = urllib.parse.quote(f"{sheet_name}!A:K")
        url = f"https://sheets.googleapis.com/v4/spreadsheets/{spreadsheet_id}/values/{encoded_range}:append?valueInputOption=USER_ENTERED"

        body = json.dumps({"values": [values_list]}).encode("utf-8")
        req = urllib.request.Request(
            url,
            data=body,
            headers={
                "Authorization": f"Bearer {access_token}",
                "Content-Type": "application/json",
            },
            method="POST",
        )

        try:
            with urllib.request.urlopen(req, timeout=12) as resp:
                resp_text = resp.read().decode("utf-8", errors="replace")
                return True, "Row appended to Google Sheet via API v4", json.loads(resp_text)
        except urllib.error.HTTPError as e:
            err_body = e.read().decode("utf-8", errors="replace")
            return False, f"Google API HTTP {e.code}: {err_body}", {"code": e.code, "body": err_body}
        except Exception as e:
            return False, f"Google API Error: {str(e)}", {}

    def _get_google_access_token(self, sa_data):
        """Generate JWT and exchange for Google OAuth 2.0 Access Token."""
        client_email = sa_data.get("client_email")
        private_key_pem = sa_data.get("private_key")
        token_uri = sa_data.get("token_uri", "https://oauth2.googleapis.com/token")

        if not client_email or not private_key_pem:
            return None, "client_email or private_key missing in Service Account credentials."

        try:
            # We attempt using cryptography for standard RSA SHA-256 signing
            from cryptography.hazmat.primitives import hashes, serialization
            from cryptography.hazmat.primitives.asymmetric import padding

            now = int(time.time())
            header = {"alg": "RS256", "typ": "JWT"}
            claim_set = {
                "iss": client_email,
                "scope": "https://www.googleapis.com/auth/spreadsheets",
                "aud": token_uri,
                "exp": now + 3600,
                "iat": now,
            }

            def b64_url(data_bytes):
                return base64.urlsafe_b64encode(data_bytes).decode("utf-8").rstrip("=")

            header_b64 = b64_url(json.dumps(header).encode("utf-8"))
            claims_b64 = b64_url(json.dumps(claim_set).encode("utf-8"))
            signing_input = f"{header_b64}.{claims_b64}".encode("ascii")

            private_key = serialization.load_pem_private_key(
                private_key_pem.encode("utf-8"),
                password=None,
            )
            signature = private_key.sign(
                signing_input,
                padding.PKCS1v15(),
                hashes.SHA256(),
            )
            jwt_token = f"{header_b64}.{claims_b64}.{b64_url(signature)}"

            # Exchange JWT for Bearer Access Token
            req_data = urllib.parse.urlencode({
                "grant_type": "urn:ietf:params:oauth:grant-type:jwt-bearer",
                "assertion": jwt_token,
            }).encode("utf-8")

            req = urllib.request.Request(
                token_uri,
                data=req_data,
                headers={"Content-Type": "application/x-www-form-urlencoded"},
                method="POST",
            )
            with urllib.request.urlopen(req, timeout=10) as resp:
                resp_json = json.loads(resp.read().decode("utf-8"))
                return resp_json.get("access_token"), None
        except Exception as e:
            return None, f"JWT signing or exchange failed: {str(e)}"

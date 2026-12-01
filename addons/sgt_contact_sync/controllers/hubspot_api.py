# -*- coding: utf-8 -*-
import json
import logging
import os
import odoo
from odoo import http
from odoo.http import Response, request

_logger = logging.getLogger(__name__)

CORS_HEADERS = {
    "Access-Control-Allow-Origin": "*",
    "Access-Control-Allow-Methods": "POST, OPTIONS",
    "Access-Control-Allow-Headers": "Content-Type, X-API-Key, Authorization",
}


def _json_response(data, status=200):
    headers = dict(CORS_HEADERS)
    headers["Content-Type"] = "application/json; charset=utf-8"
    return Response(
        json.dumps(data, ensure_ascii=False),
        status=status,
        headers=headers,
    )


class HubSpotContactApiController(http.Controller):

    @http.route(
        "/api/hubspot/sync_contacts",
        type="http",
        auth="public",
        methods=["POST", "OPTIONS"],
        csrf=False,
        cors="*",
    )
    def sync_hubspot_contacts(self, **kwargs):
        # 1. Handle CORS Preflight
        if request.httprequest.method == "OPTIONS":
            return Response("", status=204, headers=CORS_HEADERS)

        # 2. Elevate to Superuser
        request.update_env(user=odoo.SUPERUSER_ID)

        # 3. Authentication Enforcement
        auth_header = (
            request.httprequest.headers.get("X-API-Key")
            or request.httprequest.headers.get("Authorization")
            or request.httprequest.args.get("api_key")
            or ""
        ).strip()

        if auth_header.startswith("Bearer "):
            token = auth_header[7:].strip()
        else:
            token = auth_header

        expected_key = (
            os.environ.get("SGT_API_KEY")
            or request.env["ir.config_parameter"].sudo().get_param("sgt_social_deal.api_key")
            or request.env["ir.config_parameter"].sudo().get_param("sgt_attachment_api.api_key")
            or "sgt_secret_api_key_2026"
        ).strip()

        if not token or token != expected_key:
            return _json_response(
                {
                    "success": False,
                    "code": "UNAUTHORIZED",
                    "message": "Invalid or missing API Key in X-API-Key or Authorization header.",
                },
                status=401,
            )

        # 4. Parse JSON Payload
        body = request.httprequest.get_data(as_text=True)
        payload = {}
        if body and body.strip():
            try:
                payload = json.loads(body)
            except Exception as e:
                return _json_response(
                    {
                        "success": False,
                        "code": "INVALID_JSON",
                        "message": f"Malformed JSON request body: {e}",
                    },
                    status=400,
                )

        force_full = bool(payload.get("force_full", False))
        token_override = payload.get("access_token")
        mock_contacts = payload.get("mock_contacts")

        # 5. Call HubSpot Sync Service
        try:
            stats = request.env["sgt.hubspot.sync.service"].sync_contacts(
                force_full=force_full,
                token_override=token_override,
                mock_contacts=mock_contacts,
            )
            return _json_response(stats, status=200 if stats.get("success") else 400)
        except Exception as e:
            _logger.error("[HubSpot API] Execution failure: %s", e, exc_info=True)
            return _json_response(
                {
                    "success": False,
                    "code": "INTERNAL_ERROR",
                    "message": f"Internal server error: {e}",
                },
                status=500,
            )

import json
import logging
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


class SocialDealController(http.Controller):

    @http.route(
        "/social_deal/create",
        type="http",
        auth="public",
        methods=["POST", "OPTIONS"],
        csrf=False,
        cors="*",
    )
    def create_social_deal(self, **kwargs):
        # Handle CORS preflight OPTIONS request
        if request.httprequest.method == "OPTIONS":
            return Response("", status=204, headers=CORS_HEADERS)

        # Elevate to Superuser environment for REST API operations
        import odoo
        request.update_env(user=odoo.SUPERUSER_ID)

        # 1. API Key Authentication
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

        # Read configured API Key
        expected_key = (
            request.env["ir.config_parameter"]
            .sudo()
            .get_param("sgt_social_deal.api_key", "sgt_secret_api_key_2026")
            .strip()
        )

        if expected_key and token != expected_key:
            _logger.warning("Social Deal API: Unauthorized attempt with token '%s'", token)
            return _json_response(
                {
                    "status": "error",
                    "code": "UNAUTHORIZED",
                    "message": "Invalid or missing API Key in X-API-Key or Authorization header.",
                },
                status=401,
            )

        # 2. Parse JSON Payload
        try:
            raw_body = request.httprequest.get_data().decode("utf-8")
            data = json.loads(raw_body) if raw_body else {}
        except Exception as e:
            return _json_response(
                {
                    "status": "error",
                    "code": "INVALID_JSON",
                    "message": f"Malformed JSON request body: {str(e)}",
                },
                status=400,
            )

        # 3. Extract and Validate Fields
        platform = (data.get("x_social_platform") or data.get("platform") or "facebook").strip().lower()
        if platform not in ("facebook", "tiktok", "other"):
            platform = "other"

        profile_name = str(data.get("x_social_profile_name") or data.get("profile_name") or "").strip()
        profile_url = str(data.get("x_social_profile_url") or data.get("profile_url") or "").strip()
        post_url = str(data.get("x_social_post_url") or data.get("post_url") or "").strip()
        page_url = str(data.get("x_social_page_url") or data.get("page_url") or "").strip()
        post_text = str(data.get("x_social_post_text") or data.get("post_text") or "").strip()

        phone = str(data.get("phone") or "").strip()
        email = str(data.get("email") or "").strip()
        notes = str(data.get("notes") or data.get("description") or "").strip()
        event = str(data.get("event") or "").strip()
        location = str(data.get("event_location") or "").strip()

        try:
            expected_revenue = float(data.get("expected_revenue") or data.get("amount") or 0.0)
        except (ValueError, TypeError):
            expected_revenue = 0.0

        # Determine Deal Name
        deal_name = str(data.get("name") or data.get("deal_name") or "").strip()
        if not deal_name:
            if profile_name:
                deal_name = f"{platform.capitalize()} Deal - {profile_name}"
            else:
                deal_name = f"{platform.capitalize()} Deal"

        # 4. Resolve or Auto-create Partner (res.partner)
        partner = False
        partner_model = request.env["res.partner"].sudo()

        if phone:
            partner = partner_model.search([("phone", "=", phone)], limit=1)
            if not partner and "mobile" in partner_model._fields:
                partner = partner_model.search([("mobile", "=", phone)], limit=1)
        if not partner and email:
            partner = partner_model.search([("email", "=", email)], limit=1)
        if not partner and profile_name:
            partner = partner_model.search([("name", "=", profile_name)], limit=1)

        if not partner and (profile_name or phone or email):
            partner_name = profile_name or deal_name
            p_vals = {"name": partner_name}
            if phone:
                p_vals["phone"] = phone
            if email:
                p_vals["email"] = email
            try:
                partner = partner_model.create(p_vals)
                _logger.info("Social Deal API: Auto-created partner ID %s (%s)", partner.id, partner_name)
            except Exception as pe:
                _logger.warning("Social Deal API: Could not auto-create partner: %s", pe)

        # 5. Create CRM Deal (crm.lead)
        lead_model = request.env["crm.lead"].sudo()
        lead_vals = {
            "name": deal_name,
            "type": "opportunity",
            "partner_id": partner.id if partner else False,
            "phone": phone or False,
            "email_from": email or False,
            "expected_revenue": expected_revenue,
            "description": notes or False,
            "x_social_platform": platform,
            "x_social_profile_name": profile_name or False,
            "x_social_profile_url": profile_url or False,
            "x_social_post_url": post_url or False,
            "x_social_page_url": page_url or False,
            "x_social_post_text": post_text or False,
        }

        # Event fields compatibility
        if event:
            if "sgt_event" in lead_model._fields:
                lead_vals["sgt_event"] = event
            if "x_event" in lead_model._fields:
                lead_vals["x_event"] = event
        if location:
            if "sgt_event_location" in lead_model._fields:
                lead_vals["sgt_event_location"] = location
            if "x_event_location" in lead_model._fields:
                lead_vals["x_event_location"] = location

        try:
            lead = lead_model.create(lead_vals)
            _logger.info("Social Deal API: Created CRM Deal ID %s (%s)", lead.id, lead.name)
        except Exception as err:
            _logger.error("Social Deal API: Failed to create lead: %s", err)
            return _json_response(
                {
                    "status": "error",
                    "code": "CREATE_FAILED",
                    "message": f"Failed to create CRM Deal: {str(err)}",
                },
                status=500,
            )

        return _json_response(
            {
                "status": "success",
                "lead_id": lead.id,
                "deal_name": lead.name,
                "x_deal_id": lead.x_deal_id or f"NL{lead.id}",
                "partner_id": lead.partner_id.id if lead.partner_id else None,
                "partner_name": lead.partner_id.name if lead.partner_id else None,
                "social_platform": lead.x_social_platform,
                "remote_deal_id": getattr(lead, "remote_deal_id", None) or None,
                "deal_sync_state": getattr(lead, "deal_sync_state", None) or None,
                "message": "Social CRM Deal created successfully",
            },
            status=201,
        )

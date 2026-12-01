import base64
import datetime
import io
import json
import logging
import os
import re

from PIL import Image

import odoo
from odoo import http
from odoo.http import Response, request
from odoo.osv import expression

_logger = logging.getLogger(__name__)

CORS_HEADERS = {
    "Access-Control-Allow-Origin": "*",
    "Access-Control-Allow-Methods": "POST, OPTIONS",
    "Access-Control-Allow-Headers": "Content-Type, X-API-Key, Authorization",
}

MAX_FILE_SIZE_BYTES = 15 * 1024 * 1024  # 15 MB
SUPPORTED_IMAGE_FORMATS = {
    "JPEG": "image/jpeg",
    "JPG": "image/jpeg",
    "PNG": "image/png",
    "WEBP": "image/webp",
    "GIF": "image/gif",
    "BMP": "image/bmp",
}


def _json_response(data, status=200):
    headers = dict(CORS_HEADERS)
    headers["Content-Type"] = "application/json; charset=utf-8"
    return Response(
        json.dumps(data, ensure_ascii=False),
        status=status,
        headers=headers,
    )


def _sanitize_filename(name):
    # Remove directory separators and unsafe chars
    clean = os.path.basename(name or "screenshot")
    clean = re.sub(r"[^\w\.-]", "_", clean).strip("_")
    return clean or "screenshot"


class AttachmentApiController(http.Controller):

    @http.route(
        ["/api/crm/deal/attachment", "/deal/attachment/upload"],
        type="http",
        auth="public",
        methods=["POST", "OPTIONS"],
        csrf=False,
        cors="*",
    )
    def upload_deal_attachment(self, **kwargs):
        # 1. Handle CORS preflight OPTIONS request
        if request.httprequest.method == "OPTIONS":
            return Response("", status=204, headers=CORS_HEADERS)

        # Elevate to Superuser environment
        request.update_env(user=odoo.SUPERUSER_ID)

        # 2. Authentication Enforcement (API Key)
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

        # Retrieve configured API key
        expected_key = (
            request.env["ir.config_parameter"]
            .sudo()
            .get_param("sgt_attachment_api.api_key")
            or request.env["ir.config_parameter"]
            .sudo()
            .get_param("sgt_social_deal.api_key", "sgt_secret_api_key_2026")
        ).strip()

        if expected_key and token != expected_key:
            _logger.warning("Attachment API: Unauthorized attempt with token '%s'", token)
            return _json_response(
                {
                    "status": "error",
                    "code": "UNAUTHORIZED",
                    "message": "Invalid or missing API Key in X-API-Key or Authorization header.",
                },
                status=401,
            )

        # 3. Parse JSON Body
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

        # 4. Validate Deal existence (lead_id)
        lead_ref = data.get("lead_id") or data.get("deal_id")
        if not lead_ref:
            return _json_response(
                {
                    "status": "error",
                    "code": "MISSING_LEAD_ID",
                    "message": "Field 'lead_id' is required.",
                },
                status=400,
            )

        lead = False
        lead_model = request.env["crm.lead"].sudo()
        try:
            numeric_id = int(lead_ref)
            lead = lead_model.browse(numeric_id).exists()
        except (ValueError, TypeError):
            pass

        if not lead:
            # Try searching by x_deal_id (e.g. NL46)
            lead = lead_model.search([("x_deal_id", "=", str(lead_ref).strip())], limit=1)

        if not lead:
            return _json_response(
                {
                    "status": "error",
                    "code": "DEAL_NOT_FOUND",
                    "message": f"CRM Deal with ID/x_deal_id '{lead_ref}' not found.",
                },
                status=404,
            )

        # 5. Validate Base64 Payload
        raw_b64 = (
            data.get("image_base64")
            or data.get("image")
            or data.get("file_base64")
            or ""
        ).strip()

        if not raw_b64:
            return _json_response(
                {
                    "status": "error",
                    "code": "MISSING_IMAGE_DATA",
                    "message": "Field 'image_base64' is required.",
                },
                status=400,
            )

        # Handle Data URL scheme (data:image/png;base64,...)
        if "," in raw_b64:
            raw_b64 = raw_b64.split(",", 1)[1].strip()

        try:
            image_bytes = base64.b64decode(raw_b64, validate=True)
        except Exception as e:
            return _json_response(
                {
                    "status": "error",
                    "code": "INVALID_BASE64",
                    "message": f"Failed to decode base64 image data: {str(e)}",
                },
                status=400,
            )

        # 6. Validate File Size
        original_size = len(image_bytes)
        if original_size == 0:
            return _json_response(
                {
                    "status": "error",
                    "code": "EMPTY_FILE",
                    "message": "Decoded image data is empty (0 bytes).",
                },
                status=400,
            )

        if original_size > MAX_FILE_SIZE_BYTES:
            return _json_response(
                {
                    "status": "error",
                    "code": "FILE_TOO_LARGE",
                    "message": f"Image size ({original_size} bytes) exceeds maximum limit of 15MB.",
                },
                status=413,
            )

        # 7. Validate Real Image Integrity & MIME Type using PIL
        try:
            img = Image.open(io.BytesIO(image_bytes))
            img_format = (img.format or "").upper()
            if img_format not in SUPPORTED_IMAGE_FORMATS:
                return _json_response(
                    {
                        "status": "error",
                        "code": "UNSUPPORTED_IMAGE_TYPE",
                        "message": f"Format '{img_format}' is not supported. Supported: JPEG, PNG, WEBP, GIF, BMP.",
                    },
                    status=400,
                )
            orig_width, orig_height = img.size
        except Exception as e:
            return _json_response(
                {
                    "status": "error",
                    "code": "INVALID_IMAGE",
                    "message": f"File content is not a valid image: {str(e)}",
                },
                status=400,
            )

        detected_mimetype = SUPPORTED_IMAGE_FORMATS[img_format]
        mimetype = str(data.get("mimetype") or detected_mimetype).strip().lower()
        if not mimetype.startswith("image/"):
            mimetype = detected_mimetype

        # 8. Optional: Resize & Compress Image before saving
        auto_compress = bool(data.get("auto_compress", True))
        try:
            max_dim = int(data.get("max_dimension", 1920))
        except (ValueError, TypeError):
            max_dim = 1920
        try:
            quality = int(data.get("quality", 85))
        except (ValueError, TypeError):
            quality = 85

        is_compressed = False
        final_bytes = image_bytes
        final_width, final_height = orig_width, orig_height

        if auto_compress and (orig_width > max_dim or orig_height > max_dim or original_size > 1024 * 1024):
            try:
                # Reopen image for processing
                img_proc = Image.open(io.BytesIO(image_bytes))
                if orig_width > max_dim or orig_height > max_dim:
                    img_proc.thumbnail((max_dim, max_dim), Image.Resampling.LANCZOS)
                    final_width, final_height = img_proc.size

                buf = io.BytesIO()
                if img_format in ("JPEG", "JPG"):
                    if img_proc.mode in ("RGBA", "P"):
                        img_proc = img_proc.convert("RGB")
                    img_proc.save(buf, format="JPEG", quality=quality, optimize=True)
                elif img_format == "PNG":
                    img_proc.save(buf, format="PNG", optimize=True)
                elif img_format == "WEBP":
                    img_proc.save(buf, format="WEBP", quality=quality)
                else:
                    img_proc.save(buf, format=img_format)

                compressed_result = buf.getvalue()
                if len(compressed_result) < original_size:
                    final_bytes = compressed_result
                    is_compressed = True
            except Exception as ce:
                _logger.warning("Attachment API: Compression skipped due to error: %s", ce)

        # Encode final bytes to base64 for ir.attachment datas
        final_b64 = base64.b64encode(final_bytes).decode("ascii")

        # 9. Standardize Filename (Format: deal_{lead_id}_{timestamp}_{clean_name})
        provided_name = str(data.get("filename") or "screenshot").strip()
        clean_basename = _sanitize_filename(provided_name)
        timestamp_str = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
        
        # Ensure proper file extension
        ext = os.path.splitext(clean_basename)[1].lower()
        if not ext:
            ext_map = {"image/jpeg": ".jpg", "image/png": ".png", "image/webp": ".webp", "image/gif": ".gif"}
            ext = ext_map.get(mimetype, ".png")
            clean_basename = f"{clean_basename}{ext}"

        standardized_name = f"deal_{lead.id}_{timestamp_str}_{clean_basename}"

        # 10. Create ir.attachment linked to Deal
        description = str(data.get("description") or data.get("notes") or f"Screenshot for Deal {lead.name}").strip()
        try:
            attachment = request.env["ir.attachment"].sudo().create({
                "name": standardized_name,
                "datas": final_b64,
                "res_model": "crm.lead",
                "res_id": lead.id,
                "mimetype": mimetype,
                "type": "binary",
                "description": description,
            })
            _logger.info("Attachment API: Created ir.attachment ID %s (%s) for Deal ID %s", attachment.id, standardized_name, lead.id)
        except Exception as err:
            _logger.error("Attachment API: Failed to create ir.attachment: %s", err)
            return _json_response(
                {
                    "status": "error",
                    "code": "ATTACHMENT_CREATE_FAILED",
                    "message": f"Could not create attachment: {str(err)}",
                },
                status=500,
            )

        # 11. Post message to Deal Chatter with attachment
        try:
            lead.message_post(
                body=f"<p><b>Screenshot uploaded from external app:</b> {standardized_name}</p><p>{description}</p>",
                attachment_ids=[attachment.id],
            )
        except Exception as me:
            _logger.warning("Attachment API: Could not post chatter message: %s", me)

        # 12. Return 201 Created Response
        return _json_response(
            {
                "status": "success",
                "attachment_id": attachment.id,
                "lead_id": lead.id,
                "deal_name": lead.name,
                "x_deal_id": getattr(lead, "x_deal_id", None) or f"NL{lead.id}",
                "filename": attachment.name,
                "mimetype": attachment.mimetype,
                "file_size": len(final_bytes),
                "original_size": original_size,
                "compressed": is_compressed,
                "dimensions": {
                    "width": final_width,
                    "height": final_height,
                },
                "download_url": f"/web/content/{attachment.id}?download=true",
                "message": "Screenshot uploaded and attached to Deal successfully",
            },
            status=201,
        )

    @http.route(
        ["/api/crm/deals", "/deal/list"],
        type="http",
        auth="public",
        methods=["GET", "OPTIONS"],
        csrf=False,
        cors="*",
    )
    def list_deals(self, **kwargs):
        if request.httprequest.method == "OPTIONS":
            return Response("", status=204, headers=CORS_HEADERS)

        request.update_env(user=odoo.SUPERUSER_ID)
        limit = min(int(request.httprequest.args.get("limit", 30)), 100)
        query = str(request.httprequest.args.get("q", "")).strip()

        domain = [("type", "=", "opportunity")]
        if query:
            domain = expression.AND([domain, [
                "|", ("name", "ilike", query), ("x_deal_id", "ilike", query)
            ]])

        leads = request.env["crm.lead"].sudo().search_read(
            domain,
            fields=["id", "name", "x_deal_id", "partner_id", "expected_revenue", "stage_id"],
            order="id desc",
            limit=limit,
        )

        formatted = []
        for lead in leads:
            partner_name = lead["partner_id"][1] if lead.get("partner_id") else ""
            stage_name = lead["stage_id"][1] if lead.get("stage_id") else ""
            formatted.append({
                "id": lead["id"],
                "name": lead["name"],
                "x_deal_id": lead.get("x_deal_id") or f"NL{lead['id']}",
                "partner_name": partner_name,
                "stage_name": stage_name,
                "expected_revenue": float(lead.get("expected_revenue") or 0.0),
            })

        return _json_response({"status": "success", "deals": formatted})


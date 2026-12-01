import base64
import io
import json
import sys
import urllib.error
import urllib.request
import xmlrpc.client

from PIL import Image

sys.stdout.reconfigure(encoding="utf-8")

ODOO1_URL = "http://127.0.0.1:8070"
ODOO1_DB = "odoo_01"
ODOO1_USER = "tranthien442005@gmail.com"
ODOO1_PASS = "123456"

API_ENDPOINT = f"{ODOO1_URL}/api/crm/deal/attachment"
API_KEY = "sgt_secret_api_key_2026"


def send_http_request(url, method="GET", headers=None, data=None):
    if headers is None:
        headers = {}
    body = None
    if data is not None:
        if isinstance(data, (dict, list)):
            body = json.dumps(data).encode("utf-8")
            headers["Content-Type"] = "application/json"
        elif isinstance(data, str):
            body = data.encode("utf-8")
        elif isinstance(data, bytes):
            body = data

    req = urllib.request.Request(url, data=body, headers=headers, method=method)
    try:
        with urllib.request.urlopen(req) as resp:
            resp_data = resp.read().decode("utf-8")
            status = resp.status
            resp_headers = dict(resp.headers)
            try:
                parsed_json = json.loads(resp_data)
            except Exception:
                parsed_json = resp_data
            return status, resp_headers, parsed_json
    except urllib.error.HTTPError as e:
        err_data = e.read().decode("utf-8")
        try:
            parsed_err = json.loads(err_data)
        except Exception:
            parsed_err = err_data
        return e.code, dict(e.headers), parsed_err


def create_sample_image(format="PNG", size=(200, 200), color="red"):
    img = Image.new("RGB", size, color=color)
    buf = io.BytesIO()
    img.save(buf, format=format)
    return buf.getvalue()


def main():
    print("=" * 60)
    print("STARTING TEST SUITE: TASK 12 - ATTACHMENT API (SCREENSHOT UPLOAD)")
    print("=" * 60)

    # 1. Connect to Odoo 1 via XML-RPC
    common1 = xmlrpc.client.ServerProxy(f"{ODOO1_URL}/xmlrpc/2/common")
    uid1 = common1.authenticate(ODOO1_DB, ODOO1_USER, ODOO1_PASS, {})
    models1 = xmlrpc.client.ServerProxy(f"{ODOO1_URL}/xmlrpc/2/object")
    assert uid1, "Odoo 1 XML-RPC connection failed"
    print(f"[*] Connected to Odoo 1 (UID: {uid1})")

    # Create a fresh CRM Deal for testing
    test_lead_id = models1.execute_kw(
        ODOO1_DB,
        uid1,
        ODOO1_PASS,
        "crm.lead",
        "create",
        [
            {
                "name": "Deal for Attachment Testing Task 12",
                "type": "opportunity",
                "expected_revenue": 50000000.0,
            }
        ],
    )
    test_lead_data = models1.execute_kw(
        ODOO1_DB,
        uid1,
        ODOO1_PASS,
        "crm.lead",
        "read",
        [[test_lead_id]],
        {"fields": ["name", "x_deal_id"]},
    )[0]
    test_x_deal_id = test_lead_data.get("x_deal_id") or f"NL{test_lead_id}"
    print(f"[*] Prepared Test Deal: ID={test_lead_id}, x_deal_id={test_x_deal_id}")

    # -------------------------------------------------------------
    # TEST 1: CORS Preflight (OPTIONS request)
    # -------------------------------------------------------------
    print("\n--- TEST 1: CORS Preflight (OPTIONS request) ---")
    status, headers, body = send_http_request(API_ENDPOINT, method="OPTIONS")
    print(f"OPTIONS Status: {status}")
    assert status in (200, 204), f"Expected 204 or 200, got {status}"
    allow_origin = headers.get("Access-Control-Allow-Origin") or headers.get("access-control-allow-origin")
    assert allow_origin == "*", f"Expected Access-Control-Allow-Origin: *, got {allow_origin}"
    print("[PASS] CORS preflight OPTIONS request verified!")

    # -------------------------------------------------------------
    # TEST 2: Authentication Enforcement (401 Unauthorized)
    # -------------------------------------------------------------
    print("\n--- TEST 2: Authentication Enforcement (401 Unauthorized) ---")
    # Subtest 2.1: Missing API Key
    status, headers, body = send_http_request(
        API_ENDPOINT,
        method="POST",
        data={"lead_id": test_lead_id, "image_base64": "dummy"},
    )
    assert status == 401, f"Expected 401, got {status}"
    assert body.get("code") == "UNAUTHORIZED"

    # Subtest 2.2: Invalid API Key
    status, headers, body = send_http_request(
        API_ENDPOINT,
        method="POST",
        headers={"X-API-Key": "INVALID_KEY_123"},
        data={"lead_id": test_lead_id, "image_base64": "dummy"},
    )
    assert status == 401, f"Expected 401, got {status}"
    assert body.get("code") == "UNAUTHORIZED"
    print("[PASS] 401 Unauthorized properly enforced for missing and invalid API keys!")

    # -------------------------------------------------------------
    # TEST 3: Validate Deal ID & 404 Deal Not Found
    # -------------------------------------------------------------
    print("\n--- TEST 3: Validate Deal Existence (400 & 404) ---")
    # Subtest 3.1: Missing lead_id
    status, headers, body = send_http_request(
        API_ENDPOINT,
        method="POST",
        headers={"X-API-Key": API_KEY},
        data={"image_base64": "dummy"},
    )
    assert status == 400, f"Expected 400, got {status}"
    assert body.get("code") == "MISSING_LEAD_ID"

    # Subtest 3.2: Non-existent lead_id
    status, headers, body = send_http_request(
        API_ENDPOINT,
        method="POST",
        headers={"X-API-Key": API_KEY},
        data={"lead_id": 9999999, "image_base64": "dummy"},
    )
    assert status == 404, f"Expected 404, got {status}"
    assert body.get("code") == "DEAL_NOT_FOUND"
    print("[PASS] Deal validation verified: 400 for missing lead_id, 404 for non-existent Deal!")

    # -------------------------------------------------------------
    # TEST 4: Validate Base64 & Empty File (400 Bad Request)
    # -------------------------------------------------------------
    print("\n--- TEST 4: Validate Base64 & Empty File (400 Bad Request) ---")
    # Subtest 4.1: Missing image_base64
    status, headers, body = send_http_request(
        API_ENDPOINT,
        method="POST",
        headers={"X-API-Key": API_KEY},
        data={"lead_id": test_lead_id},
    )
    assert status == 400, f"Expected 400, got {status}"
    assert body.get("code") == "MISSING_IMAGE_DATA"

    # Subtest 4.2: Invalid Base64 syntax
    status, headers, body = send_http_request(
        API_ENDPOINT,
        method="POST",
        headers={"X-API-Key": API_KEY},
        data={"lead_id": test_lead_id, "image_base64": "%%%NOT_VALID_BASE64%%%"},
    )
    assert status == 400, f"Expected 400, got {status}"
    assert body.get("code") == "INVALID_BASE64"
    print("[PASS] Base64 syntax validation verified!")

    # -------------------------------------------------------------
    # TEST 5: Validate Image Content & MIME Type (400 Bad Request)
    # -------------------------------------------------------------
    print("\n--- TEST 5: Reject Non-Image / Corrupted Files ---")
    # Base64 of a plain text file (not a valid image)
    fake_img_b64 = base64.b64encode(b"This is a text file pretending to be an image").decode("ascii")
    status, headers, body = send_http_request(
        API_ENDPOINT,
        method="POST",
        headers={"X-API-Key": API_KEY},
        data={"lead_id": test_lead_id, "image_base64": fake_img_b64, "filename": "fake.png"},
    )
    assert status == 400, f"Expected 400, got {status}"
    assert body.get("code") == "INVALID_IMAGE"
    print("[PASS] Non-image files successfully rejected with 400 INVALID_IMAGE!")

    # -------------------------------------------------------------
    # TEST 6: Successful Screenshot Upload (PNG Image)
    # -------------------------------------------------------------
    print("\n--- TEST 6: Successful Screenshot Upload (PNG Image) ---")
    png_bytes = create_sample_image("PNG", size=(300, 300), color="green")
    png_b64 = base64.b64encode(png_bytes).decode("ascii")

    upload_payload = {
        "lead_id": test_lead_id,
        "image_base64": png_b64,
        "filename": "screenshot_payment_proof.png",
        "description": "Ảnh chụp màn hình biên lai thanh toán",
    }
    status, headers, body = send_http_request(
        API_ENDPOINT,
        method="POST",
        headers={"X-API-Key": API_KEY},
        data=upload_payload,
    )
    print(f"Upload Response: Status {status}, Body: {body}")
    assert status == 201, f"Expected 201 Created, got {status}"
    assert body.get("status") == "success"
    attachment_id = body.get("attachment_id")
    assert attachment_id, "Response must include attachment_id"
    standardized_filename = body.get("filename")
    assert standardized_filename.startswith(f"deal_{test_lead_id}_"), f"Filename '{standardized_filename}' must follow deal_{test_lead_id}_ standard"
    assert standardized_filename.endswith("screenshot_payment_proof.png")
    assert body.get("mimetype") == "image/png"
    print(f"[PASS] Screenshot uploaded successfully: Attachment ID={attachment_id}, Filename={standardized_filename}")

    # Verify in Odoo 1 Database (ir.attachment)
    att_db = models1.execute_kw(
        ODOO1_DB,
        uid1,
        ODOO1_PASS,
        "ir.attachment",
        "read",
        [[attachment_id]],
        {"fields": ["name", "res_model", "res_id", "mimetype", "file_size"]},
    )[0]
    print(f"Odoo 1 DB Attachment: {att_db}")
    assert att_db["res_model"] == "crm.lead"
    assert att_db["res_id"] == test_lead_id
    assert att_db["mimetype"] == "image/png"
    assert att_db["file_size"] > 0
    print("[PASS] ir.attachment record in Odoo 1 DB properly linked to CRM Deal!")

    # Verify screenshot_count on CRM Deal
    lead_db = models1.execute_kw(
        ODOO1_DB,
        uid1,
        ODOO1_PASS,
        "crm.lead",
        "read",
        [[test_lead_id]],
        {"fields": ["screenshot_count"]},
    )[0]
    print(f"Lead screenshot_count: {lead_db['screenshot_count']}")
    assert lead_db["screenshot_count"] >= 1, "Deal screenshot_count should be at least 1"
    print("[PASS] Deal screenshot_count stat button verified!")

    # -------------------------------------------------------------
    # TEST 7: Auto-Resize & Compress Oversized Image (Bonus Feature)
    # -------------------------------------------------------------
    print("\n--- TEST 7: Auto-Resize & Compress Oversized Image ---")
    large_img_bytes = create_sample_image("JPEG", size=(2500, 2000), color="orange")
    large_b64 = base64.b64encode(large_img_bytes).decode("ascii")

    compress_payload = {
        "lead_id": test_lead_id,
        "image_base64": large_b64,
        "filename": "heavy_camera_screenshot.jpg",
        "auto_compress": True,
        "max_dimension": 1200,
        "quality": 75,
    }
    status, headers, body = send_http_request(
        API_ENDPOINT,
        method="POST",
        headers={"X-API-Key": API_KEY},
        data=compress_payload,
    )
    print(f"Compress Response: Status {status}, Body: {body}")
    assert status == 201, f"Expected 201 Created, got {status}"
    assert body.get("compressed") is True, "Image should be flagged as compressed"
    dims = body.get("dimensions", {})
    print(f"Original size: {body.get('original_size')}, Compressed size: {body.get('file_size')}, Dims: {dims}")
    assert dims.get("width") <= 1200 and dims.get("height") <= 1200, f"Dimensions {dims} should be resized within 1200px"
    print("[PASS] Auto-resize & compression verified (dimensions resized, file compressed)!")

    # -------------------------------------------------------------
    # TEST 8: Data URL Scheme Support
    # -------------------------------------------------------------
    print("\n--- TEST 8: Data URL Scheme Support ---")
    data_url = f"data:image/png;base64,{png_b64}"
    status, headers, body = send_http_request(
        API_ENDPOINT,
        method="POST",
        headers={"X-API-Key": API_KEY},
        data={"lead_id": test_lead_id, "image_base64": data_url, "filename": "data_url_shot.png"},
    )
    assert status == 201, f"Expected 201, got {status}"
    print("[PASS] Data URL (data:image/png;base64,...) successfully accepted and parsed!")

    # -------------------------------------------------------------
    # TEST 9: Lookup Deal by x_deal_id (e.g. NL...)
    # -------------------------------------------------------------
    print("\n--- TEST 9: Lookup Deal by x_deal_id ---")
    status, headers, body = send_http_request(
        API_ENDPOINT,
        method="POST",
        headers={"X-API-Key": API_KEY},
        data={"lead_id": test_x_deal_id, "image_base64": png_b64, "filename": "lookup_by_x_deal_id.png"},
    )
    assert status == 201, f"Expected 201, got {status}"
    assert body.get("lead_id") == test_lead_id
    assert body.get("x_deal_id") == test_x_deal_id
    print(f"[PASS] External ID lookup verified: uploaded to Deal via x_deal_id='{test_x_deal_id}'!")

    print("\n" + "=" * 60)
    print("ALL 9 TEST SCENARIOS FOR TASK 12 PASSED 100%!")
    print("TASK 12 ATTACHMENT API IMPLEMENTATION IS FULLY VERIFIED!")
    print("=" * 60)


if __name__ == "__main__":
    main()

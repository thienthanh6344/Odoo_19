import json
import sys
import urllib.error
import urllib.request
import xmlrpc.client

sys.stdout.reconfigure(encoding="utf-8")

ODOO1_URL = "http://127.0.0.1:8070"
ODOO1_DB = "odoo_01"
ODOO1_USER = "tranthien442005@gmail.com"
ODOO1_PASS = "123456"

ODOO2_URL = "http://127.0.0.1:8071"
ODOO2_DB = "odoo_02"
ODOO2_USER = "tranthien442005@gmail.com"
ODOO2_PASS = "123456"

API_ENDPOINT = f"{ODOO1_URL}/social_deal/create"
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


def main():
    print("=" * 60)
    print("STARTING TEST SUITE: TASK 11 - SOCIAL CRM DEAL REST API")
    print("=" * 60)

    # 1. Connect to Odoo 1 and Odoo 2 via XML-RPC for database verification
    common1 = xmlrpc.client.ServerProxy(f"{ODOO1_URL}/xmlrpc/2/common")
    uid1 = common1.authenticate(ODOO1_DB, ODOO1_USER, ODOO1_PASS, {})
    models1 = xmlrpc.client.ServerProxy(f"{ODOO1_URL}/xmlrpc/2/object")
    assert uid1, "Odoo 1 XML-RPC connection failed"
    print(f"[*] Connected to Odoo 1 (UID: {uid1})")

    common2 = xmlrpc.client.ServerProxy(f"{ODOO2_URL}/xmlrpc/2/common")
    uid2 = common2.authenticate(ODOO2_DB, ODOO2_USER, ODOO2_PASS, {})
    models2 = xmlrpc.client.ServerProxy(f"{ODOO2_URL}/xmlrpc/2/object")
    assert uid2, "Odoo 2 XML-RPC connection failed"
    print(f"[*] Connected to Odoo 2 (UID: {uid2})")

    # -------------------------------------------------------------
    # TEST 1: CORS Preflight (OPTIONS request)
    # -------------------------------------------------------------
    print("\n--- TEST 1: CORS Preflight (OPTIONS request) ---")
    status, headers, body = send_http_request(API_ENDPOINT, method="OPTIONS")
    print(f"OPTIONS Status: {status}")
    print(f"Response Headers: {headers}")
    assert status in (200, 204), f"Expected status 200 or 204, got {status}"
    allow_origin = headers.get("Access-Control-Allow-Origin") or headers.get("access-control-allow-origin")
    assert allow_origin == "*", f"Expected Access-Control-Allow-Origin: *, got {allow_origin}"
    print("[PASS] CORS Preflight OPTIONS returned 204/200 with Allow-Origin: *")

    # -------------------------------------------------------------
    # TEST 2: Authentication Enforcement (401 Unauthorized)
    # -------------------------------------------------------------
    print("\n--- TEST 2: Authentication Enforcement (401 Unauthorized) ---")
    # Subtest 2.1: Missing API Key
    status, headers, body = send_http_request(
        API_ENDPOINT,
        method="POST",
        data={"platform": "facebook", "profile_name": "No Auth User"},
    )
    print(f"Missing API Key Response: Status {status}, Body: {body}")
    assert status == 401, f"Expected 401 Unauthorized, got {status}"
    assert body.get("code") == "UNAUTHORIZED"

    # Subtest 2.2: Invalid API Key
    status, headers, body = send_http_request(
        API_ENDPOINT,
        method="POST",
        headers={"X-API-Key": "WRONG_SECRET_KEY_999"},
        data={"platform": "facebook", "profile_name": "Wrong Auth User"},
    )
    print(f"Invalid API Key Response: Status {status}, Body: {body}")
    assert status == 401, f"Expected 401 Unauthorized, got {status}"
    assert body.get("code") == "UNAUTHORIZED"
    print("[PASS] 401 Unauthorized properly enforced for missing and invalid API Keys!")

    # -------------------------------------------------------------
    # TEST 3: Malformed JSON Payload (400 Bad Request)
    # -------------------------------------------------------------
    print("\n--- TEST 3: Malformed JSON Payload (400 Bad Request) ---")
    status, headers, body = send_http_request(
        API_ENDPOINT,
        method="POST",
        headers={"X-API-Key": API_KEY, "Content-Type": "application/json"},
        data="{ this is not valid json",
    )
    print(f"Malformed JSON Response: Status {status}, Body: {body}")
    assert status == 400, f"Expected 400 Bad Request, got {status}"
    assert body.get("code") == "INVALID_JSON"
    print("[PASS] 400 Bad Request returned for malformed JSON!")

    # -------------------------------------------------------------
    # TEST 4: Facebook Deal Creation via X-API-Key Header
    # -------------------------------------------------------------
    print("\n--- TEST 4: Facebook Deal Creation via X-API-Key Header ---")
    fb_payload = {
        "platform": "facebook",
        "profile_name": "Trần Văn Bình",
        "profile_url": "https://facebook.com/binh.tran.fb",
        "post_url": "https://facebook.com/sgtedu/posts/1001",
        "page_url": "https://facebook.com/sgtedu",
        "post_text": "Em muốn tìm hiểu khóa đào tạo Odoo Developer tháng 10!",
        "name": "Facebook Lead - Khách hỏi Fanpage",
        "phone": "0988112233",
        "email": "binh.tran@example.com",
        "expected_revenue": 18000000.0,
        "notes": "Khách nhắn tin qua Fanpage SGT",
        "event": "Odoo Training 2026",
        "event_location": "TP. Hồ Chí Minh",
    }
    status, headers, body = send_http_request(
        API_ENDPOINT,
        method="POST",
        headers={"X-API-Key": API_KEY},
        data=fb_payload,
    )
    print(f"Facebook Deal Response: Status {status}, Body: {body}")
    assert status == 201, f"Expected 201 Created, got {status}"
    assert body.get("status") == "success"
    fb_lead_id = body.get("lead_id")
    fb_x_deal_id = body.get("x_deal_id")
    fb_partner_id = body.get("partner_id")
    assert fb_lead_id, "Response must include lead_id"
    assert fb_x_deal_id == f"NL{fb_lead_id}", f"Expected x_deal_id=NL{fb_lead_id}, got {fb_x_deal_id}"
    assert fb_partner_id, "Response must include partner_id"
    print(f"[PASS] Facebook Deal created via REST API: Lead ID={fb_lead_id}, x_deal_id={fb_x_deal_id}")

    # Verify Deal in Odoo 1 Database
    fb_lead_db = models1.execute_kw(
        ODOO1_DB,
        uid1,
        ODOO1_PASS,
        "crm.lead",
        "read",
        [[fb_lead_id]],
        {
            "fields": [
                "name",
                "x_deal_id",
                "x_social_platform",
                "x_social_profile_name",
                "x_social_profile_url",
                "x_social_post_url",
                "x_social_page_url",
                "x_social_post_text",
                "partner_id",
                "phone",
                "email_from",
                "expected_revenue",
                "deal_sync_state",
                "remote_deal_id",
            ]
        },
    )[0]
    print(f"Odoo 1 DB Record: {fb_lead_db}")
    assert fb_lead_db["x_social_platform"] == "facebook"
    assert fb_lead_db["x_social_profile_name"] == "Trần Văn Bình"
    assert fb_lead_db["x_social_profile_url"] == "https://facebook.com/binh.tran.fb"
    assert fb_lead_db["x_social_post_url"] == "https://facebook.com/sgtedu/posts/1001"
    assert fb_lead_db["x_social_page_url"] == "https://facebook.com/sgtedu"
    assert fb_lead_db["x_social_post_text"] == "Em muốn tìm hiểu khóa đào tạo Odoo Developer tháng 10!"
    assert fb_lead_db["partner_id"][0] == fb_partner_id
    assert fb_lead_db["expected_revenue"] == 18000000.0
    print("[PASS] All 6 Social CRM fields in Odoo 1 DB verified!")

    # Verify Deal auto-synced to Odoo 2 (Seamless integration with Task 10)
    assert fb_lead_db["deal_sync_state"] == "success"
    remote_deal_id = fb_lead_db["remote_deal_id"]
    assert remote_deal_id > 0
    odoo2_deal = models2.execute_kw(
        ODOO2_DB,
        uid2,
        ODOO2_PASS,
        "crm.lead",
        "read",
        [[remote_deal_id]],
        {"fields": ["name", "x_deal_id", "expected_revenue"]},
    )[0]
    print(f"Odoo 2 Synced Deal: {odoo2_deal}")
    assert odoo2_deal["x_deal_id"] == fb_x_deal_id
    print("[PASS] Task 10 & 11 integration verified: Social Deal automatically synced to Odoo 2!")

    # -------------------------------------------------------------
    # TEST 5: TikTok Deal Creation via Authorization: Bearer Header
    # -------------------------------------------------------------
    print("\n--- TEST 5: TikTok Deal Creation via Bearer Header ---")
    tiktok_payload = {
        "platform": "tiktok",
        "profile_name": "tiktok.nguyen.creator",
        "profile_url": "https://tiktok.com/@tiktok.nguyen.creator",
        "post_url": "https://tiktok.com/@sgtedu/video/7391827462",
        "page_url": "https://tiktok.com/@sgtedu",
        "post_text": "Khóa này học xong có cấp chứng chỉ Odoo không admin?",
        "phone": "0966554433",
        "email": "creator.tiktok@example.com",
        "expected_revenue": 12000000.0,
    }
    status, headers, body = send_http_request(
        API_ENDPOINT,
        method="POST",
        headers={"Authorization": f"Bearer {API_KEY}"},
        data=tiktok_payload,
    )
    print(f"TikTok Deal Response: Status {status}, Body: {body}")
    assert status == 201, f"Expected 201 Created, got {status}"
    assert body.get("social_platform") == "tiktok"
    tt_lead_id = body.get("lead_id")

    tt_lead_db = models1.execute_kw(
        ODOO1_DB,
        uid1,
        ODOO1_PASS,
        "crm.lead",
        "read",
        [[tt_lead_id]],
        {"fields": ["name", "x_social_platform", "x_social_profile_name", "x_social_post_text"]},
    )[0]
    print(f"TikTok DB Record: {tt_lead_db}")
    assert tt_lead_db["x_social_platform"] == "tiktok"
    assert tt_lead_db["x_social_profile_name"] == "tiktok.nguyen.creator"
    print("[PASS] TikTok Deal created and authenticated via Bearer token successfully!")

    # -------------------------------------------------------------
    # TEST 6: Partner Matching & Reuse (No Duplication)
    # -------------------------------------------------------------
    print("\n--- TEST 6: Partner Matching & Reuse (No Duplication) ---")
    # Send another deal from the SAME phone number as Test 4 ("0988112233")
    repeat_payload = {
        "platform": "facebook",
        "profile_name": "Trần Văn Bình",
        "phone": "0988112233",
        "post_text": "Em đăng ký thêm cho bạn em nữa nhé!",
    }
    status, headers, body = send_http_request(
        API_ENDPOINT,
        method="POST",
        headers={"X-API-Key": API_KEY},
        data=repeat_payload,
    )
    assert status == 201
    second_partner_id = body.get("partner_id")
    print(f"First Partner ID: {fb_partner_id}, Second Partner ID: {second_partner_id}")
    assert fb_partner_id == second_partner_id, f"Expected same partner {fb_partner_id}, got {second_partner_id}"
    print("[PASS] Partner matching verified: Reused existing partner without duplication!")

    print("\n" + "=" * 60)
    print("ALL 6 TEST SCENARIOS FOR TASK 11 PASSED 100%!")
    print("TASK 11 SOCIAL CRM DEAL IMPLEMENTATION IS FULLY VERIFIED!")
    print("=" * 60)


if __name__ == "__main__":
    main()

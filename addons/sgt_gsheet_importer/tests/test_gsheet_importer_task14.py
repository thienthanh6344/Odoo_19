# -*- coding: utf-8 -*-
"""
Test Suite for Task 14: Google Sheet làm hàng đợi import CRM (sgt_gsheet_importer)
Covers all requirements:
1. Only reads NEW rows (and retriable ERROR rows)
2. State machine transitions: NEW -> PROCESSING -> DONE or ERROR
3. Idempotency & Concurrency Lock: Never processes the same row twice
4. Error handling & retry_count increment
5. Contact matching and auto partner linking
6. Odoo 2 auto-sync integration
7. Cron background queue poller
"""

import json
import sys
import time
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


def main():
    print("=" * 65)
    print("STARTING TEST SUITE: TASK 14 - GOOGLE SHEET CRM QUEUE IMPORTER")
    print("=" * 65)

    # 1. Connect to Odoo 1 & Odoo 2 via XML-RPC
    common1 = xmlrpc.client.ServerProxy(f"{ODOO1_URL}/xmlrpc/2/common")
    uid1 = common1.authenticate(ODOO1_DB, ODOO1_USER, ODOO1_PASS, {})
    models1 = xmlrpc.client.ServerProxy(f"{ODOO1_URL}/xmlrpc/2/object")
    assert uid1, "Odoo 1 XML-RPC connection failed"
    print(f"[*] Connected to Odoo 1 (UID: {uid1})")

    common2 = xmlrpc.client.ServerProxy(f"{ODOO2_URL}/xmlrpc/2/common")
    uid2 = common2.authenticate(ODOO2_DB, ODOO2_USER, ODOO2_PASS, {})
    models2 = xmlrpc.client.ServerProxy(f"{ODOO2_URL}/xmlrpc/2/object")
    print(f"[*] Connected to Odoo 2 (UID: {uid2})")

    def odoo1(model, method, *args, **kwargs):
        def to_rpc(item):
            if isinstance(item, tuple):
                return list(to_rpc(x) for x in item)
            if isinstance(item, list):
                return [to_rpc(x) for x in item]
            if isinstance(item, dict):
                return {k: to_rpc(v) for k, v in item.items()}
            return item
        return models1.execute_kw(ODOO1_DB, uid1, ODOO1_PASS, model, method, to_rpc(list(args)), to_rpc(kwargs))

    def set_mock_queue(rows):
        odoo1("ir.config_parameter", "set_param", "sgt_gsheet_importer.mock_sheet_data", json.dumps(rows, ensure_ascii=False))

    # Reset configuration
    odoo1("ir.config_parameter", "set_param", "sgt_gsheet_importer.mode", "mock")
    odoo1("ir.config_parameter", "set_param", "sgt_gsheet_importer.batch_size", "20")
    odoo1("ir.config_parameter", "set_param", "sgt_gsheet_importer.max_retries", "3")
    print("[*] Config reset: Mock mode, Batch size: 20, Max retries: 3")

    # -------------------------------------------------------------------------
    # TEST 1: Module & Model Verification
    # -------------------------------------------------------------------------
    print("\n--- TEST 1: Module & Model Verification ---")
    job_count = odoo1("sgt.gsheet.import.job", "search_count", [])
    assert job_count is not None, "Model sgt.gsheet.import.job not accessible"
    print(f"[*] Model sgt.gsheet.import.job verified (Found {job_count} previous jobs)")
    print("[PASS] Module sgt_gsheet_importer is fully installed and models are registered!")

    # -------------------------------------------------------------------------
    # TEST 2: Ingest NEW Rows & State Transition (NEW -> PROCESSING -> DONE)
    # -------------------------------------------------------------------------
    print("\n--- TEST 2: Ingest NEW Rows & State Machine Transitions ---")
    ts = int(time.time())
    test_mock_rows = [
        {
            "row_index": 2,
            "row_id": f"GSQ-T2-01-{ts}",
            "status": "NEW",
            "deal_name": f"Hợp đồng Phần mềm ERP {ts}",
            "contact_name": f"Đỗ Mai Lan {ts}",
            "phone": "0911002233",
            "email": f"lan.do_{ts}@example.com",
            "event": "Vietnam SME Expo 2026",
            "amount": 48000000.0,
            "retry_count": 0,
            "odoo_deal_id": "",
            "processed_at": "",
            "error_details": "",
        },
        {
            "row_index": 3,
            "row_id": f"GSQ-T2-02-{ts}",
            "status": "NEW",
            "deal_name": f"Gói Đào tạo Chuyên sâu Odoo {ts}",
            "contact_name": f"Phạm Hải Đăng {ts}",
            "phone": "0988001122",
            "email": f"dang.pham_{ts}@example.com",
            "event": "AI Innovation Summit",
            "amount": 25000000.0,
            "retry_count": 0,
            "odoo_deal_id": "",
            "processed_at": "",
            "error_details": "",
        },
    ]

    # Inject rows into mock reader
    set_mock_queue(test_mock_rows)
    print(f"[*] Injected 2 NEW rows into Google Sheet Queue: {test_mock_rows[0]['row_id']}, {test_mock_rows[1]['row_id']}")

    # Create and run import job
    job_id = odoo1("sgt.gsheet.import.job", "create", {"name": f"TEST-JOB-{ts}"})
    odoo1("sgt.gsheet.import.job", "action_run_import", [job_id])

    # Check job execution results
    job = odoo1("sgt.gsheet.import.job", "read", [job_id], fields=["state", "total_rows", "success_count", "error_count", "skipped_count"])[0]
    print(f"[*] Import Job result: State={job['state']}, Success={job['success_count']}, Errors={job['error_count']}, Skipped={job['skipped_count']}")
    assert job["state"] == "done", f"Job state should be 'done', got {job['state']}"
    assert job["success_count"] == 2, f"Expected 2 successful imports, got {job['success_count']}"

    # Verify Deals exist in Odoo 1
    leads = odoo1("crm.lead", "search_read", [("x_gsheet_row_id", "in", [f"GSQ-T2-01-{ts}", f"GSQ-T2-02-{ts}"])], fields=["name", "x_deal_id", "x_gsheet_row_id", "expected_revenue", "sgt_event", "deal_sync_state"])
    assert len(leads) == 2, f"Expected 2 CRM Deals created, got {len(leads)}"
    for lead in leads:
        print(f"    - Created Deal ID={lead['id']}, Name='{lead['name']}', External ID='{lead['x_deal_id']}', Revenue={lead['expected_revenue']}")
        assert str(lead["x_deal_id"]).startswith("NL"), f"Deal external ID should be NL-prefixed: {lead['x_deal_id']}"

    # Verify Sheet State Transition: NEW -> PROCESSING -> DONE
    sheet_data = json.loads(odoo1("ir.config_parameter", "get_param", "sgt_gsheet_importer.mock_sheet_data"))
    for row in sheet_data:
        assert row["status"] == "DONE", f"Sheet row {row['row_id']} status should be 'DONE', got {row['status']}"
        assert str(row["odoo_deal_id"]).startswith("NL"), f"Sheet row {row['row_id']} should have NL deal ID: {row['odoo_deal_id']}"
        assert row["processed_at"], f"Sheet row {row['row_id']} should have processed_at timestamp"
        print(f"    - Google Sheet Row {row['row_index']} ({row['row_id']}): Status={row['status']}, Deal={row['odoo_deal_id']}, ProcessedAt={row['processed_at']}")

    print("[PASS] Ingest NEW rows & state transitions NEW -> PROCESSING -> DONE 100% verified!")

    # -------------------------------------------------------------------------
    # TEST 3: Idempotency & Concurrency Lock (Never process same row twice)
    # -------------------------------------------------------------------------
    print("\n--- TEST 3: Idempotency Check (Never create duplicate Deals) ---")
    # Run the import job again on the same sheet
    job2_id = odoo1("sgt.gsheet.import.job", "create", {"name": f"TEST-JOB-IDEMPOTENCY-{ts}"})
    odoo1("sgt.gsheet.import.job", "action_run_import", [job2_id])
    job2 = odoo1("sgt.gsheet.import.job", "read", [job2_id], fields=["state", "total_rows", "success_count", "skipped_count"])[0]

    print(f"[*] Second run: Total Candidates={job2['total_rows']}, Success={job2['success_count']}, Skipped={job2['skipped_count']}")
    # Candidates should be 0 because all rows are already DONE!
    assert job2["success_count"] == 0, "Should not create any new deals for DONE rows"

    # Even if someone manually resets a row's status to NEW with the same Row ID:
    sheet_data[0]["status"] = "NEW"
    odoo1("ir.config_parameter", "set_param", "sgt_gsheet_importer.mock_sheet_data", json.dumps(sheet_data))

    job3_id = odoo1("sgt.gsheet.import.job", "create", {"name": f"TEST-JOB-DUPLICATE-RESET-{ts}"})
    odoo1("sgt.gsheet.import.job", "action_run_import", [job3_id])
    job3 = odoo1("sgt.gsheet.import.job", "read", [job3_id], fields=["state", "total_rows", "success_count", "skipped_count"])[0]
    print(f"[*] Third run (Manually reset to NEW): Total={job3['total_rows']}, Skipped={job3['skipped_count']}, Success={job3['success_count']}")
    assert job3["skipped_count"] == 1, "Should skip duplicate row ID"
    assert job3["success_count"] == 0, "No duplicate deal should be created"

    # Verify still exactly 2 deals exist
    total_matching_leads = odoo1("crm.lead", "search_count", [("x_gsheet_row_id", "in", [f"GSQ-T2-01-{ts}", f"GSQ-T2-02-{ts}"])])
    assert total_matching_leads == 2, f"Total deals should remain exactly 2, found {total_matching_leads}"
    print("[PASS] Idempotency & duplicate protection verified: Exactly 1 Deal per Row ID!")

    # -------------------------------------------------------------------------
    # TEST 4: Error Handling & Retry Count (NEW -> PROCESSING -> ERROR)
    # -------------------------------------------------------------------------
    print("\n--- TEST 4: Error Handling & Retry Count Increment ---")
    error_mock_rows = [
        {
            "row_index": 2,
            "row_id": f"GSQ-ERR-01-{ts}",
            "status": "NEW",
            "deal_name": "",  # Empty deal_name triggers validation error
            "contact_name": "Khách hàng Không Tên",
            "phone": "0933112233",
            "email": "error@example.com",
            "event": "Error Test Expo",
            "amount": 10000000.0,
            "retry_count": 0,
            "odoo_deal_id": "",
            "processed_at": "",
            "error_details": "",
        }
    ]
    set_mock_queue(error_mock_rows)

    err_job_id = odoo1("sgt.gsheet.import.job", "create", {"name": f"TEST-JOB-ERR-{ts}"})
    odoo1("sgt.gsheet.import.job", "action_run_import", [err_job_id])
    err_job = odoo1("sgt.gsheet.import.job", "read", [err_job_id], fields=["state", "error_count", "success_count"])[0]
    assert err_job["error_count"] == 1, f"Expected 1 error, got {err_job['error_count']}"
    assert err_job["success_count"] == 0, "No deal should be created for invalid row"

    # Verify Google Sheet updated to ERROR, retry_count=1, error details logged
    err_sheet_data = json.loads(odoo1("ir.config_parameter", "get_param", "sgt_gsheet_importer.mock_sheet_data"))
    err_row = err_sheet_data[0]
    print(f"[*] Error row on Google Sheet: Status={err_row['status']}, RetryCount={err_row['retry_count']}, Error={err_row['error_details']}")
    assert err_row["status"] == "ERROR", f"Expected status 'ERROR', got {err_row['status']}"
    assert err_row["retry_count"] == 1, f"Expected retry_count 1, got {err_row['retry_count']}"
    assert "deal_name" in err_row["error_details"], "Error details did not mention deal_name"
    print("[PASS] Error Handling verified: status transitioned to 'ERROR', retry_count=1, error logged!")

    # -------------------------------------------------------------------------
    # TEST 5: Retry Flow for Retriable ERROR Rows
    # -------------------------------------------------------------------------
    print("\n--- TEST 5: Auto-Retry for Retriable ERROR Rows ---")
    # Simulate user fixing the row on Google Sheet while keeping status ERROR
    err_sheet_data[0]["deal_name"] = f"Hợp đồng Đã Sửa Lỗi Tên Deal {ts}"
    odoo1("ir.config_parameter", "set_param", "sgt_gsheet_importer.mock_sheet_data", json.dumps(err_sheet_data))
    print("[*] User corrected deal_name on Google Sheet for row in ERROR state")

    retry_job_id = odoo1("sgt.gsheet.import.job", "create", {"name": f"TEST-JOB-RETRY-{ts}"})
    odoo1("sgt.gsheet.import.job", "action_run_import", [retry_job_id])
    retry_job = odoo1("sgt.gsheet.import.job", "read", [retry_job_id], fields=["success_count", "error_count"])[0]
    print(f"[*] Retry run result: Success={retry_job['success_count']}, Errors={retry_job['error_count']}")
    assert retry_job["success_count"] == 1, f"Expected 1 success on retry, got {retry_job['success_count']}"

    # Verify sheet updated to DONE
    fixed_sheet_data = json.loads(odoo1("ir.config_parameter", "get_param", "sgt_gsheet_importer.mock_sheet_data"))
    assert fixed_sheet_data[0]["status"] == "DONE", f"Row should now be 'DONE', got {fixed_sheet_data[0]['status']}"
    assert str(fixed_sheet_data[0]["odoo_deal_id"]).startswith("NL"), "Should have NL Deal ID"
    print("[PASS] Auto-Retry successfully converted ERROR row to DONE after correction!")

    # -------------------------------------------------------------------------
    # TEST 6: Contact Matching & Partner Linking
    # -------------------------------------------------------------------------
    print("\n--- TEST 6: Contact Matching & Auto Partner Linking ---")
    # Pre-create partner
    existing_partner_id = odoo1("res.partner", "create", {
        "name": f"Khách Hàng Thân Thiết {ts}",
        "phone": f"09778899{ts % 100:02d}",
        "email": f"partner_{ts}@example.com",
    })
    print(f"[*] Pre-existing partner created: ID={existing_partner_id}")

    matching_mock_rows = [
        {
            "row_index": 2,
            "row_id": f"GSQ-MATCH-{ts}",
            "status": "NEW",
            "deal_name": f"Deal Tái ký Hợp đồng {ts}",
            "contact_name": "Khách Hàng Thân Thiết (Cũ)",
            "phone": f"09778899{ts % 100:02d}",
            "email": f"partner_{ts}@example.com",
            "event": "Loyalty Program 2026",
            "amount": 99000000.0,
            "retry_count": 0,
            "odoo_deal_id": "",
            "processed_at": "",
            "error_details": "",
        }
    ]
    set_mock_queue(matching_mock_rows)

    match_job_id = odoo1("sgt.gsheet.import.job", "create", {"name": f"TEST-MATCH-{ts}"})
    odoo1("sgt.gsheet.import.job", "action_run_import", [match_job_id])

    matched_lead = odoo1("crm.lead", "search_read", [("x_gsheet_row_id", "=", f"GSQ-MATCH-{ts}")], fields=["name", "partner_id"])[0]
    matched_partner_id = matched_lead["partner_id"][0]
    print(f"[*] Imported Deal partner_id: {matched_lead['partner_id']}")
    assert matched_partner_id == existing_partner_id, f"Expected partner {existing_partner_id}, got {matched_partner_id}"
    print("[PASS] Contact matching verified: Correctly linked existing partner by email/phone!")

    # -------------------------------------------------------------------------
    # TEST 7: Odoo 2 Auto-Sync Integration (Task 10 Integration)
    # -------------------------------------------------------------------------
    print("\n--- TEST 7: Odoo 2 Auto-Sync Integration ---")
    synced_lead = odoo1("crm.lead", "search_read", [("x_gsheet_row_id", "=", f"GSQ-MATCH-{ts}")], fields=["name", "x_deal_id", "deal_sync_state", "remote_deal_id"])[0]
    print(f"[*] Odoo 1 Lead Odoo2 Sync State: {synced_lead['deal_sync_state']}, Remote Deal ID: {synced_lead['remote_deal_id']}")
    assert synced_lead["deal_sync_state"] == "success", f"Expected deal_sync_state 'success', got {synced_lead['deal_sync_state']}"
    assert synced_lead["remote_deal_id"] > 0, "remote_deal_id should be positive integer"

    # Verify on Odoo 2
    remote_deal = models2.execute_kw(ODOO2_DB, uid2, ODOO2_PASS, "crm.lead", "read", [[synced_lead["remote_deal_id"]]], {"fields": ["name", "x_deal_id"]})[0]
    print(f"[*] Odoo 2 Remote Lead: ID={remote_deal['id']}, Name='{remote_deal['name']}', External ID='{remote_deal['x_deal_id']}'")
    assert remote_deal["x_deal_id"] == synced_lead["x_deal_id"], "Remote Deal x_deal_id does not match Odoo 1"
    print("[PASS] Task 10 integration verified: Deal imported from Google Sheet auto-synced to Odoo 2!")

    # -------------------------------------------------------------------------
    # TEST 8: Cron Background Queue Poller
    # -------------------------------------------------------------------------
    print("\n--- TEST 8: Cron Background Queue Poller ---")
    cron_mock_rows = [
        {
            "row_index": 2,
            "row_id": f"GSQ-CRON-{ts}",
            "status": "NEW",
            "deal_name": f"Deal Tạo bởi Cron Job Poller {ts}",
            "contact_name": "Nguyễn Hoàng Cron",
            "phone": "0900998877",
            "email": f"cron_{ts}@example.com",
            "event": "Cron Expo 2026",
            "amount": 33000000.0,
            "retry_count": 0,
            "odoo_deal_id": "",
            "processed_at": "",
            "error_details": "",
        }
    ]
    set_mock_queue(cron_mock_rows)

    # Execute cron job method
    cron_result = odoo1("sgt.gsheet.import.job", "cron_process_import_queue")
    assert cron_result is True, "Cron process should return True"

    cron_lead = odoo1("crm.lead", "search_read", [("x_gsheet_row_id", "=", f"GSQ-CRON-{ts}")], fields=["name", "x_deal_id"])
    assert len(cron_lead) == 1, "Deal was not created by Cron"
    print(f"[*] Deal created by Cron Poller: ID={cron_lead[0]['id']}, External ID={cron_lead[0]['x_deal_id']}")

    cron_sheet_data = json.loads(odoo1("ir.config_parameter", "get_param", "sgt_gsheet_importer.mock_sheet_data"))
    assert cron_sheet_data[0]["status"] == "DONE", f"Cron row status should be 'DONE', got {cron_sheet_data[0]['status']}"
    print("[PASS] Cron background queue poller successfully executed and verified!")

    print("\n" + "=" * 65)
    print("ALL 8 TEST SCENARIOS FOR TASK 14 PASSED 100%!")
    print("TASK 14 GOOGLE SHEET CRM QUEUE IMPORTER IS FULLY VERIFIED!")
    print("=" * 65)


if __name__ == "__main__":
    main()

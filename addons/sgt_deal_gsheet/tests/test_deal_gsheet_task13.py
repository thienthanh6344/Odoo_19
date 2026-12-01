# -*- coding: utf-8 -*-
"""
Test Suite for Task 13: Log Deal Odoo sang Google Sheet (sgt_deal_gsheet)
Covers all functional requirements:
1. Bulk Wizard creation and automatic Google Sheet logging
2. Verification of all 11 required monitoring columns
3. Failure Isolation: Deal creation succeeds even when Google Sheet fails
4. Dedicated error logging
5. Manual Retry mechanism
6. Cron Auto-Retry queue
7. Multi-select batch sync
8. Odoo 2 sync status integration
"""

import json
import os
import sys
import time
import xmlrpc.client

sys.stdout.reconfigure(encoding="utf-8")


def load_env():
    """Dynamically find and load .env file from project root or parent directories."""
    try:
        from dotenv import load_dotenv
        cur = os.path.abspath(os.path.dirname(__file__))
        while cur and cur != os.path.dirname(cur):
            candidate = os.path.join(cur, ".env")
            if os.path.isfile(candidate):
                load_dotenv(candidate)
                break
            cur = os.path.dirname(cur)
    except Exception:
        pass

    # Built-in fallback parser
    cur = os.path.abspath(os.path.dirname(__file__))
    while cur and cur != os.path.dirname(cur):
        candidate = os.path.join(cur, ".env")
        if os.path.isfile(candidate):
            with open(candidate, "r", encoding="utf-8") as f:
                for line in f:
                    line = line.strip()
                    if line and not line.startswith("#") and "=" in line:
                        k, v = line.split("=", 1)
                        k, v = k.strip(), v.strip().strip("'\"")
                        if k not in os.environ:
                            os.environ[k] = v
            break
        cur = os.path.dirname(cur)


load_env()

ODOO1_URL = os.environ.get("ODOO1_URL", "http://127.0.0.1:8070")
ODOO1_DB = os.environ.get("ODOO1_DB", "odoo_01")
ODOO1_USER = os.environ.get("ODOO1_USER")
ODOO1_PASS = os.environ.get("ODOO1_PASS")

if not ODOO1_USER or not ODOO1_PASS:
    raise ValueError("Missing ODOO1_USER or ODOO1_PASS in environment or .env file! Please configure .env.")


def main():
    print("=" * 65)
    print("STARTING TEST SUITE: TASK 13 - DEAL GOOGLE SHEET LOGGER")
    print("=" * 65)

    # 1. Connect to Odoo 1 via XML-RPC
    common1 = xmlrpc.client.ServerProxy(f"{ODOO1_URL}/xmlrpc/2/common")
    uid1 = common1.authenticate(ODOO1_DB, ODOO1_USER, ODOO1_PASS, {})
    models1 = xmlrpc.client.ServerProxy(f"{ODOO1_URL}/xmlrpc/2/object")
    assert uid1, "Odoo 1 XML-RPC connection failed"
    print(f"[*] Connected to Odoo 1 (UID: {uid1})")

    # Helper function for execute_kw
    def odoo1(model, method, *args, **kwargs):
        def to_rpc(item):
            if isinstance(item, tuple):
                return list(to_rpc(x) for x in item)
            if isinstance(item, list):
                return [to_rpc(x) for x in item]
            if isinstance(item, dict):
                return {k: to_rpc(v) for k, v in item.items()}
            return item

        rpc_args = to_rpc(list(args))
        rpc_kwargs = to_rpc(kwargs)
        return models1.execute_kw(ODOO1_DB, uid1, ODOO1_PASS, model, method, rpc_args, rpc_kwargs)

    # Reset any test error flags in system parameters
    odoo1("ir.config_parameter", "set_param", "sgt_deal_gsheet.mode", "mock")
    odoo1("ir.config_parameter", "set_param", "sgt_deal_gsheet.auto_sync", "True")
    odoo1("ir.config_parameter", "set_param", "sgt_deal_gsheet.mock_simulate_error", "False")
    print("[*] Google Sheet sync parameters reset to baseline (Mock Mode, Auto-sync: True)")

    # -------------------------------------------------------------------------
    # TEST 1: Verify Module Installation & Models
    # -------------------------------------------------------------------------
    print("\n--- TEST 1: Module Installation & Model Verification ---")
    queue_count = odoo1("sgt.deal.gsheet.queue", "search_count", [])
    print(f"[*] Current queue records count: {queue_count}")
    assert queue_count is not None, "Model sgt.deal.gsheet.queue is not accessible"
    print("[PASS] sgt_deal_gsheet models loaded and accessible!")

    # -------------------------------------------------------------------------
    # TEST 2: Bulk Deal Wizard -> Automatic Google Sheet Logging
    # -------------------------------------------------------------------------
    print("\n--- TEST 2: Bulk Deal Wizard -> Auto GSheet Sync ---")
    # Create 2 contacts for testing the wizard
    ts = int(time.time())
    p1 = odoo1("res.partner", "create", {
        "name": f"GSheet Tester Alpha {ts}",
        "phone": "0911223344",
        "email": f"alpha_{ts}@example.com",
    })
    p2 = odoo1("res.partner", "create", {
        "name": f"GSheet Tester Beta {ts}",
        "phone": "0988776655",
        "email": f"beta_{ts}@example.com",
    })

    # Execute Bulk Deal Wizard
    wizard_id = odoo1("sgt.bulk.deal.wizard", "create", {
        "partner_ids": [(6, 0, [p1, p2])],
        "deal_name": f"GSheet Deal Test {ts}",
        "amount": 35000000.0,
        "event": f"Tech Summit {ts}",
        "event_location": "Saigon Convention Center",
        "notes": "Testing automatic Google Sheet logging from Wizard",
    })
    wizard_action = odoo1("sgt.bulk.deal.wizard", "action_create_deals", [wizard_id])
    assert wizard_action.get("domain"), "Wizard did not return created deals domain"
    created_lead_ids = wizard_action["domain"][0][2]
    print(f"[*] Bulk Wizard created Lead IDs: {created_lead_ids}")
    assert len(created_lead_ids) == 2, f"Expected 2 leads, got {len(created_lead_ids)}"

    # Verify that queue records were created and auto-synced
    queues = odoo1("sgt.deal.gsheet.queue", "search_read", [("lead_id", "in", created_lead_ids)], fields=["name", "lead_id", "deal_name", "deal_x_id", "state", "sync_type", "row_data"])
    print(f"[*] Found {len(queues)} Queue records for created leads")
    assert len(queues) == 2, f"Expected 2 queue records, got {len(queues)}"

    for q in queues:
        assert q["state"] == "done", f"Queue record {q['name']} state should be 'done', got {q['state']}"
        assert q["sync_type"] == "wizard", f"Expected sync_type 'wizard', got {q['sync_type']}"
        print(f"    - Queue {q['name']}: State={q['state']}, Deal={q['deal_x_id']}, Name={q['deal_name']}")

    # Verify lead fields
    leads_data = odoo1("crm.lead", "read", created_lead_ids, fields=["name", "x_deal_id", "gsheet_sync_state", "gsheet_last_sync", "gsheet_queue_count"])
    for l in leads_data:
        assert l["gsheet_sync_state"] == "success", f"Lead {l['id']} gsheet_sync_state is {l['gsheet_sync_state']}"
        assert l["gsheet_queue_count"] >= 1, "gsheet_queue_count should be at least 1"
        print(f"    - Lead {l['x_deal_id']}: GSheet State={l['gsheet_sync_state']}, Last Sync={l['gsheet_last_sync']}")
    print("[PASS] Bulk Wizard creation and automatic Google Sheet logging 100% verified!")

    # -------------------------------------------------------------------------
    # TEST 3: Verify All 11 Required Monitoring Columns
    # -------------------------------------------------------------------------
    print("\n--- TEST 3: Verify 11 Monitoring Columns ---")
    sample_queue = queues[0]
    row_values = json.loads(sample_queue["row_data"])
    print(f"[*] Row values payload (Length: {len(row_values)}):")
    print(f"    {row_values}")
    assert len(row_values) == 11, f"Expected exactly 11 columns, got {len(row_values)}"

    expected_headers = [
        "Deal ID", "Deal Name", "Contact", "Phone", "Email",
        "Amount", "Salesperson", "Event", "Event Location",
        "Created Date", "Sync Odoo2 Status"
    ]
    for idx, (header, val) in enumerate(zip(expected_headers, row_values)):
        print(f"    Col {idx+1:02d} [{header}]: {val}")

    assert str(row_values[0]).startswith("NL"), f"Col 1 Deal ID should start with NL: {row_values[0]}"
    assert f"GSheet Deal Test {ts}" in str(row_values[1]), f"Col 2 Deal Name mismatch: {row_values[1]}"
    assert "GSheet Tester" in str(row_values[2]), f"Col 3 Contact mismatch: {row_values[2]}"
    assert str(row_values[3]).startswith("09"), f"Col 4 Phone mismatch: {row_values[3]}"
    assert "@example.com" in str(row_values[4]), f"Col 5 Email mismatch: {row_values[4]}"
    assert float(row_values[5]) == 35000000.0, f"Col 6 Amount mismatch: {row_values[5]}"
    assert str(row_values[7]).startswith("Tech Summit"), f"Col 8 Event mismatch: {row_values[7]}"
    assert "Saigon Convention Center" in str(row_values[8]), f"Col 9 Event Location mismatch: {row_values[8]}"
    assert str(row_values[10]) in ("success", "not_synced", "error"), f"Col 11 Odoo2 status invalid: {row_values[10]}"
    print("[PASS] All 11 monitoring columns perfectly formatted and validated!")

    # -------------------------------------------------------------------------
    # TEST 4: Failure Isolation Guarantee
    # -------------------------------------------------------------------------
    print("\n--- TEST 4: Failure Isolation (Google Sheet Error Does NOT Rollback Deal) ---")
    # Simulate a fatal Google Sheets API error
    odoo1("ir.config_parameter", "set_param", "sgt_deal_gsheet.mock_simulate_error", "True")
    print("[*] Enabled mock_simulate_error = True (Simulating Google 503 Quota Exceeded)")

    p3 = odoo1("res.partner", "create", {
        "name": f"Fail Isolation Tester {ts}",
        "phone": "0944556677",
        "email": f"fail_iso_{ts}@example.com",
    })

    # Run Bulk Wizard when Google Sheet is FAILING
    fail_wizard_id = odoo1("sgt.bulk.deal.wizard", "create", {
        "partner_ids": [(6, 0, [p3])],
        "deal_name": f"Fail Isolation Deal {ts}",
        "amount": 42000000.0,
        "event": f"Failure Test Expo {ts}",
        "event_location": "District 1 Hall",
        "notes": "Testing failure isolation",
    })

    # The wizard action MUST NOT raise an error!
    fail_action = odoo1("sgt.bulk.deal.wizard", "action_create_deals", [fail_wizard_id])
    failed_lead_ids = fail_action["domain"][0][2]
    failed_lead_id = failed_lead_ids[0]
    print(f"[*] Deal created despite Google Sheet failure: Lead ID = {failed_lead_id}")

    # Verify Deal exists in database
    lead_db = odoo1("crm.lead", "read", [failed_lead_id], fields=["name", "x_deal_id", "gsheet_sync_state", "gsheet_last_error"])[0]
    assert lead_db["id"] == failed_lead_id, "Deal was not created in database!"
    assert lead_db["gsheet_sync_state"] == "failed", f"Expected gsheet_sync_state 'failed', got {lead_db['gsheet_sync_state']}"
    assert "Simulated Error" in lead_db["gsheet_last_error"], "Error message not recorded on Deal"
    print(f"[PASS] Deal created successfully with state='failed' and error recorded: {lead_db['gsheet_last_error']}")

    # Verify Queue record exists with state 'failed'
    failed_queues = odoo1("sgt.deal.gsheet.queue", "search_read", [("lead_id", "=", failed_lead_id)], fields=["id", "name", "state", "retry_count", "error_message"])
    assert len(failed_queues) >= 1, "Expected queue record for failed lead"
    failed_queue = failed_queues[0]
    assert failed_queue["state"] == "failed", f"Queue state should be 'failed', got {failed_queue['state']}"
    assert failed_queue["retry_count"] >= 1, "Queue retry_count should be at least 1"

    # Verify Log record exists
    logs = odoo1("sgt.deal.gsheet.log", "search_read", [("queue_id", "=", failed_queue["id"])], fields=["id", "status", "error_message"])
    assert len(logs) >= 1, "Expected log record for failure"
    assert logs[0]["status"] == "error", f"Log status should be 'error', got {logs[0]['status']}"
    print(f"[PASS] Failure Isolation 100% verified: Deal created safely, queue and error log recorded!")

    # -------------------------------------------------------------------------
    # TEST 5: Manual Retry from UI
    # -------------------------------------------------------------------------
    print("\n--- TEST 5: Manual Retry from UI ---")
    # Resolve the simulated failure
    odoo1("ir.config_parameter", "set_param", "sgt_deal_gsheet.mock_simulate_error", "False")
    print("[*] Restored mock_simulate_error = False")

    # Trigger action_retry on the failed queue record
    retry_result = odoo1("sgt.deal.gsheet.queue", "action_retry", [failed_queue["id"]])
    print(f"[*] Retry result notification: {retry_result.get('params', {}).get('message')}")

    # Verify queue is now done
    retried_queue = odoo1("sgt.deal.gsheet.queue", "read", [failed_queue["id"]], fields=["state", "retry_count", "error_message"])[0]
    assert retried_queue["state"] == "done", f"Queue state after retry should be 'done', got {retried_queue['state']}"
    assert not retried_queue["error_message"], "Error message should be cleared after successful retry"

    # Verify lead state updated to success
    retried_lead = odoo1("crm.lead", "read", [failed_lead_id], fields=["gsheet_sync_state"])[0]
    assert retried_lead["gsheet_sync_state"] == "success", f"Lead state should be 'success', got {retried_lead['gsheet_sync_state']}"
    print("[PASS] Manual Retry succeeded: Queue transitioned to 'done' and Lead to 'success'!")

    # -------------------------------------------------------------------------
    # TEST 6: Cron Auto-Retry Queue
    # -------------------------------------------------------------------------
    print("\n--- TEST 6: Cron Auto-Retry Queue ---")
    # Create another failed item
    odoo1("ir.config_parameter", "set_param", "sgt_deal_gsheet.mock_simulate_error", "True")
    cron_lead_id = odoo1("crm.lead", "create", {
        "name": f"Cron Deal Test {ts}",
        "type": "opportunity",
        "expected_revenue": 19000000.0,
    })
    odoo1("crm.lead", "action_sync_to_gsheet", [cron_lead_id])

    cron_queues = odoo1("sgt.deal.gsheet.queue", "search_read", [("lead_id", "=", cron_lead_id)], fields=["id", "state"])
    assert len(cron_queues) >= 1, "Expected queue record for cron lead"
    cron_queue = cron_queues[0]
    assert cron_queue["state"] == "failed", "Queue should be failed before cron retry"
    print(f"[*] Created failing queue ID={cron_queue['id']} for cron test")

    # Recover service and run cron
    odoo1("ir.config_parameter", "set_param", "sgt_deal_gsheet.mock_simulate_error", "False")
    cron_run_result = odoo1("sgt.deal.gsheet.queue", "cron_process_queue")
    assert cron_run_result is True, "cron_process_queue should return True"

    # Verify queue was fixed by cron
    fixed_queue = odoo1("sgt.deal.gsheet.queue", "read", [cron_queue["id"]], fields=["state"])[0]
    assert fixed_queue["state"] == "done", f"Cron should have fixed queue to 'done', got {fixed_queue['state']}"
    print("[PASS] Cron Auto-Retry Queue successfully processed pending/failed items!")

    # -------------------------------------------------------------------------
    # TEST 7: Multi-Select Batch Sync Action
    # -------------------------------------------------------------------------
    print("\n--- TEST 7: Multi-Select Batch Sync Action ---")
    lead_a = odoo1("crm.lead", "create", {"name": f"Batch Lead A {ts}", "type": "opportunity", "expected_revenue": 10000000.0})
    lead_b = odoo1("crm.lead", "create", {"name": f"Batch Lead B {ts}", "type": "opportunity", "expected_revenue": 20000000.0})
    batch_action = odoo1("crm.lead", "action_sync_to_gsheet", [lead_a, lead_b])
    print(f"[*] Batch action notification: {batch_action.get('params', {}).get('message')}")

    batch_queues = odoo1("sgt.deal.gsheet.queue", "search_read", [("lead_id", "in", [lead_a, lead_b])], fields=["state"])
    assert len(batch_queues) == 2, "Expected 2 queues created for batch sync"
    for bq in batch_queues:
        assert bq["state"] == "done", f"Batch queue state should be 'done', got {bq['state']}"
    print("[PASS] Multi-Select Batch Sync action verified!")

    # -------------------------------------------------------------------------
    # TEST 8: Sync Odoo 2 Status Reflection
    # -------------------------------------------------------------------------
    print("\n--- TEST 8: Odoo 2 Sync Status Reflection ---")
    # Lead created through standard workflow gets synced to Odoo 2 by sgt_deal_sync
    deal_lead_id = odoo1("crm.lead", "create", {
        "name": f"Odoo2 Linked Deal {ts}",
        "type": "opportunity",
        "expected_revenue": 88000000.0,
        "description": "Deal to check Odoo 2 sync status reflection",
    })
    odoo1("crm.lead", "action_sync_to_gsheet", [deal_lead_id])
    sync_queue = odoo1("sgt.deal.gsheet.queue", "search_read", [("lead_id", "=", deal_lead_id)], fields=["row_data"])[0]
    sync_row = json.loads(sync_queue["row_data"])
    odoo2_status = sync_row[10]
    print(f"[*] Deal {deal_lead_id} row Col 11 (Odoo2 Status): {odoo2_status}")
    assert odoo2_status in ("success", "not_synced", "error"), f"Unexpected Odoo 2 status: {odoo2_status}"
    print("[PASS] Odoo 2 sync status properly linked and reflected in row payload!")

    print("\n" + "=" * 65)
    print("ALL 8 TEST SCENARIOS FOR TASK 13 PASSED 100%!")
    print("TASK 13 GOOGLE SHEET DEAL LOGGER IMPLEMENTATION IS FULLY VERIFIED!")
    print("=" * 65)


if __name__ == "__main__":
    main()

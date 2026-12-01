import sys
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
    print("=" * 60)
    print("STARTING TEST SUITE: TASK 10 - DEAL SYNC ODOO 1 -> ODOO 2")
    print("=" * 60)

    # 1. Connect to both Odoos
    common1 = xmlrpc.client.ServerProxy(f"{ODOO1_URL}/xmlrpc/2/common")
    uid1 = common1.authenticate(ODOO1_DB, ODOO1_USER, ODOO1_PASS, {})
    models1 = xmlrpc.client.ServerProxy(f"{ODOO1_URL}/xmlrpc/2/object")
    assert uid1, "Odoo 1 authentication failed"
    print(f"[*] Connected to Odoo 1 (UID: {uid1})")

    common2 = xmlrpc.client.ServerProxy(f"{ODOO2_URL}/xmlrpc/2/common")
    uid2 = common2.authenticate(ODOO2_DB, ODOO2_USER, ODOO2_PASS, {})
    models2 = xmlrpc.client.ServerProxy(f"{ODOO2_URL}/xmlrpc/2/object")
    assert uid2, "Odoo 2 authentication failed"
    print(f"[*] Connected to Odoo 2 (UID: {uid2})")

    # -------------------------------------------------------------
    # TEST 1: Happy Path - Create Deal on Odoo 1 -> Auto Sync to Odoo 2
    # -------------------------------------------------------------
    print("\n--- TEST 1: Automatic Deal Creation & Sync to Odoo 2 ---")
    lead_vals_1 = {
        "name": "Auto Sync Deal NL-Test-01",
        "type": "opportunity",
        "expected_revenue": 25000000.0,
        "description": "Auto sync opportunity for Task 10",
        "sgt_event": "AI Summit 2026",
        "sgt_event_location": "Saigon Exhibition Center",
    }
    lead1_id = models1.execute_kw(
        ODOO1_DB, uid1, ODOO1_PASS, "crm.lead", "create", [lead_vals_1]
    )
    print(f"Created Lead on Odoo 1: ID = {lead1_id}")

    lead1_data = models1.execute_kw(
        ODOO1_DB,
        uid1,
        ODOO1_PASS,
        "crm.lead",
        "read",
        [[lead1_id]],
        {
            "fields": [
                "name",
                "x_deal_id",
                "deal_sync_state",
                "remote_deal_id",
                "deal_sync_retry_count",
                "deal_sync_log_ids",
            ]
        },
    )[0]
    expected_x_deal_id = f"NL{lead1_id}"
    print(f"Odoo 1 Lead Data: {lead1_data}")
    assert (
        lead1_data["x_deal_id"] == expected_x_deal_id
    ), f"Expected x_deal_id={expected_x_deal_id}, got {lead1_data['x_deal_id']}"
    assert (
        lead1_data["deal_sync_state"] == "success"
    ), f"Expected deal_sync_state='success', got {lead1_data['deal_sync_state']}"
    assert lead1_data["remote_deal_id"] > 0, "Expected remote_deal_id > 0"
    print(
        f"[PASS] Odoo 1 Deal has x_deal_id={expected_x_deal_id} and deal_sync_state='success'"
    )

    # Check on Odoo 2
    odoo2_leads = models2.execute_kw(
        ODOO2_DB,
        uid2,
        ODOO2_PASS,
        "crm.lead",
        "search_read",
        [[("x_deal_id", "=", expected_x_deal_id)]],
        {
            "fields": [
                "name",
                "type",
                "expected_revenue",
                "description",
                "x_deal_id",
                "x_event",
                "x_event_location",
            ]
        },
    )
    assert len(odoo2_leads) == 1, f"Expected 1 deal on Odoo 2, got {len(odoo2_leads)}"
    odoo2_lead = odoo2_leads[0]
    print(f"Odoo 2 Lead Data: {odoo2_lead}")
    assert odoo2_lead["name"] == "Auto Sync Deal NL-Test-01"
    assert odoo2_lead["expected_revenue"] == 25000000.0
    assert odoo2_lead["x_deal_id"] == expected_x_deal_id
    assert odoo2_lead["x_event"] == "AI Summit 2026"
    assert odoo2_lead["x_event_location"] == "Saigon Exhibition Center"
    print("[PASS] Odoo 2 Deal perfectly matches Odoo 1 Deal fields!")

    # Check logs on Odoo 1
    log_ids = lead1_data["deal_sync_log_ids"]
    assert len(log_ids) >= 1, "Expected at least 1 sync log record"
    logs = models1.execute_kw(
        ODOO1_DB,
        uid1,
        ODOO1_PASS,
        "sgt.deal.sync.log",
        "read",
        [log_ids],
        {"fields": ["status", "remote_deal_id", "sync_type"]},
    )
    print(f"Odoo 1 Deal Sync Logs: {logs}")
    assert logs[0]["status"] == "success"
    print("[PASS] Deal sync log recorded successfully!")

    # -------------------------------------------------------------
    # TEST 2: Deal with Partner Linking
    # -------------------------------------------------------------
    print("\n--- TEST 2: Deal with Partner Linking to Odoo 2 ---")
    # Find or create a partner on Odoo 1 with phone
    p1_ids = models1.execute_kw(
        ODOO1_DB,
        uid1,
        ODOO1_PASS,
        "res.partner",
        "search",
        [[("phone", "=", "0901234567")]],
    )
    if not p1_ids:
        p1_id = models1.execute_kw(
            ODOO1_DB,
            uid1,
            ODOO1_PASS,
            "res.partner",
            "create",
            [
                {
                    "name": "Partner Test Task 10",
                    "phone": "0901234567",
                    "email": "partner10@example.com",
                }
            ],
        )
    else:
        p1_id = p1_ids[0]

    lead2_id = models1.execute_kw(
        ODOO1_DB,
        uid1,
        ODOO1_PASS,
        "crm.lead",
        "create",
        [
            {
                "name": "Deal with Partner NL-Test-02",
                "type": "opportunity",
                "partner_id": p1_id,
                "expected_revenue": 10000000.0,
            }
        ],
    )
    lead2_data = models1.execute_kw(
        ODOO1_DB,
        uid1,
        ODOO1_PASS,
        "crm.lead",
        "read",
        [[lead2_id]],
        {"fields": ["x_deal_id", "deal_sync_state", "remote_deal_id"]},
    )[0]
    print(f"Created Lead 2: {lead2_data}")
    assert lead2_data["deal_sync_state"] == "success"

    # Check partner link on Odoo 2
    odoo2_lead2 = models2.execute_kw(
        ODOO2_DB,
        uid2,
        ODOO2_PASS,
        "crm.lead",
        "read",
        [[lead2_data["remote_deal_id"]]],
        {"fields": ["partner_id"]},
    )[0]
    assert odoo2_lead2["partner_id"], "Remote Deal should have partner_id set!"
    print(f"Odoo 2 Deal partner: {odoo2_lead2['partner_id']}")
    print("[PASS] Deal partner successfully resolved/linked on Odoo 2!")

    # -------------------------------------------------------------
    # TEST 3: Failure Isolation (No Rollback on Odoo 2 Error)
    # -------------------------------------------------------------
    print("\n--- TEST 3: Failure Isolation (No Rollback on Remote Error) ---")
    config_id = models1.execute_kw(
        ODOO1_DB, uid1, ODOO1_PASS, "sgt.remote.odoo", "search", [[("active", "=", True)]]
    )[0]
    # Temporarily set wrong password on remote config to simulate error
    models1.execute_kw(
        ODOO1_DB,
        uid1,
        ODOO1_PASS,
        "sgt.remote.odoo",
        "write",
        [[config_id], {"password": "WRONG_PASSWORD_123"}],
    )

    lead3_id = None
    try:
        lead3_id = models1.execute_kw(
            ODOO1_DB,
            uid1,
            ODOO1_PASS,
            "crm.lead",
            "create",
            [
                {
                    "name": "Deal Failing Remote NL-Test-03",
                    "type": "opportunity",
                    "expected_revenue": 30000000.0,
                }
            ],
        )
        print(f"Created Lead 3 on Odoo 1 despite remote error: ID = {lead3_id}")
    except Exception as e:
        assert False, f"Lead creation was rolled back! Exception: {e}"

    assert lead3_id, "Lead 3 must exist on Odoo 1!"
    lead3_data = models1.execute_kw(
        ODOO1_DB,
        uid1,
        ODOO1_PASS,
        "crm.lead",
        "read",
        [[lead3_id]],
        {
            "fields": [
                "x_deal_id",
                "deal_sync_state",
                "deal_sync_last_error",
                "deal_sync_retry_count",
            ]
        },
    )[0]
    print(f"Lead 3 Data: {lead3_data}")
    assert (
        lead3_data["deal_sync_state"] == "error"
    ), f"Expected 'error', got {lead3_data['deal_sync_state']}"
    assert lead3_data["deal_sync_retry_count"] == 1
    assert lead3_data["deal_sync_last_error"], "Expected deal_sync_last_error to be set"
    print(f"Error logged as expected: {lead3_data['deal_sync_last_error']}")
    print(
        "[PASS] Failure Isolation verified: Deal was NOT rolled back, error recorded!"
    )

    # -------------------------------------------------------------
    # TEST 4: Retry Sync (Manual Action)
    # -------------------------------------------------------------
    print("\n--- TEST 4: Retry Sync Action ---")
    # Restore correct password on remote config
    models1.execute_kw(
        ODOO1_DB,
        uid1,
        ODOO1_PASS,
        "sgt.remote.odoo",
        "write",
        [[config_id], {"password": ODOO2_PASS}],
    )

    # Call action_retry_deal_sync on Lead 3
    retry_res = models1.execute_kw(
        ODOO1_DB, uid1, ODOO1_PASS, "crm.lead", "action_retry_deal_sync", [[lead3_id]]
    )
    print(f"Retry action result: {retry_res}")

    lead3_retry_data = models1.execute_kw(
        ODOO1_DB,
        uid1,
        ODOO1_PASS,
        "crm.lead",
        "read",
        [[lead3_id]],
        {
            "fields": [
                "x_deal_id",
                "deal_sync_state",
                "remote_deal_id",
                "deal_sync_last_error",
            ]
        },
    )[0]
    print(f"Lead 3 after retry: {lead3_retry_data}")
    assert lead3_retry_data["deal_sync_state"] == "success"
    assert lead3_retry_data["remote_deal_id"] > 0
    assert not lead3_retry_data["deal_sync_last_error"]
    print("[PASS] Manual Retry Sync succeeded!")

    # -------------------------------------------------------------
    # TEST 5: Idempotency (Multiple retries do not duplicate)
    # -------------------------------------------------------------
    print("\n--- TEST 5: Idempotency (No duplicate on retry) ---")
    # Call retry again
    models1.execute_kw(
        ODOO1_DB, uid1, ODOO1_PASS, "crm.lead", "action_retry_deal_sync", [[lead3_id]]
    )
    odoo2_matches = models2.execute_kw(
        ODOO2_DB,
        uid2,
        ODOO2_PASS,
        "crm.lead",
        "search",
        [[("x_deal_id", "=", lead3_retry_data["x_deal_id"])]],
    )
    assert (
        len(odoo2_matches) == 1
    ), f"Expected exactly 1 remote deal, got {len(odoo2_matches)}"
    print(f"[PASS] Idempotency verified: exactly 1 remote deal found ({odoo2_matches[0]})")

    # -------------------------------------------------------------
    # TEST 6: Integration with Task 9 Bulk Deal Wizard
    # -------------------------------------------------------------
    print("\n--- TEST 6: Integration with Task 9 Bulk Deal Wizard ---")
    # Create 2 contacts for wizard
    p_wizard_1 = models1.execute_kw(
        ODOO1_DB,
        uid1,
        ODOO1_PASS,
        "res.partner",
        "create",
        [{"name": "Bulk Contact A", "phone": "0911000001"}],
    )
    p_wizard_2 = models1.execute_kw(
        ODOO1_DB,
        uid1,
        ODOO1_PASS,
        "res.partner",
        "create",
        [{"name": "Bulk Contact B", "phone": "0911000002"}],
    )

    wizard_id = models1.execute_kw(
        ODOO1_DB,
        uid1,
        ODOO1_PASS,
        "sgt.bulk.deal.wizard",
        "create",
        [
            {
                "partner_ids": [(6, 0, [p_wizard_1, p_wizard_2])],
                "deal_name": "Bulk Deal Task 10",
                "amount": 12000000.0,
                "notes": "Created via Task 9 Wizard",
                "event": "Vietnam Expo 2026",
                "event_location": "Hanoi ICB",
            }
        ],
    )
    wizard_action = models1.execute_kw(
        ODOO1_DB,
        uid1,
        ODOO1_PASS,
        "sgt.bulk.deal.wizard",
        "action_create_deals",
        [[wizard_id]],
    )
    print(f"Wizard action result: {wizard_action}")
    created_lead_domain = wizard_action.get("domain", [])
    created_lead_ids = [cond[2] for cond in created_lead_domain if cond[0] == "id"][0]
    print(f"Created lead IDs via wizard: {created_lead_ids}")
    assert len(created_lead_ids) == 2, "Expected 2 leads created"

    for lid in created_lead_ids:
        ldata = models1.execute_kw(
            ODOO1_DB,
            uid1,
            ODOO1_PASS,
            "crm.lead",
            "read",
            [[lid]],
            {"fields": ["x_deal_id", "deal_sync_state", "remote_deal_id"]},
        )[0]
        print(f"Bulk lead {lid}: {ldata}")
        assert ldata["x_deal_id"] == f"NL{lid}"
        assert ldata["deal_sync_state"] == "success"
        # Check Odoo 2
        r_lead = models2.execute_kw(
            ODOO2_DB,
            uid2,
            ODOO2_PASS,
            "crm.lead",
            "read",
            [[ldata["remote_deal_id"]]],
            {"fields": ["name", "x_deal_id", "x_event", "expected_revenue"]},
        )[0]
        print(f"Odoo 2 Bulk Lead: {r_lead}")
        assert r_lead["x_deal_id"] == f"NL{lid}"
        assert r_lead["x_event"] == "Vietnam Expo 2026"
    print("[PASS] Integration with Task 9 Bulk Deal Wizard 100% verified!")

    # -------------------------------------------------------------
    # TEST 7: Cron Auto-Retry Queue
    # -------------------------------------------------------------
    print("\n--- TEST 7: Cron Auto-Retry Queue ---")
    # Simulate a failed deal
    lead_cron_id = models1.execute_kw(
        ODOO1_DB,
        uid1,
        ODOO1_PASS,
        "crm.lead",
        "create",
        [
            {
                "name": "Deal Cron Test NL-Test-07",
                "type": "opportunity",
                "expected_revenue": 50000000.0,
            }
        ],
        {"context": {"skip_deal_sync": True}},
    )
    # Manually mark as error
    models1.execute_kw(
        ODOO1_DB,
        uid1,
        ODOO1_PASS,
        "crm.lead",
        "write",
        [
            [lead_cron_id],
            {"deal_sync_state": "error", "deal_sync_last_error": "Simulated error"},
        ],
    )

    # Run cron
    models1.execute_kw(
        ODOO1_DB, uid1, ODOO1_PASS, "crm.lead", "cron_retry_deal_sync", []
    )

    # Verify synced
    lead_cron_data = models1.execute_kw(
        ODOO1_DB,
        uid1,
        ODOO1_PASS,
        "crm.lead",
        "read",
        [[lead_cron_id]],
        {"fields": ["deal_sync_state", "remote_deal_id"]},
    )[0]
    print(f"Deal Cron after retry: {lead_cron_data}")
    assert lead_cron_data["deal_sync_state"] == "success"
    assert lead_cron_data["remote_deal_id"] > 0
    print("[PASS] Cron Auto-Retry Queue verified!")

    print("\n" + "=" * 60)
    print("ALL 7 TEST SCENARIOS PASSED 100%!")
    print("TASK 10 IMPLEMENTATION IS FULLY VERIFIED!")
    print("=" * 60)


if __name__ == "__main__":
    main()

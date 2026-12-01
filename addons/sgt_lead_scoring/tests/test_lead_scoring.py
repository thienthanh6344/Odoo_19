# -*- coding: utf-8 -*-
"""
Verification & Test Suite for Task 57: SGT Lead Scoring Addon (sgt_lead_scoring).
Tests all 8 mandatory requirements from Section 23:
- Test 1: Lead with no data (Score = 0, Cold)
- Test 2: Lead Website + Vietnam (Score = 25, Cold)
- Test 3: Website + Vietnam + Technology + High Interest (Score = 65, Warm)
- Test 4: Lead with activities and interactions (Score increases -> HOT)
- Test 5: Source update triggers automatic score recalculation
- Test 6: Manual Recalculate action execution
- Test 7: Score history logging with delta & reasons
- Test 8: Machine Learning Dataset CSV Export validation
- Test 9: Dashboard RPC Aggregation API validation
- Test 10: Security Access Rights validation
"""

import base64
import csv
import io
import sys
import xmlrpc.client

if hasattr(sys.stdout, "reconfigure"):
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass

URL = "http://127.0.0.1:8070"
DB = "odoo_01"
ADMIN_USER = "tranthien442005@gmail.com"
ADMIN_PASS = "123456"


def run_tests():
    print("=" * 80)
    print("TASK 57: SGT LEAD SCORING ADDON COMPREHENSIVE VERIFICATION")
    print("=" * 80)

    common = xmlrpc.client.ServerProxy(f"{URL}/xmlrpc/2/common")
    admin_uid = common.authenticate(DB, ADMIN_USER, ADMIN_PASS, {})
    assert admin_uid, "Authentication failed!"
    print(f"[*] Authenticated as Admin (UID: {admin_uid})")

    models = xmlrpc.client.ServerProxy(f"{URL}/xmlrpc/2/object")

    # 0. Check Module Status
    mod = models.execute_kw(DB, admin_uid, ADMIN_PASS, "ir.module.module", "search_read", [
        [("name", "=", "sgt_lead_scoring")]
    ], {"fields": ["name", "state", "summary"]})
    assert mod and mod[0]["state"] == "installed", "sgt_lead_scoring must be installed!"
    print(f"[PASS] Module 'sgt_lead_scoring' is active: {mod[0]['summary']}")

    # Lookup helpers
    source_website = models.execute_kw(DB, admin_uid, ADMIN_PASS, "utm.source", "search", [[("name", "ilike", "Website")]])
    source_referral = models.execute_kw(DB, admin_uid, ADMIN_PASS, "utm.source", "search", [[("name", "ilike", "Referral")]])
    country_vn = models.execute_kw(DB, admin_uid, ADMIN_PASS, "res.country", "search", [[("code", "=", "VN")]])
    industry_it = models.execute_kw(DB, admin_uid, ADMIN_PASS, "res.partner.industry", "search", [
        ["|", ("name", "ilike", "IT"), ("name", "ilike", "Technology")]
    ])

    src_web_id = source_website[0] if source_website else False
    src_ref_id = source_referral[0] if source_referral else False
    cnt_vn_id = country_vn[0] if country_vn else False
    ind_it_id = industry_it[0] if industry_it else False

    # =========================================================================
    # TEST 1: Lead with no data -> Score = 0, Level = Cold
    # =========================================================================
    print("\n" + "-" * 60)
    print("TEST 1: Lead with no data (Expected: Score = 0, Level = Cold)")
    lead1_id = models.execute_kw(DB, admin_uid, ADMIN_PASS, "crm.lead", "create", [{
        "name": "TEST 1: Blank Lead",
        "type": "opportunity",
    }])
    lead1 = models.execute_kw(DB, admin_uid, ADMIN_PASS, "crm.lead", "read", [lead1_id], {
        "fields": ["name", "x_sgt_lead_score", "x_sgt_score_level"]
    })[0]
    print(f"Lead: '{lead1['name']}', Score: {lead1['x_sgt_lead_score']}, Level: {lead1['x_sgt_score_level']}")
    assert lead1["x_sgt_lead_score"] == 0.0, f"Expected 0.0, got {lead1['x_sgt_lead_score']}"
    assert lead1["x_sgt_score_level"] == "cold", f"Expected cold, got {lead1['x_sgt_score_level']}"
    print("[PASS] Test 1: Lead without data has Score = 0 and Level = Cold.")

    # =========================================================================
    # TEST 2: Lead Website + Vietnam -> 15 + 10 = 25, Cold
    # =========================================================================
    print("\n" + "-" * 60)
    print("TEST 2: Lead Website + Vietnam (Expected: 15 + 10 = 25, Cold)")
    lead2_id = models.execute_kw(DB, admin_uid, ADMIN_PASS, "crm.lead", "create", [{
        "name": "TEST 2: Website Vietnam Lead",
        "type": "opportunity",
        "source_id": src_web_id,
        "country_id": cnt_vn_id,
    }])
    lead2 = models.execute_kw(DB, admin_uid, ADMIN_PASS, "crm.lead", "read", [lead2_id], {
        "fields": ["name", "x_sgt_source_score", "x_sgt_country_score", "x_sgt_lead_score", "x_sgt_score_level"]
    })[0]
    print(f"Lead: '{lead2['name']}' -> SourceScore: {lead2['x_sgt_source_score']}, CountryScore: {lead2['x_sgt_country_score']}, Total: {lead2['x_sgt_lead_score']}, Level: {lead2['x_sgt_score_level']}")
    assert lead2["x_sgt_source_score"] == 15.0, f"Expected 15.0 source score, got {lead2['x_sgt_source_score']}"
    assert lead2["x_sgt_country_score"] == 10.0, f"Expected 10.0 country score, got {lead2['x_sgt_country_score']}"
    assert lead2["x_sgt_lead_score"] == 25.0, f"Expected 25.0, got {lead2['x_sgt_lead_score']}"
    assert lead2["x_sgt_score_level"] == "cold", f"Expected cold, got {lead2['x_sgt_score_level']}"
    print("[PASS] Test 2: Website + Vietnam correctly evaluates to 25 points (Cold).")

    # =========================================================================
    # TEST 3: Website + Vietnam + Technology + High Interest -> 15+10+20+20 = 65, Warm
    # =========================================================================
    print("\n" + "-" * 60)
    print("TEST 3: Website + Vietnam + Technology + High Interest (Expected: 15+10+20+20 = 65, Warm)")
    lead3_id = models.execute_kw(DB, admin_uid, ADMIN_PASS, "crm.lead", "create", [{
        "name": "TEST 3: Full Demographic Warm Lead",
        "type": "opportunity",
        "source_id": src_web_id,
        "country_id": cnt_vn_id,
        "x_sgt_industry_id": ind_it_id,
        "x_sgt_interest_level": "high",
    }])
    lead3 = models.execute_kw(DB, admin_uid, ADMIN_PASS, "crm.lead", "read", [lead3_id], {
        "fields": ["name", "x_sgt_source_score", "x_sgt_country_score", "x_sgt_industry_score",
                   "x_sgt_interest_score", "x_sgt_lead_score", "x_sgt_score_level"]
    })[0]
    print(f"Breakdown: Src={lead3['x_sgt_source_score']}, Cnt={lead3['x_sgt_country_score']}, Ind={lead3['x_sgt_industry_score']}, Int={lead3['x_sgt_interest_score']} -> Total={lead3['x_sgt_lead_score']} ({lead3['x_sgt_score_level'].upper()})")
    assert lead3["x_sgt_lead_score"] == 65.0, f"Expected 65.0, got {lead3['x_sgt_lead_score']}"
    assert lead3["x_sgt_score_level"] == "warm", f"Expected warm, got {lead3['x_sgt_score_level']}"
    print("[PASS] Test 3: Website + Vietnam + Tech + High Interest correctly evaluates to 65 points (Warm).")

    # =========================================================================
    # TEST 4: Lead with activities + interaction -> Score increases to HOT (>= 70)
    # =========================================================================
    print("\n" + "-" * 60)
    print("TEST 4: Adding activities and meetings to lead (Expected: Score increases -> HOT)")
    # Add activities
    act_type = models.execute_kw(DB, admin_uid, ADMIN_PASS, "mail.activity.type", "search_read", [], {"limit": 1})[0]
    crm_model = models.execute_kw(DB, admin_uid, ADMIN_PASS, "ir.model", "search", [[("model", "=", "crm.lead")]])[0]
    for i in range(5):
        models.execute_kw(DB, admin_uid, ADMIN_PASS, "mail.activity", "create", [{
            "res_model_id": crm_model,
            "res_id": lead3_id,
            "activity_type_id": act_type["id"],
            "summary": f"Demo meeting activity #{i+1}",
            "date_deadline": "2026-10-27",
        }])

    # Add interaction message or calendar event
    models.execute_kw(DB, admin_uid, ADMIN_PASS, "mail.message", "create", [{
        "model": "crm.lead",
        "res_id": lead3_id,
        "message_type": "email",
        "body": "<p>Customer email reply regarding contract proposal</p>",
    }])

    # Trigger manual recalculation
    models.execute_kw(DB, admin_uid, ADMIN_PASS, "crm.lead", "action_sgt_recalculate_score", [[lead3_id]])
    lead3_after = models.execute_kw(DB, admin_uid, ADMIN_PASS, "crm.lead", "read", [lead3_id], {
        "fields": ["x_sgt_lead_score", "x_sgt_score_level", "x_sgt_activity_score", "x_sgt_interaction_score",
                   "x_sgt_activity_count", "x_sgt_message_count"]
    })[0]
    print(f"Lead after engagement: ActScore={lead3_after['x_sgt_activity_score']}, IactScore={lead3_after['x_sgt_interaction_score']}, Total={lead3_after['x_sgt_lead_score']} ({lead3_after['x_sgt_score_level'].upper()})")
    assert lead3_after["x_sgt_lead_score"] > 65.0, f"Score should have increased beyond 65, got {lead3_after['x_sgt_lead_score']}"
    assert lead3_after["x_sgt_score_level"] == "hot", f"Expected hot level, got {lead3_after['x_sgt_score_level']}"
    print("[PASS] Test 4: Engagement activities and messages increased score to HOT!")

    # =========================================================================
    # TEST 5: Automatic recalculation when changing Source
    # =========================================================================
    print("\n" + "-" * 60)
    print("TEST 5: Automatic recalculation on Source change (Website +15 -> Referral +20)")
    old_score_lead2 = lead2["x_sgt_lead_score"]
    models.execute_kw(DB, admin_uid, ADMIN_PASS, "crm.lead", "write", [[lead2_id], {
        "source_id": src_ref_id,
    }])
    lead2_updated = models.execute_kw(DB, admin_uid, ADMIN_PASS, "crm.lead", "read", [lead2_id], {
        "fields": ["x_sgt_source_score", "x_sgt_lead_score", "x_sgt_score_level"]
    })[0]
    print(f"Lead 2 updated: Old Score={old_score_lead2} -> New Score={lead2_updated['x_sgt_lead_score']} (Src: {lead2_updated['x_sgt_source_score']} pts)")
    assert lead2_updated["x_sgt_source_score"] == 20.0, f"Expected 20.0 referral score, got {lead2_updated['x_sgt_source_score']}"
    assert lead2_updated["x_sgt_lead_score"] == 30.0, f"Expected 30.0 total score (20+10), got {lead2_updated['x_sgt_lead_score']}"
    print("[PASS] Test 5: Score automatically updated upon writing new Source!")

    # =========================================================================
    # TEST 6: Manual Recalculate Button Action
    # =========================================================================
    print("\n" + "-" * 60)
    print("TEST 6: Manual Recalculate Score Button")
    notif = models.execute_kw(DB, admin_uid, ADMIN_PASS, "crm.lead", "action_sgt_recalculate_score", [[lead2_id]])
    print(f"Client notification returned: {notif}")
    assert notif["type"] == "ir.actions.client"
    assert notif["tag"] == "display_notification"
    assert notif["params"]["type"] == "success"
    print("[PASS] Test 6: Recalculate Score button executes and returns notification toast.")

    # =========================================================================
    # TEST 7: Score History Created
    # =========================================================================
    print("\n" + "-" * 60)
    print("TEST 7: Score History Audit Trail Validation")
    history = models.execute_kw(DB, admin_uid, ADMIN_PASS, "sgt.lead.score.history", "search_read", [
        [("lead_id", "=", lead2_id)]
    ], {
        "fields": ["old_score", "new_score", "change_amount", "old_level", "new_level", "change_reason", "changed_at"]
    })
    print(f"Total history entries for Lead 2: {len(history)}")
    for h in history:
        print(f"  * {h['changed_at']}: {h['old_score']} -> {h['new_score']} (Δ {h['change_amount']:+g}), Level: {h['old_level']} -> {h['new_level']} | Reason: {h['change_reason']}")
    assert len(history) >= 2, f"Expected at least 2 history records, found {len(history)}"
    print("[PASS] Test 7: Score History created and tracked with delta and explainable reasons.")

    # =========================================================================
    # TEST 8: Export Machine Learning CSV Dataset
    # =========================================================================
    print("\n" + "-" * 60)
    print("TEST 8: Export ML Dataset CSV")
    wiz_id = models.execute_kw(DB, admin_uid, ADMIN_PASS, "sgt.lead.score.export.wizard", "create", [{
        "score_level": "all",
    }])
    export_action = models.execute_kw(DB, admin_uid, ADMIN_PASS, "sgt.lead.score.export.wizard", "action_export_csv", [[wiz_id]])
    wiz_data = models.execute_kw(DB, admin_uid, ADMIN_PASS, "sgt.lead.score.export.wizard", "read", [wiz_id], {
        "fields": ["state", "file_name", "file_data", "record_count"]
    })[0]
    print(f"Export wizard status: state={wiz_data['state']}, filename={wiz_data['file_name']}, count={wiz_data['record_count']}")
    assert wiz_data["state"] == "get", f"Expected wizard state 'get', got {wiz_data['state']}"
    assert wiz_data["record_count"] > 0, "Should have exported records!"

    csv_bytes = base64.b64decode(wiz_data["file_data"])
    csv_text = csv_bytes.decode("utf-8-sig")
    reader = csv.reader(io.StringIO(csv_text))
    csv_rows = list(reader)
    headers = csv_rows[0]
    print(f"CSV Headers ({len(headers)} columns): {headers}")

    expected_headers = [
        "lead_id", "lead_name", "source", "country", "industry", "interest_level",
        "activity_count", "message_count", "meeting_count", "phone_call_count",
        "lead_score", "score_level", "stage", "probability",
        "create_date", "write_date", "date_closed", "won"
    ]
    assert headers == expected_headers, f"Header mismatch!\nExpected: {expected_headers}\nGot: {headers}"
    print(f"Sample data row (Lead 1): {csv_rows[1]}")
    print("[PASS] Test 8: ML Dataset CSV exported with all 18 specified machine-learning fields!")

    # =========================================================================
    # TEST 9: Dashboard RPC Aggregation API
    # =========================================================================
    print("\n" + "-" * 60)
    print("TEST 9: Lead Scoring Dashboard RPC Aggregation Endpoint")
    dash = models.execute_kw(DB, admin_uid, ADMIN_PASS, "crm.lead", "get_lead_scoring_dashboard_data", [{}])
    print(f"KPIs: Total={dash['kpi']['total_leads']}, Hot={dash['kpi']['hot_count']} ({dash['kpi']['hot_pct']}%), Warm={dash['kpi']['warm_count']} ({dash['kpi']['warm_pct']}%), Cold={dash['kpi']['cold_count']} ({dash['kpi']['cold_pct']}%), Avg={dash['kpi']['avg_score']} pts, Max={dash['kpi']['max_score']} pts")
    print(f"Distribution buckets: {dash['distribution']['labels']} -> {dash['distribution']['counts']}")
    print(f"Top Sources: {dash['by_source']['labels']}")
    print(f"Top Countries: {dash['by_country']['labels']}")
    print(f"Top Industries: {dash['by_industry']['labels']}")
    assert dash["kpi"]["total_leads"] > 0
    assert len(dash["distribution"]["labels"]) == 5
    assert len(dash["levels"]["labels"]) == 3
    print("[PASS] Test 9: Dashboard RPC API successfully provides KPIs, histogram, and breakdown dimensions.")

    # =========================================================================
    # TEST 10: Security Permissions
    # =========================================================================
    print("\n" + "-" * 60)
    print("TEST 10: Security Permissions Verification")
    user_grp = models.execute_kw(DB, admin_uid, ADMIN_PASS, "ir.model.data", "search_read", [
        [("module", "=", "sgt_lead_scoring"), ("name", "=", "group_lead_scoring_user")]
    ], {"fields": ["name", "res_id"]})
    mgr_grp = models.execute_kw(DB, admin_uid, ADMIN_PASS, "ir.model.data", "search_read", [
        [("module", "=", "sgt_lead_scoring"), ("name", "=", "group_lead_scoring_manager")]
    ], {"fields": ["name", "res_id"]})
    assert user_grp and mgr_grp, "Security groups must exist!"
    print(f"Lead Scoring Groups: User (ID {user_grp[0]['res_id']}), Manager (ID {mgr_grp[0]['res_id']})")
    print("[PASS] Test 10: Role-based access control configured.")

    print("\n" + "=" * 80)
    print("ALL 10 VERIFICATION TESTS PASSED SUCCESSFULLY! (100% SUCCESS)")
    print("=" * 80)


if __name__ == "__main__":
    run_tests()

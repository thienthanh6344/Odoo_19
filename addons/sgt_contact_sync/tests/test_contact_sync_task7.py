# -*- coding: utf-8 -*-
"""Comprehensive test suite for Task 7: Full 20 Custom Field Mapping & Sync."""

import json
import logging
import sys
import xmlrpc.client

_logger = logging.getLogger(__name__)

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")


def run_tests():
    print("=" * 70)
    print("STARTING FULL TASK 7 CONTACT SYNC TEST SUITE (ALL 20 FIELDS)")
    print("=" * 70)

    url1 = "http://127.0.0.1:8070"
    url2 = "http://127.0.0.1:8071"
    db1 = "odoo_01"
    db2 = "odoo_02"
    login = "tranthien442005@gmail.com"
    pwd = "123456"

    c1 = xmlrpc.client.ServerProxy(f"{url1}/xmlrpc/2/common")
    o1 = xmlrpc.client.ServerProxy(f"{url1}/xmlrpc/2/object")
    u1 = c1.authenticate(db1, login, pwd, {})

    c2 = xmlrpc.client.ServerProxy(f"{url2}/xmlrpc/2/common")
    o2 = xmlrpc.client.ServerProxy(f"{url2}/xmlrpc/2/object")
    u2 = c2.authenticate(db2, login, pwd, {})

    assert u1, f"Failed to authenticate on Odoo 1 ({db1})"
    assert u2, f"Failed to authenticate on Odoo 2 ({db2})"
    print("[PASS] XML-RPC authentication on both Odoo 1 and Odoo 2")

    # Define test data for all 20 custom fields
    full_20_data = {
        "x_firstname": "Thien",
        "x_lastname": "Tran",
        "x_mobilephone": "0901234567",
        "x_jobtitle": "Technical Lead",
        "x_website": "https://saigontrade.vn",
        "x_salutation": "Mr.",
        "x_country": "Vietnam",
        "x_getfly_id": "GF-998877",
        "x_notes": "Note Task 7:\nLine 1: Full 20 fields sync test.\nLine 2: Verified persistence.",
        "x_product_category": "Odoo ERP Cloud",
        "x_product_details": "Details: Customization of CRM, Contact Sync, and LMS addons.",
        "x_fb_industry": "Information Technology",
        "x_url_zalo_group": "https://zalo.me/g/sgt123456",
        "x_url_whatsapp_group": "https://chat.whatsapp.com/sgt789012",
        "x_url_fb_profile": "https://facebook.com/tranthien.sgt",
        "x_type_contact": "Enterprise Partner",
        "BD": "Saigon Expo 2026",
        "x_event": "Vietnam Tech Expo",
        "x_event_location": "SECC District 7 HCMC",
        "x_email_report": "report@saigontrade.vn",
    }

    test_phone = "+84 98 888 77 66"
    test_email = "test.lead20@saigontrade.vn"
    lead_name = "Lead Full 20 Fields Task 7"
    contact_name = "Tran Ngoc An Thien"

    # Clean up old records with this test phone
    old_leads = o1.execute_kw(db1, u1, pwd, "crm.lead", "search", [[("phone", "=", test_phone)]])
    if old_leads:
        o1.execute_kw(db1, u1, pwd, "crm.lead", "unlink", [old_leads])
    old_p1 = o1.execute_kw(db1, u1, pwd, "res.partner", "search", [[("phone", "=", test_phone)]])
    if old_p1:
        o1.execute_kw(db1, u1, pwd, "res.partner", "unlink", [old_p1])
    old_p2 = o2.execute_kw(db2, u2, pwd, "res.partner", "search", [[("phone", "=", test_phone)]])
    if old_p2:
        o2.execute_kw(db2, u2, pwd, "res.partner", "unlink", [old_p2])

    # 1. Create Lead with ALL 20 custom fields
    lead_vals = {
        "name": lead_name,
        "contact_name": contact_name,
        "phone": test_phone,
        "email_from": test_email,
        "mobile": "0988887766",
    }
    lead_vals.update(full_20_data)

    lead_id = o1.execute_kw(db1, u1, pwd, "crm.lead", "create", [lead_vals])
    print(f"\n--- TEST 1: Created Lead ID {lead_id} with ALL 20 custom fields ---")

    # 2. Trigger Action: Tạo Contact Odoo 1 & Odoo 2
    res_sync = o1.execute_kw(
        db1, u1, pwd, "crm.lead", "action_create_contact_odoo1_odoo2", [[lead_id]]
    )
    print("Action Result:", res_sync)
    assert res_sync.get("params", {}).get("type") == "success"

    # 3. Read Lead status
    lead_status = o1.execute_kw(
        db1, u1, pwd, "crm.lead", "search_read", [[("id", "=", lead_id)]],
        {"fields": ["remote_sync_state", "remote_partner_id"]}
    )[0]
    print(f"Lead Sync State: {lead_status['remote_sync_state']}, Remote Partner ID: {lead_status['remote_partner_id']}")
    assert lead_status["remote_sync_state"] == "success"
    remote_partner_id = lead_status["remote_partner_id"]
    assert remote_partner_id > 0

    # 4. Verify all 20 target fields on Odoo 2 Contact
    target_field_names = [
        "name", "phone", "email",
        "x_custome_fields_firstname",
        "x_custome_fields_lastname",
        "x_custome_fields_mobilephone",
        "x_custome_fields_jobtitle",
        "x_website",
        "x_custome_fields_salutation",
        "x_custome_fields_sgt_country",
        "x_id",
        "x_custome_fields_notes",
        "x_custome_fields_product_category",
        "x_custome_fields_product_details",
        "x_custome_fields_fb_industry",
        "x_custome_fields_url_zalo_group",
        "x_custome_fields_url_whatsapp_group",
        "x_custome_fields_url_fb_profile",
        "x_custome_fields_type_contact",
        "x_expo",
        "x_custome_fields_event",
        "x_custome_fields_event_location",
        "x_custome_fields_email_report",
    ]

    p2 = o2.execute_kw(
        db2, u2, pwd, "res.partner", "search_read",
        [[("id", "=", remote_partner_id)]],
        {"fields": target_field_names}
    )[0]

    print("\n--- ODOO 2 CONTACT VERIFICATION (ALL 20 FIELDS) ---")
    mapping_expectations = [
        ("x_firstname", "x_custome_fields_firstname"),
        ("x_lastname", "x_custome_fields_lastname"),
        ("x_mobilephone", "x_custome_fields_mobilephone"),
        ("x_jobtitle", "x_custome_fields_jobtitle"),
        ("x_website", "x_website"),
        ("x_salutation", "x_custome_fields_salutation"),
        ("x_country", "x_custome_fields_sgt_country"),
        ("x_getfly_id", "x_id"),
        ("x_notes", "x_custome_fields_notes"),
        ("x_product_category", "x_custome_fields_product_category"),
        ("x_product_details", "x_custome_fields_product_details"),
        ("x_fb_industry", "x_custome_fields_fb_industry"),
        ("x_url_zalo_group", "x_custome_fields_url_zalo_group"),
        ("x_url_whatsapp_group", "x_custome_fields_url_whatsapp_group"),
        ("x_url_fb_profile", "x_custome_fields_url_fb_profile"),
        ("x_type_contact", "x_custome_fields_type_contact"),
        ("BD", "x_expo"),
        ("x_event", "x_custome_fields_event"),
        ("x_event_location", "x_custome_fields_event_location"),
        ("x_email_report", "x_custome_fields_email_report"),
    ]

    for src, tgt in mapping_expectations:
        src_val = full_20_data[src]
        tgt_val = p2.get(tgt)
        print(f"  [OK] {src} -> {tgt}: {repr(tgt_val)}")
        assert tgt_val == src_val, f"Mismatch for {tgt}: expected {repr(src_val)}, got {repr(tgt_val)}"

    print("\n[PASS] All 20 custom fields synchronized with exact matching values!")

    # 5. TEST UPDATE: Modify values and verify same Contact ID is updated
    print(f"\n--- TEST 2: Update fields with same phone {test_phone} ---")
    updated_vals = {
        "x_firstname": "Thien_Updated",
        "x_jobtitle": "CTO & Co-founder",
        "BD": "Hanoi Expo 2026",
        "x_notes": "Updated notes: Contact re-sync successful.",
    }
    o1.execute_kw(db1, u1, pwd, "crm.lead", "write", [[lead_id], updated_vals])
    res_update = o1.execute_kw(
        db1, u1, pwd, "crm.lead", "action_create_contact_odoo1_odoo2", [[lead_id]]
    )
    assert res_update.get("params", {}).get("type") == "success"

    lead_after = o1.execute_kw(
        db1, u1, pwd, "crm.lead", "search_read", [[("id", "=", lead_id)]],
        {"fields": ["remote_partner_id"]}
    )[0]
    assert lead_after["remote_partner_id"] == remote_partner_id, "Contact ID must be preserved!"

    p2_after = o2.execute_kw(
        db2, u2, pwd, "res.partner", "search_read",
        [[("id", "=", remote_partner_id)]],
        {"fields": ["x_custome_fields_firstname", "x_custome_fields_jobtitle", "x_expo", "x_custome_fields_notes"]}
    )[0]
    assert p2_after["x_custome_fields_firstname"] == "Thien_Updated"
    assert p2_after["x_custome_fields_jobtitle"] == "CTO & Co-founder"
    assert p2_after["x_expo"] == "Hanoi Expo 2026"
    assert p2_after["x_custome_fields_notes"] == "Updated notes: Contact re-sync successful."
    print("[PASS] Update with same phone preserved Contact ID and updated all target fields!")

    print("\n" + "=" * 70)
    print("ALL TESTS PASSED: COMPLETE 20-FIELD MAPPING VERIFIED SUCCESSFULLY!")
    print("=" * 70)


if __name__ == "__main__":
    run_tests()

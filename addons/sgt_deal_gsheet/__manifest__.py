# -*- coding: utf-8 -*-
{
    "name": "SGT Deal Google Sheet Logger",
    "version": "19.0.1.0.0",
    "category": "CRM",
    "summary": "Log Odoo Deals to Google Sheet for monitoring with Queue & Retry (Task 13)",
    "description": """
SGT Deal Google Sheet Logger (Task 13)
======================================
Features:
- Automatically logs Deals to Google Sheet when created from Bulk Deal Wizard.
- Supports 11 required monitoring fields:
  1. Deal ID (NL-prefixed ID)
  2. Deal Name
  3. Contact
  4. Phone
  5. Email
  6. Amount
  7. Salesperson
  8. Event
  9. Event Location
  10. Created Date
  11. Sync Odoo 2 Status
- Failure Isolation: Google Sheet API or network errors will NEVER rollback Deal creation.
- Asynchronous Queue & Auto-Retry mechanism via Cron job.
- Manual sync & retry buttons on Deal form and Queue view.
- Flexible modes: Mock / Simulator (Local), Google Apps Script Webhook, and Google Sheets REST API v4.
    """,
    "author": "SaigonTrade / Antigravity",
    "website": "https://saigontrade.example.com",
    "license": "LGPL-3",
    "depends": [
        "crm",
        "sgt_bulk_contact_deal",
        "sgt_deal_sync",
    ],
    "data": [
        "security/ir.model.access.csv",
        "data/ir_config_parameter.xml",
        "data/ir_cron.xml",
        "views/res_config_settings_views.xml",
        "views/crm_lead_views.xml",
        "views/gsheet_queue_views.xml",
        "views/gsheet_log_views.xml",
    ],
    "installable": True,
    "application": False,
    "auto_install": False,
}

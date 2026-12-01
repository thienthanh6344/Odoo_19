# -*- coding: utf-8 -*-
{
    "name": "SGT Google Sheet CRM Queue Importer",
    "version": "19.0.1.0.0",
    "category": "CRM",
    "summary": "Import CRM Deals from Google Sheet Queue with State Transitions & Idempotency (Task 14)",
    "description": """
SGT Google Sheet CRM Queue Importer (Task 14)
=============================================
Features:
- Uses Google Sheet as an ingestion queue for Odoo CRM Deals.
- Mandatory State Transitions: NEW -> PROCESSING -> DONE or ERROR.
- Idempotency & Concurrency Lock: Never processes the same row twice.
- Automatic partner matching/creation by phone or email.
- Auto-syncs imported Deals to Odoo 2 (via Task 10 integration).
- Configurable retry mechanism with retry_count and error details logging.
- Cron job for background automatic queue polling and manual 'Import Now' action.
- Flexible modes: Mock / Local Simulator, Google Apps Script Webhook, and Google Sheets API v4.
    """,
    "author": "SaigonTrade / Antigravity",
    "website": "https://saigontrade.example.com",
    "license": "LGPL-3",
    "depends": [
        "crm",
        "sgt_deal_sync",
        "sgt_bulk_contact_deal",
    ],
    "data": [
        "security/ir.model.access.csv",
        "data/ir_config_parameter.xml",
        "data/ir_cron.xml",
        "views/res_config_settings_views.xml",
        "views/crm_lead_views.xml",
        "views/gsheet_import_job_views.xml",
    ],
    "installable": True,
    "application": False,
    "auto_install": False,
}

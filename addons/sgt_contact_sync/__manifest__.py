# -*- coding: utf-8 -*-
{
    "name": "SGT Contact Sync",
    "summary": "Create and synchronize lead contacts between Odoo 1 and Odoo 2, HubSpot Bidirectional Contact & Deal Sync (Task 16, 17, 18)",
    "version": "19.0.2.0.0",
    "category": "CRM",
    "author": "SGT",
    "license": "LGPL-3",
    "depends": ["crm", "sgt_hubspot_contact"],
    "data": [
        "security/ir.model.access.csv",
        "data/ir_sequence_data.xml",
        "data/ir_cron.xml",
        "views/sgt_remote_odoo_views.xml",
        "views/crm_lead_views.xml",
        "views/res_partner_views.xml",
        "views/hubspot_conflict_views.xml",
        "wizard/hubspot_sync_wizard_views.xml",
        "views/hubspot_sync_views.xml",
    ],
    "application": False,
    "installable": True,
}

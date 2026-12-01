{
    "name": "SGT Deal Sync Odoo 1 -> Odoo 2",
    "summary": "Tạo Deal đồng thời trên Odoo 1 và Odoo 2 với mã x_deal_id=NL{id}, retry sync và cron queue",
    "version": "19.0.1.0.0",
    "category": "CRM",
    "author": "SGT",
    "license": "LGPL-3",
    "depends": ["crm", "sgt_contact_sync"],
    "data": [
        "security/ir.model.access.csv",
        "data/ir_cron.xml",
        "data/server_action.xml",
        "views/crm_lead_views.xml",
        "views/deal_sync_log_views.xml",
    ],
    "installable": True,
    "application": False,
}

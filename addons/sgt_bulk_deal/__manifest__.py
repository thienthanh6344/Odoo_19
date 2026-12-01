{
    "name": "SGT Bulk Deal from Contacts",
    "summary": "Create CRM opportunities for selected Contacts",
    "version": "19.0.1.0.0",
    "category": "CRM",
    "author": "Saigon Trade",
    "license": "LGPL-3",
    "depends": ["base", "contacts", "crm"],
    "data": [
        "security/ir.model.access.csv",
        "wizard/bulk_deal_wizard_views.xml",
        "data/server_action.xml",
    ],
    "installable": True,
    "application": False,
}

{
    "name": "SGT Bulk Deals from Contacts",
    "summary": "Create one CRM Deal per selected Contact",
    "version": "19.0.1.0.0",
    "category": "CRM",
    "author": "SGT",
    "license": "LGPL-3",
    "depends": ["crm"],
    "data": [
        "data/utm_source.xml",
        "security/ir.model.access.csv",
        "views/crm_lead_views.xml",
        "views/bulk_deal_wizard_views.xml",
    ],
    "installable": True,
    "application": False,
}

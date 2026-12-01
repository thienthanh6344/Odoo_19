# -*- coding: utf-8 -*-
{
    "name": "SGT CRM Sales Analytics Dashboard",
    "summary": "OWL CRM Sales Dashboard with Real-time ORM Analytics, KPIs, Charts & Export (Task 21)",
    "version": "19.0.1.0.0",
    "category": "Sales/CRM",
    "author": "SGT",
    "license": "LGPL-3",
    "depends": [
        "base",
        "crm",
        "utm",
        "web",
        "sgt_bulk_contact_deal",
    ],
    "data": [
        "security/ir.model.access.csv",
        "views/crm_analytics_menu_views.xml",
        "views/report_crm_sales_dashboard.xml",
    ],
    "assets": {
        "web.assets_backend": [
            ("include", "web.chartjs_lib"),
            "sgt_crm_analytics/static/src/css/crm_sales_dashboard.css",
            "sgt_crm_analytics/static/src/js/crm_sales_dashboard.js",
            "sgt_crm_analytics/static/src/xml/crm_sales_dashboard.xml",
        ],
    },
    "post_init_hook": "post_init_hook",
    "application": True,
    "installable": True,
    "auto_install": False,
}

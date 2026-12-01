# -*- coding: utf-8 -*-
{
    "name": "SGT Lead Source Tracking",
    "version": "19.0.1.0.0",
    "category": "Sales/CRM",
    "summary": "Multi-Channel Lead Source Tracking, Campaign ROI, CAC Analytics & OWL Manager Dashboard (Task 27)",
    "description": """
SGT Lead Source Tracking
========================
Enterprise Marketing Attribution & Multi-Channel Lead Performance Addon for SaigonTrade:
- Track customer acquisition across Facebook, TikTok, Website, Event, HubSpot, Referral, and custom channels.
- Full UTM integration (utm.source, utm.campaign, utm.medium) without modifying standard workflows.
- Marketing Campaign budgeting with Campaign Cost, CAC (Customer Acquisition Cost), and ROI analytics.
- Strict cost aggregation: Campaign cost is counted once per campaign, avoiding duplicate accumulation.
- Non-breaking CRM Lead extension: computes Won status, revenue attribution, conversion rate with zero performance degradation.
- Interactive OWL Manager Dashboard with real-time Chart.js visualizations (6 analytical charts & KPI cards).
- Comprehensive Filtering: Date From/To, Lead Source, Campaign, Salesperson, and Sales Team with instant reactive updates.
- Multidimensional Pivot and Graph reports for in-depth source and campaign analysis.
- Multi-language support (English and Tiếng Việt).
- Enterprise role-based security: Sales User (view own) and Sales Manager (full control).
    """,
    "author": "SaigonTrade / Antigravity Team",
    "license": "LGPL-3",
    "depends": [
        "base",
        "crm",
        "sale_crm",
        "utm",
        "web",
    ],
    "data": [
        "security/security.xml",
        "security/ir.model.access.csv",
        "data/demo_data.xml",
        "data/cron.xml",
        "views/lead_source_views.xml",
        "views/marketing_campaign_views.xml",
        "views/crm_lead_views.xml",
        "views/alert_views.xml",
        "views/goal_views.xml",
        "views/lead_source_report_views.xml",
        "views/dashboard_views.xml",
        "views/menu_views.xml",
        "report/lead_source_report.xml",
    ],
    "demo": [
        "demo/demo_data.xml",
    ],
    "assets": {
        "web.assets_backend": [
            ("include", "web.chartjs_lib"),
            "sgt_lead_source_tracking/static/src/css/lead_source_dashboard.css",
            "sgt_lead_source_tracking/static/src/js/lead_source_dashboard.js",
            "sgt_lead_source_tracking/static/src/xml/lead_source_dashboard.xml",
        ],
    },
    "application": True,
    "installable": True,
    "auto_install": False,
}

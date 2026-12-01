# -*- coding: utf-8 -*-
{
    "name": "SGT Sales KPI",
    "version": "19.0.1.0.0",
    "category": "Sales/CRM",
    "summary": "Monthly Sales KPI Management, Target vs Actual Tracking, Forecast, Ranking & OWL Dashboard (Task 25)",
    "description": """
SGT Sales KPI Addon
===================
Enterprise Sales Performance & KPI Management Addon for SaigonTrade:
- Monthly Sales Target configuration by Salesperson and Month.
- Automatic computation of Actual Revenue from confirmed Sales Orders.
- Automatic computation of Won Deals and Conversion Rate from CRM Opportunities.
- Revenue Achievement & Deal Achievement tracking.
- Dynamic Month-End Revenue Forecasting based on calendar elapsed days.
- Real-time Salesperson Performance Ranking.
- Intelligent Status evaluation: Achieved, On Track, Warning, Failed, Draft.
- Comprehensive Views: List (with color-coded badges), Form, Pivot analysis, and Search/Filters.
- Executive OWL Sales KPI Dashboard with Chart.js Target vs Actual comparisons, KPI summary cards, Ranking leaderboard, and Performance alerts.
- Enterprise Security: Role-based access control with Sales User and Sales Manager groups and row-level record rules.
- Automated tests and authentic demo data.
    """,
    "author": "SaigonTrade / Antigravity Team",
    "license": "LGPL-3",
    "depends": [
        "base",
        "crm",
        "sale",
        "sale_management",
        "web",
    ],
    "data": [
        "security/sgt_sales_kpi_security.xml",
        "security/ir.model.access.csv",
        "views/sgt_sales_kpi_views.xml",
        "views/sgt_sales_kpi_menus.xml",
    ],
    "demo": [
        "data/demo_data.xml",
    ],
    "assets": {
        "web.assets_backend": [
            ("include", "web.chartjs_lib"),
            "sgt_sales_kpi/static/src/css/sales_kpi_dashboard.css",
            "sgt_sales_kpi/static/src/js/sales_kpi_dashboard.js",
            "sgt_sales_kpi/static/src/xml/sales_kpi_dashboard.xml",
        ],
    },
    "application": True,
    "installable": True,
    "auto_install": False,
}

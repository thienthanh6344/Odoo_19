# -*- coding: utf-8 -*-
{
    "name": "SGT Lead Scoring",
    "version": "19.0.1.0.0",
    "category": "Sales/CRM",
    "summary": "Automated Lead Scoring, Hot/Warm/Cold Classification, Rules Engine, Score Breakdown, History & Analytics Dashboard (Task 57)",
    "description": """
SGT Lead Scoring Addon
======================
Enterprise Automated Lead Scoring Engine for SaigonTrade Odoo CRM:
- Automatic rule-based scoring for CRM Leads & Opportunities.
- Evaluates Source, Country, Industry, Interest Level, Activity Count, and Customer Interactions.
- Categorization into Hot (70+), Warm (40-69), and Cold (0-39).
- Configurable Scoring Rules engine with multiple operators.
- Dynamic Score Breakdown for explainability on Lead forms.
- Score History tracking with delta changes, reasons, timestamps, and authors.
- Automatic recalculation on record changes and safe hooks on mail activities.
- Manual recalculation button on Lead forms and batch recalculation for managers.
- Executive OWL Lead Scoring Analytics Dashboard with Chart.js distribution, breakdown charts, and KPIs.
- Machine-Learning-Ready CSV Dataset export wizard for training predictive models.
- Role-based security for Users and Managers.
- 100% independent addon with zero breaking changes to existing CRM modules.
    """,
    "author": "SaigonTrade / Antigravity Team",
    "license": "LGPL-3",
    "depends": [
        "base",
        "crm",
        "mail",
        "web",
    ],
    "data": [
        "security/security.xml",
        "security/ir.model.access.csv",
        "data/default_scoring_rules.xml",
        "wizard/lead_score_export_views.xml",
        "wizard/lead_recalculate_wizard_views.xml",
        "views/scoring_rule_views.xml",
        "views/score_history_views.xml",
        "views/res_config_settings_views.xml",
        "views/crm_lead_views.xml",
        "views/dashboard_views.xml",
        "views/menu_views.xml",
    ],
    "demo": [
        "data/demo_leads_data.xml",
    ],
    "assets": {
        "web.assets_backend": [
            ("include", "web.chartjs_lib"),
            "sgt_lead_scoring/static/src/css/lead_scoring_dashboard.css",
            "sgt_lead_scoring/static/src/js/lead_scoring_dashboard.js",
            "sgt_lead_scoring/static/src/xml/lead_scoring_dashboard.xml",
        ],
    },
    "application": True,
    "installable": True,
}

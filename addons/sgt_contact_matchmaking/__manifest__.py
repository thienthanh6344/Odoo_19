# -*- coding: utf-8 -*-
{
    "name": "SGT Contact Match Making",
    "summary": "Compare two contacts, calculate explainable match scores, identify similarities/differences, and track evaluation history (Task 19 & Task 20)",
    "version": "19.0.1.0.3",
    "category": "Sales/CRM",
    "author": "SGT",
    "license": "LGPL-3",
    "depends": ["base", "contacts", "crm"],
    "data": [
        "security/security.xml",
        "security/ir.model.access.csv",
        "data/ir_sequence_data.xml",
        "data/demo_data.xml",
        "data/demo_data_task20.xml",
        "views/contact_match_wizard_views.xml",
        "views/contact_match_views.xml",
        "views/matchmaking_recommendation_views.xml",
        "views/res_partner_views.xml",
        "views/menu_views.xml",
    ],
    "assets": {
        "web.assets_backend": [
            "sgt_contact_matchmaking/static/src/css/contact_match.css",
        ],
    },
    "application": True,
    "installable": True,
    "auto_install": False,
}

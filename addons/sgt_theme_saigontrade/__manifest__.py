# -*- coding: utf-8 -*-
{
    "name": "SGT Theme Saigon Trade",
    "summary": "Saigon Trade Enterprise Theme & Brand Identity (Top Red Navbar, Language Switcher, Official Vector Logo, Enterprise Login, Business Dashboard & Integration Center)",
    "version": "19.0.1.1.0",
    "category": "Themes/Backend",
    "author": "SGT",
    "license": "LGPL-3",
    "depends": ["web", "crm"],
    "data": [
        "views/login_templates.xml",
        "views/saigontrade_dashboard_views.xml",
    ],
    "assets": {
        "web.assets_backend": [
            "sgt_theme_saigontrade/static/src/css/crm_modern_ui.css",
            "sgt_theme_saigontrade/static/src/css/saigontrade_dashboard.css",
            "sgt_theme_saigontrade/static/src/css/saigontrade_lang_switcher.css",
            "sgt_theme_saigontrade/static/src/js/saigontrade_lang_switcher.js",
            "sgt_theme_saigontrade/static/src/xml/saigontrade_lang_switcher.xml",
            "sgt_theme_saigontrade/static/src/js/saigontrade_dashboard.js",
            "sgt_theme_saigontrade/static/src/xml/saigontrade_dashboard.xml",
            "sgt_theme_saigontrade/static/src/js/saigontrade_integration.js",
            "sgt_theme_saigontrade/static/src/xml/saigontrade_integration.xml",
        ],
    },
    "post_init_hook": "post_init_hook",
    "application": False,
    "installable": True,
    "auto_install": False,
}

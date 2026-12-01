# -*- coding: utf-8 -*-
{
    'name': 'SGT HRM CV Scanner',
    'version': '19.0.2.0.0',
    'category': 'Human Resources',
    'summary': 'Multi-source Gemini document scanner for SGT HRM and Employees',
    'description': """
Scan CV, employee information forms, personal history, CCCD and other HR documents.
Gemini combines multiple sources using source-specific authority rules, returns structured
field values/evidence/conflicts, and imports the merged result into SGT HRM.
The prompt, model, API keys, field whitelist and merge behavior are configurable in Odoo.
    """,
    'author': 'SaigonTrade',
    'depends': ['base', 'mail', 'sgt_hrm', 'sgt_hr_employee_profile'],
    'data': [
        'security/ir.model.access.csv',
        'views/hrm_cv_scan_views.xml',
        'views/hrm_cv_scan_search_panel.xml',
        'views/res_config_settings_views.xml',
        'views/hrm_menu.xml',
    ],
    'external_dependencies': {
        'python': ['requests'],
    },
    'installable': True,
    'application': True,
    'auto_install': False,
    'license': 'LGPL-3',
}

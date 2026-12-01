# -*- coding: utf-8 -*-
{
    'name': 'SGT HubSpot Contact Integration',
    'version': '19.0.1.0.0',
    'category': 'Sales/CRM',
    'summary': 'Adds HubSpot Contact ID to res.partner and form view for Task 16 sync',
    'description': """
Task 16: HubSpot Contact to Odoo Contact Integration
====================================================
- Extends res.partner with x_hubspot_contact_id (indexed, unique constraint in Python)
- Inherits base.view_partner_form to display HubSpot Contact ID on Partner form view
    """,
    'author': 'SaigonTrade',
    'website': 'https://saigontrade.vn',
    'license': 'LGPL-3',
    'depends': ['base'],
    'data': [
        'views/res_partner_views.xml',
    ],
    'installable': True,
    'application': False,
    'auto_install': False,
}

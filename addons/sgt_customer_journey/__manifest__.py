# -*- coding: utf-8 -*-
{
    'name': 'SGT Customer Journey Tracking',
    'version': '19.0.1.0.0',
    'category': 'Sales/CRM',
    'summary': 'Track, visualize, and optimize customer journeys from Lead to Repeat Purchase with Bottleneck analytics.',
    'description': """
SGT Customer Journey Tracking (Task 28)
=======================================
Ghi lại toàn diện hành trình khách hàng từ:
Lead -> Contact -> Deal -> Sale -> Invoice -> Repeat Purchase

Key Features:
-------------
* Tự động ghi nhận các milestone quan trọng (Lead Created, Converted, Deal Won, Sale Confirmed, Invoice Created, Paid, Repeat Purchase).
* Nhận diện và đánh số lần mua hàng (Purchase #1, #2, #3...) và phân loại Repeat Purchase.
* Cơ chế chống trùng lặp sự kiện (Anti-Duplication) với logical key (customer_id, event_type, record_model, record_id).
* Tính toán thời lượng chuyển đổi giữa các bước (Duration in Days).
* Tự động phát hiện Bottleneck (điểm nghẽn) trong hành trình khách hàng và đưa ra cảnh báo.
* Tích hợp sâu vào Contact (res.partner): Smart Button, Tab Customer Journey, Timeline Feed.
* Dashboard phân tích trực quan xây dựng trên OWL 2 & Chart.js với Funnel, KPI Cards, Duration Bar Chart, Repeat Purchase Doughnut, Salesperson Velocity, và Scorecard Table.
* Hoàn toàn độc lập, an toàn, không sửa đổi core Odoo hay logic của Task 23-27.
    """,
    'author': 'Smart Green Tech (SGT)',
    'website': 'https://smartgreentech.example.com',
    'license': 'LGPL-3',
    'depends': [
        'base',
        'crm',
        'sale_management',
        'account',
        'utm',
    ],
    'data': [
        'security/security.xml',
        'security/ir.model.access.csv',
        'views/customer_journey_views.xml',
        'views/res_partner_views.xml',
        'views/dashboard_views.xml',
        'views/menu_views.xml',
    ],
    'demo': [
        'demo/demo_data.xml',
    ],
    'assets': {
        'web.assets_backend': [
            'sgt_customer_journey/static/src/css/customer_journey_dashboard.css',
            'sgt_customer_journey/static/src/js/customer_journey_dashboard.js',
            'sgt_customer_journey/static/src/xml/customer_journey_dashboard.xml',
        ],
    },
    'installable': True,
    'application': True,
    'auto_install': False,
}

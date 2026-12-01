# -*- coding: utf-8 -*-
{
    'name': 'SGT Sales Pipeline Aging Report',
    'version': '19.0.1.0.0',
    'category': 'Sales/CRM',
    'summary': 'Track deal duration per stage, aging days, SLA thresholds, and automated manager escalations.',
    'description': """
SGT Sales Pipeline Aging Report (Task 29)
=========================================
Phát hiện Deal nằm quá lâu tại một stage (Pipeline Stagnation & Aging Detection).

Các tính năng chính:
--------------------
* Lưu thời điểm vào stage (entered_stage_date).
* Tính toán thời gian lưu chuyển (age_days) theo thời gian thực.
* Ghi lại lịch sử chuyển stage chi tiết (Stage Transition History Log).
* Thiết lập thời gian tối đa cho phép (SLA max_days) và ngưỡng cảnh báo cận hạn (warning_days) trên từng Stage.
* Tô màu cảnh báo Deal quá hạn (Overdue/Stagnant) và cận hạn (At Risk) trên Kanban, Form, List view.
* Báo cáo phân tích chuyên sâu (Pivot, Graph, List view) theo Stage, Salesperson, Sales Team, Aging Bracket.
* Tự động gửi Email và sinh Activity nhắc nhở cấp cao cho Sales Manager khi Deal quá hạn (Scheduled Action).
* Dashboard phân tích tuổi thọ cơ hội tương tác xây dựng trên OWL 2 & Chart.js với KPI Cards, biểu đồ phân bổ và bảng xử lý deal khẩn cấp.
* Hoàn toàn độc lập, an toàn, không sửa đổi core Odoo hay logic của Task 23-28.
    """,
    'author': 'Smart Green Tech (SGT)',
    'website': 'https://smartgreentech.example.com',
    'license': 'LGPL-3',
    'depends': [
        'base',
        'crm',
        'mail',
    ],
    'data': [
        'security/security.xml',
        'security/ir.model.access.csv',
        'data/mail_template_data.xml',
        'data/cron_data.xml',
        'views/crm_stage_views.xml',
        'views/crm_lead_views.xml',
        'views/stage_history_views.xml',
        'views/aging_report_views.xml',
        'views/dashboard_views.xml',
        'views/menu_views.xml',
    ],
    'demo': [
        'demo/demo_data.xml',
    ],
    'assets': {
        'web.assets_backend': [
            'sgt_pipeline_aging/static/src/css/pipeline_aging_dashboard.css',
            'sgt_pipeline_aging/static/src/js/pipeline_aging_dashboard.js',
            'sgt_pipeline_aging/static/src/xml/pipeline_aging_dashboard.xml',
        ],
    },
    'installable': True,
    'application': True,
    'auto_install': False,
}

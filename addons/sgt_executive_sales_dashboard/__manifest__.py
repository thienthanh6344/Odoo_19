# -*- coding: utf-8 -*-
{
    'name': 'SaigonTrade Executive Sales Dashboard (OWL)',
    'version': '19.0.1.0.0',
    'category': 'Sales/CRM',
    'summary': 'Executive Sales Dashboard dành cho quản lý kinh doanh theo dõi toàn bộ hiệu suất Sales (Task 34)',
    'description': """
Task 34: Executive Sales Dashboard (OWL)
========================================
Dashboard toàn diện dành cho Quản lý Kinh doanh theo dõi và điều hành hiệu suất Sales:
- **KPI Cards**: Doanh thu thực tế, Giá trị Pipeline mở, Won Deals, Lost Deals, Giá trị đơn TB, Tỷ lệ chuyển đổi %.
- **Bộ lọc đa chiều (Multi-dimensional Filters)**: Thời gian (Hôm nay, Tuần này, Tháng này, Tháng trước, Quý này, Năm nay, Custom), Đội ngũ (Sales Team), Nguồn (UTM Source), Nhân viên (Salesperson).
- **Biểu đồ trực quan (Chart.js)**:
  * Xu hướng doanh số (Revenue Trend: Bar doanh số + Line Deal Won).
  * Phễu bán hàng (Pipeline Funnel: Số lượng và giá trị qua từng Stage).
  * Bảng xếp hạng Top Salesperson (Doanh số, số deal, tỷ lệ chốt).
  * Cơ cấu nguồn khách hàng (Source Breakdown Doughnut chart).
- **Yêu cầu nâng cao (Advanced Drill-down)**:
  * Nhấp vào bất kỳ KPI card nào để mở danh sách bản ghi Odoo tương ứng với bộ lọc.
  * Nhấp vào nhân viên trong bảng xếp hạng để drill-down vào đơn hàng/cơ hội của nhân viên đó.
  * Nhấp vào Stage trong Phễu để mở danh sách cơ hội ở Stage đó.
  * Nhấp vào Nguồn để lọc danh sách cơ hội theo nguồn.
  * Nhấp vào dòng đơn hàng/deal để mở trực tiếp form chi tiết bản ghi.
    """,
    'author': 'SaigonTrade Solutions / Tran Thien',
    'website': 'https://saigontrade.vn',
    'depends': [
        'base',
        'crm',
        'sale',
        'account',
        'utm',
        'web',
    ],
    'data': [
        'security/security.xml',
        'security/ir.model.access.csv',
        'views/sales_dashboard_views.xml',
    ],
    'assets': {
        'web.assets_backend': [
            ('include', 'web.chartjs_lib'),
            'sgt_executive_sales_dashboard/static/src/css/sales_dashboard.css',
            'sgt_executive_sales_dashboard/static/src/sales_dashboard.js',
            'sgt_executive_sales_dashboard/static/src/sales_dashboard.xml',
        ],
    },
    'application': True,
    'installable': True,
    'auto_install': False,
    'license': 'LGPL-3',
}

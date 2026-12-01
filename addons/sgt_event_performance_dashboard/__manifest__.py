# -*- coding: utf-8 -*-
{
    'name': 'SaigonTrade Event / Expo Performance Dashboard (OWL)',
    'version': '19.0.1.0.0',
    'category': 'Sales/CRM',
    'summary': 'Đo lường và so sánh hiệu quả các sự kiện, hội chợ triển lãm SaigonTrade (Task 35)',
    'description': """
Task 35: Event/Expo Performance Dashboard
==========================================
Đo lường và phân tích toàn diện hiệu quả các hội chợ, triển lãm và sự kiện thương mại:
- Quản lý danh mục sự kiện (Sgt Event): Địa điểm, thời gian, chi phí đầu tư thực tế, ngân sách.
- Dashboard theo dõi riêng từng Event hoặc tổng hợp toàn bộ Events.
- Bảng & Biểu đồ so sánh hiệu quả giữa các Event (Số Lead, Won Deals, Doanh thu, Chi phí, ROI, Tỷ lệ chuyển đổi).
- Bộ lọc đa chiều: Event, Salesperson, Quốc gia (Country), Thời gian.
- Phân tích cơ cấu khách hàng theo quốc gia & Phễu chuyển đổi (Funnel Stage Breakdown).
- Yêu cầu nâng cao: Tính toán Chi phí sự kiện, Lợi nhuận ròng, Chỉ số ROI (Return on Investment) và CPL (Cost per Lead).
- Drill-down từ mọi KPI, bảng so sánh, biểu đồ vào danh sách bản ghi Odoo thực tế.
    """,
    'author': 'SaigonTrade Solutions / Tran Thien',
    'website': 'https://saigontrade.vn',
    'depends': [
        'base',
        'crm',
        'sale',
        'utm',
        'web',
    ],
    'data': [
        'security/security.xml',
        'security/ir.model.access.csv',
        'data/demo_data.xml',
        'views/event_views.xml',
        'views/event_dashboard_views.xml',
    ],
    'assets': {
        'web.assets_backend': [
            'sgt_event_performance_dashboard/static/src/css/event_dashboard.css',
            'sgt_event_performance_dashboard/static/src/event_performance_dashboard.js',
            'sgt_event_performance_dashboard/static/src/event_performance_dashboard.xml',
        ],
    },
    'application': True,
    'installable': True,
    'auto_install': False,
    'license': 'LGPL-3',
}

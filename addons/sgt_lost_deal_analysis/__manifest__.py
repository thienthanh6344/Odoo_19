# -*- coding: utf-8 -*-
{
    'name': 'SGT Lost Deal Analysis & AI Insights',
    'version': '19.0.1.0.0',
    'category': 'Sales/CRM',
    'summary': 'Mandatory lost reasons, competitor tracking, AI keyword root-cause categorization, and interactive analytics dashboard.',
    'description': """
SGT Lost Deal Analysis & AI Insights (Task 30)
==============================================
Phân tích nguyên nhân Deal Lost để cải thiện tỷ lệ thắng (Win Rate Optimization & Root-Cause Intelligence).

Các tính năng chính:
--------------------
* Bắt buộc chọn Lý do thất bại (Lost Reason) khi đánh dấu Deal là Lost (Enforce Validation).
* Quản lý Đối thủ cạnh tranh (Competitors) trực tiếp tham gia tranh chấp Deal.
* Tích hợp công cụ phân tích từ khóa AI (AI/Keyword Root-Cause Categorization):
  - Tự động nhận diện nhóm nguyên nhân: Giá cả (Pricing), Tính năng (Product Fit), Đối thủ (Competitor), Dịch vụ (Service), Thời điểm (Timing), Thẩm quyền (Authority).
  - Tự động trích xuất các từ khóa phàn nàn chính từ khách hàng.
  - Phân tích sắc thái phản hồi (Negative, Constructive, Neutral).
* Mở rộng Wizard "Mark as Lost" cho phép nhập ghi chú, chọn đối thủ và gợi ý AI tức thì.
* Báo cáo phân tích chuyên sâu (Pivot Matrix, Graph, List view) theo Lý do, Salesperson, Nguồn (Source), Sự kiện (Event), Tháng đóng deal.
* Dashboard phân tích nguyên nhân thất bại tương tác (OWL 2 & Chart.js v4):
  - KPI Cards: Total Lost Deals, Lost Revenue, Top Lost Reason, Top Competitor, Win-Loss Ratio, Avg Lost Deal Value.
  - Đồ thị: Tỷ trọng lý do, Doanh thu mất theo đối thủ, Hiệu suất theo nhân viên, Phân bổ 6 nhóm nguyên nhân AI.
  - AI Recommendations & Keyword Cloud: Khuyến nghị chiến lược khắc phục điểm yếu bán hàng.
  - Top 10 High-Value Lost Deals Action Table.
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
        'data/demo_data.xml',
        'views/crm_competitor_views.xml',
        'views/crm_lead_lost_wizard_views.xml',
        'views/crm_lead_views.xml',
        'views/lost_deal_report_views.xml',
        'views/dashboard_views.xml',
        'views/menu_views.xml',
    ],
    'assets': {
        'web.assets_backend': [
            'sgt_lost_deal_analysis/static/src/css/lost_deal_dashboard.css',
            'sgt_lost_deal_analysis/static/src/js/lost_deal_dashboard.js',
            'sgt_lost_deal_analysis/static/src/xml/lost_deal_dashboard.xml',
        ],
    },
    'installable': True,
    'application': True,
    'auto_install': False,
}

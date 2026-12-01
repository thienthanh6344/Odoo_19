# -*- coding: utf-8 -*-
{
    'name': 'SaigonTrade Customer 360 PDF Report',
    'version': '19.0.1.0.0',
    'category': 'Sales/CRM',
    'summary': 'Xuất hồ sơ khách hàng toàn diện (Customer 360) định dạng PDF sắc nét với QWeb, phân quyền và biểu đồ doanh số 12 tháng',
    'description': """
Task 33: Customer 360 PDF Report
================================
Hệ thống báo cáo hồ sơ khách hàng 360 độ từ Contact (res.partner) tích hợp:
- Gom dữ liệu đa chiều từ res.partner, crm.lead, sale.order, account.move, mail.activity.
- Section rõ ràng: Thông tin định danh, KPIs cốt lõi, Biểu đồ doanh số 12 tháng, CRM Deals, Đơn hàng bán, Hóa đơn & Công nợ, Hoạt động chăm sóc.
- Nút bấm trực tiếp trên Contact form và trong Action/Print menu.
- Phân quyền chặt chẽ (Security Groups: Customer 360 User, Customer 360 Manager).
- Yêu cầu nâng cao: Biểu đồ cột kết hợp xu hướng doanh thu 12 tháng bằng đồ họa Vector SVG Base64 hiển thị sắc nét trong PDF.
    """,
    'author': 'SaigonTrade Solutions / Tran Thien',
    'website': 'https://saigontrade.vn',
    'depends': [
        'base',
        'crm',
        'sale',
        'account',
        'mail',
    ],
    'data': [
        'security/security.xml',
        'security/ir.model.access.csv',
        'report/customer_360_paperformat.xml',
        'report/customer_360_report_action.xml',
        'report/customer_360_template.xml',
        'views/res_partner_views.xml',
    ],
    'installable': True,
    'application': False,
    'auto_install': False,
    'license': 'LGPL-3',
}

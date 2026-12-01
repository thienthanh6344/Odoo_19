# -*- coding: utf-8 -*-
{
    'name': 'SaigonTrade Advanced Sales Quotation PDF (Mẫu Báo Giá Chuyên Nghiệp)',
    'version': '19.0.1.0.0',
    'category': 'Sales/CRM',
    'summary': 'Thiết kế mẫu báo giá chuyên nghiệp SaigonTrade: Logo thương hiệu, tiếng Việt chuẩn, đọc tiền bằng chữ, mã QR xác thực báo giá, footer điều khoản thương mại, đa dạng template theo phân khúc (Standard, VIP Luxury, Modern Tech).',
    'description': """
Task 31: Advanced PDF Sales Quotation for SaigonTrade
======================================================
Tính năng chính:
- Mẫu báo giá chuẩn QWeb PDF độ phân giải cao cho SaigonTrade.
- Đầy đủ thông tin pháp lý: Logo nhận diện thương hiệu, MST, Hotline, Email, Website SaigonTrade.
- Thông tin khách hàng chi tiết: Tên đơn vị, Người liên hệ, Địa chỉ, Mã số thuế, Phân khúc khách hàng.
- Bảng chi tiết sản phẩm / dịch vụ rõ ràng với định dạng tiền tệ Việt Nam (VNĐ).
- Thuật toán đọc số tiền thành chữ tiếng Việt chuẩn xác (amount_to_vietnamese_words).
- Mã QR Code động xác thực báo giá điện tử và tra cứu trực tuyến.
- Footer điều khoản thương mại chi tiết: Tiến độ thanh toán, Thông tin chuyển khoản Vietcombank, Giao hàng và Bảo hành kỹ thuật.
- Yêu cầu nâng cao: Hỗ trợ 3 bộ nhận diện giao diện theo phân khúc khách hàng:
  1. Standard Blue: Tiêu chuẩn doanh nghiệp B2B thanh lịch.
  2. VIP Luxury Gold: Khách hàng VIP / Tập đoàn với viền vàng ánh kim sang trọng.
  3. Modern Minimal Tech: Đối tác công nghệ, chuyển đổi số hiện đại.
- Nút bấm 'In Báo Giá SaigonTrade (PDF)' ngay trên Form đơn hàng.
    """,
    'author': 'SaigonTrade Team',
    'website': 'https://saigontrade.vn',
    'license': 'LGPL-3',
    'depends': [
        'base',
        'sale',
        'sale_management',
    ],
    'data': [
        'security/ir.model.access.csv',
        'report/quotation_paperformat.xml',
        'report/quotation_report_action.xml',
        'report/quotation_template_styles.xml',
        'report/quotation_template_document.xml',
        'views/res_partner_views.xml',
        'views/sale_order_views.xml',
    ],
    'installable': True,
    'application': False,
    'auto_install': False,
}

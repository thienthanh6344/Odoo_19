# -*- coding: utf-8 -*-
{
    'name': 'SaigonTrade CRM Pipeline Excel Exporter (Xuất Pipeline Ra Excel)',
    'version': '19.0.1.0.0',
    'category': 'Sales/CRM',
    'summary': 'Xuất phễu bán hàng CRM Pipeline ra file Excel (.xlsx) chuyên nghiệp: Wizard bộ lọc thời gian/đội ngũ/giai đoạn, Summary Dashboard, KPIs và Biểu đồ động nhúng trong Excel.',
    'description': """
Task 32: Export CRM Pipeline to Excel (.XLSX)
==============================================
Tính năng nổi bật:
- Wizard chọn bộ lọc linh hoạt: Khoảng thời gian (tháng này, quý này, năm nay, tùy chỉnh), Đội ngũ kinh doanh (Sales Team), Nhân viên (Salesperson), Giai đoạn (Stage), Trạng thái (Tất cả, Đang mở, Thắng, Thua).
- Định dạng Header chuẩn mực thương hiệu SaigonTrade, Freeze Panes cố định dòng tiêu đề, Auto-fit căn chỉnh độ rộng cột và Excel Autofilter.
- Dòng tổng cộng cuối bảng sử dụng công thức Excel SUM động (=SUM(...)) chuẩn kế toán.
- Yêu cầu nâng cao 1: Sheet 'Summary & Dashboard' tổng hợp các chỉ số KPI điều hành, Bảng phân bổ theo Giai đoạn, Bảng xếp hạng nhân viên và Bảng phân bổ nguồn lead.
- Yêu cầu nâng cao 2: Nhúng trực tiếp 2 biểu đồ động vào Excel:
  + Biểu đồ Cột (Column Chart): Phân bổ doanh số theo giai đoạn phễu bán hàng.
  + Biểu đồ Donut (Doughnut Chart): Tỷ trọng doanh thu theo từng nhân viên kinh doanh.
- Menu truy cập trong CRM -> Báo cáo -> Xuất Pipeline Ra Excel (XLSX) và Action xuất trực tiếp trên danh sách cơ hội.
    """,
    'author': 'SaigonTrade Team',
    'website': 'https://saigontrade.vn',
    'license': 'LGPL-3',
    'depends': [
        'base',
        'crm',
        'sale',
    ],
    'data': [
        'security/ir.model.access.csv',
        'views/crm_pipeline_export_wizard_views.xml',
        'views/menu_views.xml',
    ],
    'installable': True,
    'application': False,
    'auto_install': False,
}

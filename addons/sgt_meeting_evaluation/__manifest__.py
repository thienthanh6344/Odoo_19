# -*- coding: utf-8 -*-
{
    'name': 'SGT Meeting Compliance & Evaluation (AI Scoring)',
    'version': '19.0.1.0.0',
    'category': 'Human Resources/Events',
    'summary': 'Chấm điểm tác phong meeting B2B: Đồng phục, Thẻ đeo, Logo, Background công ty qua AI Computer Vision',
    'description': """
SGT Meeting Compliance & Evaluation System (Task 32)
====================================================
Hệ thống chấm điểm và giám sát tác phong cuộc họp chuẩn hóa dành cho SaigonTrade.

Các tính năng nổi bật:
----------------------
* 4 Tiêu chí chấm điểm chuẩn mực theo quy chế SaigonTrade:
  1. Đồng phục công ty (Company Uniform): Áo polo đỏ có cổ, logo SGT thêu ngực trái.
  2. Thẻ đeo nhân viên (Employee Badge / Lanyard): Dây đeo cổ và bảng tên chức danh trước ngực.
  3. Logo công ty (Company Logo): Nhận diện logo Saigon Trade trên áo, virtual background hoặc slide.
  4. Background công ty (Company Background): Sử dụng đúng Virtual Background đỏ SGT (Landmark 81, Bitexco).
* AI Computer Vision Scanner:
  - Tự động phân tích ảnh chụp/video cuộc họp (YouTube, Google Meet, Zoom, Teams).
  - Tự động nhận diện màu sắc đồng phục, dây đeo thẻ, logo và phông nền ảo.
  - Tích hợp Gemini Multimodal Vision API & Local Computer Vision Engine.
* Tích hợp Lịch họp (Calendar Event), Nhân sự (HR Employee) và Cơ hội bán hàng (CRM Lead).
* Bảng điểm chi tiết, phân loại xếp hạng (Xuất sắc, Đạt chuẩn, Cần cải thiện, Không đạt).
* Xuất Báo cáo Kết quả Đánh giá Tác phong Meeting QWeb PDF chuẩn nhận diện SaigonTrade.
* Dashboard phân tích và đồ thị tỷ lệ tuân thủ tác phong toàn công ty.
    """,
    'author': 'Smart Green Tech (SGT)',
    'website': 'https://saigontrade.vn',
    'license': 'LGPL-3',
    'depends': [
        'base',
        'mail',
        'hr',
        'calendar',
        'crm',
    ],
    'data': [
        'security/security.xml',
        'security/ir.model.access.csv',
        'data/ir_sequence_data.xml',
        'data/meeting_evaluation_criteria_data.xml',
        'report/evaluation_paperformat.xml',
        'report/evaluation_report_action.xml',
        'report/evaluation_report_template.xml',
        'views/meeting_evaluation_views.xml',
        'views/meeting_evaluation_dashboard.xml',
        'views/calendar_event_views.xml',
        'views/hr_employee_views.xml',
        'views/res_config_settings_views.xml',
        'views/menu_views.xml',
    ],
    'installable': True,
    'application': True,
    'auto_install': False,
}

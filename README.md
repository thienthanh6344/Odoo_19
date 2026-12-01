<div align="center">

<img src="addons/sgt_theme_saigontrade/static/src/img/saigon_trade_logo.png" alt="Saigon Trade Logo" width="320" />

# 🚀 SaigonTrade — Odoo 19 Enterprise Addons Suite

**Hệ sinh thái 31 module tùy biến cho Odoo 19.0: CRM & Sales Analytics (OWL 2), AI Automation, Multi-System Sync, HRM & Enterprise Branding**

[![Odoo](https://img.shields.io/badge/Odoo-19.0-714B67?style=for-the-badge&logo=odoo&logoColor=white)](https://www.odoo.com/)
[![Modules](https://img.shields.io/badge/Custom_Addons-31_Modules-C8102E?style=for-the-badge)](addons/)
[![Frontend](https://img.shields.io/badge/UI-OWL_2_%26_Chart.js-2563EB?style=for-the-badge)](addons/)
[![License](https://img.shields.io/badge/License-LGPL--3-16A34A?style=for-the-badge)](#-bản-quyền)

[Tổng quan](#-tổng-quan-hệ-sinh-thái) • [Kiến trúc](#-kiến-trúc-phụ-thuộc) • [Danh sách 31 Module](#-danh-sách-31-module) • [Cài đặt](#-hướng-dẫn-cài-đặt) • [Cấu trúc Repo](#-cấu-trúc-repository)

</div>

---

## ✨ Tổng quan hệ sinh thái

Repository này lưu trữ toàn bộ mã nguồn **31 custom addons** phát triển cho **Odoo 19.0**, phục vụ vận hành doanh nghiệp toàn diện theo 6 trụ cột chính:

| Trụ cột | Số lượng | Điểm nhấn công nghệ |
| :--- | :---: | :--- |
| 📊 **CRM & Sales Dashboards (OWL 2)** | 8 | Real-time ORM Analytics, Chart.js, Drill-down trực tiếp, Geo Heatmap (Goong + Leaflet) |
| 💰 **Sales Ops, KPI, Commission & Báo cáo** | 6 | Rule Engine đa tầng, QWeb PDF độ nét cao + QR động + Vector SVG, Excel `.xlsx` có biểu đồ |
| 🤝 **Matchmaking & Bulk CRM Actions** | 3 | So khớp Contact có giải thích điểm số (Explainable Scoring), tạo Deal hàng loạt |
| 🔗 **Integration, Sync & REST APIs** | 7 | Đồng bộ 2 chiều HubSpot, đồng bộ Odoo 1 ↔ Odoo 2, Google Sheets Queue, Social Webhook |
| 👥 **HRM, Chấm công & AI Computer Vision** | 6 | Kanban tuyển dụng 16 bước, Gemini AI CV Scanner, Gemini Vision chấm điểm họp B2B |
| 🎨 **Enterprise Theme & Brand Identity** | 1 | Nhận diện thương hiệu SaigonTrade, Top Red Navbar, Language Switcher, Login Template |

---

## 🧩 Kiến trúc phụ thuộc

```mermaid
flowchart LR
    Theme["🎨 sgt_theme_saigontrade<br/>(Brand UI & Integration Center)"]

    subgraph CRM_Base["Core CRM & Contact Extensions"]
        BulkCD["sgt_bulk_contact_deal"]
        BulkD["sgt_bulk_deal"]
        Match["sgt_contact_matchmaking"]
        HubContact["sgt_hubspot_contact"]
    end

    subgraph Sync_API["Sync & External Pipelines"]
        ContactSync["sgt_contact_sync"]
        DealSync["sgt_deal_sync"]
        GSheetLog["sgt_deal_gsheet"]
        GSheetImp["sgt_gsheet_importer"]
        AttachAPI["sgt_attachment_api"]
        SocialAPI["sgt_social_deal"]
    end

    subgraph Analytics["Dashboards & Geo Analytics"]
        CRMAnalytics["sgt_crm_analytics"]
        ExecDash["sgt_executive_sales_dashboard"]
        EventDash["sgt_event_performance_dashboard"]
        Journey["sgt_customer_journey"]
        Aging["sgt_pipeline_aging"]
        Lost["sgt_lost_deal_analysis"]
        Source["sgt_lead_source_tracking"]
        Heatmap["sgt_project_heatmap"]
    end

    subgraph HRM_Suite["HRM & AI Vision"]
        HRM["sgt_hrm"]
        HRProfile["sgt_hr_employee_profile"]
        CVScan["sgt_hrm_cv_scanner"]
        Attend["sgt_hr_attendance_dashboard"]
        MeetEval["sgt_meeting_evaluation"]
    end

    HubContact --> ContactSync --> DealSync
    BulkCD --> GSheetLog
    DealSync --> GSheetLog
    DealSync --> GSheetImp
    BulkCD --> GSheetImp
    BulkCD --> CRMAnalytics
    Match --> Heatmap
    HRM --> CVScan
    HRProfile --> CVScan
```

---

## 📦 Danh sách 31 Module

### 1. 📊 CRM & Sales Analytics Dashboards (8 modules)

| Module | Tên hiển thị | Mô tả ngắn | Phụ thuộc chính |
| :--- | :--- | :--- | :--- |
| [`sgt_executive_sales_dashboard`](addons/sgt_executive_sales_dashboard) | Executive Sales Dashboard (OWL) | Dashboard điều hành Sales với KPI Cards, bộ lọc đa chiều, biểu đồ Chart.js và drill-down từng bản ghi | `crm`, `sale`, `account`, `utm`, `web` |
| [`sgt_crm_analytics`](addons/sgt_crm_analytics) | CRM Sales Analytics Dashboard | Dashboard phân tích CRM thời gian thực qua ORM, KPIs, Charts & Export | `crm`, `utm`, `web`, `sgt_bulk_contact_deal` |
| [`sgt_event_performance_dashboard`](addons/sgt_event_performance_dashboard) | Event / Expo Performance Dashboard | Đo lường hiệu quả hội chợ/triển lãm: Lead, Won Deals, doanh thu, chi phí, ROI, CPL, cơ cấu quốc gia | `crm`, `sale`, `utm`, `web` |
| [`sgt_customer_journey`](addons/sgt_customer_journey) | Customer Journey Tracking | Theo dõi hành trình `Lead → Contact → Deal → Sale → Invoice → Repeat Purchase`, phát hiện điểm nghẽn (Bottleneck) | `crm`, `sale_management`, `account`, `utm` |
| [`sgt_pipeline_aging`](addons/sgt_pipeline_aging) | Sales Pipeline Aging Report | Đo tuổi thọ Deal theo từng Stage, cấu hình SLA (`max_days`, `warning_days`), cảnh báo quá hạn & auto email/activity | `crm`, `mail` |
| [`sgt_lost_deal_analysis`](addons/sgt_lost_deal_analysis) | Lost Deal Analysis & AI Insights | Bắt buộc chọn Lost Reason, quản lý đối thủ cạnh tranh, phân nhóm nguyên nhân AI/Keyword (6 nhóm) & Dashboard | `crm`, `mail` |
| [`sgt_lead_source_tracking`](addons/sgt_lead_source_tracking) | Lead Source Tracking & Campaign ROI | Attribution đa kênh (Facebook, TikTok, Event, HubSpot...), UTM, tính CAC & ROI chiến dịch, hỗ trợ EN/VI | `crm`, `sale_crm`, `utm`, `web` |
| [`sgt_project_heatmap`](addons/sgt_project_heatmap) | Vietnam Project Heatmap & Geo Analytics | Bản đồ nhiệt & cụm dự án Việt Nam tích hợp Goong API, Leaflet Heat & MarkerCluster | `contacts`, `crm`, `sale`, `sgt_contact_matchmaking` |

### 2. 💰 Sales Operations, Scoring, Commission & Reports (6 modules)

| Module | Tên hiển thị | Mô tả ngắn | Phụ thuộc chính |
| :--- | :--- | :--- | :--- |
| [`sgt_lead_scoring`](addons/sgt_lead_scoring) | Lead Scoring | Chấm điểm Lead tự động (`Hot 70+`, `Warm 40–69`, `Cold 0–39`), Rules Engine, lịch sử biến động & xuất CSV cho ML | `crm`, `mail`, `web` |
| [`sgt_sales_kpi`](addons/sgt_sales_kpi) | Sales KPI | Quản lý chỉ tiêu tháng theo Salesperson, tính Actual Revenue/Conversion Rate, dự báo cuối tháng & bảng xếp hạng | `crm`, `sale`, `sale_management`, `web` |
| [`sgt_sales_commission`](addons/sgt_sales_commission) | Sales Commission | Tính hoa hồng theo bậc doanh thu/sản phẩm/team từ Won Deals & Paid Invoices, chống trùng `duplicate_key`, workflow duyệt chi | `crm`, `sale`, `account`, `web` |
| [`sgt_sales_quotation_pdf`](addons/sgt_sales_quotation_pdf) | Advanced Sales Quotation PDF | Báo giá QWeb PDF SaigonTrade: đọc tiền thành chữ tiếng Việt, QR xác thực động, 3 mẫu (Standard Blue, VIP Gold, Modern Tech) | `sale`, `sale_management` |
| [`sgt_customer_360_pdf`](addons/sgt_customer_360_pdf) | Customer 360 PDF Report | Xuất hồ sơ khách hàng 360° (Deals, Orders, Invoices, Activities) kèm biểu đồ doanh số 12 tháng Vector SVG Base64 | `crm`, `sale`, `account`, `mail` |
| [`sgt_crm_pipeline_export`](addons/sgt_crm_pipeline_export) | CRM Pipeline Excel Exporter | Xuất CRM Pipeline ra `.xlsx` chuẩn kế toán (`=SUM`), Freeze Panes, Autofilter, sheet Dashboard và 2 biểu đồ Excel nhúng | `crm`, `sale` |

### 3. 🤝 Contact Matchmaking & Bulk CRM Actions (3 modules)

| Module | Tên hiển thị | Mô tả ngắn | Phụ thuộc chính |
| :--- | :--- | :--- | :--- |
| [`sgt_contact_matchmaking`](addons/sgt_contact_matchmaking) | Contact Match Making | So sánh 2 Contact, tính điểm tương đồng có giải thích, gợi ý kết nối và lưu lịch sử đánh giá | `base`, `contacts`, `crm` |
| [`sgt_bulk_contact_deal`](addons/sgt_bulk_contact_deal) | Bulk Deals from Contacts | Tạo CRM Deal hàng loạt cho từng Contact được chọn kèm dữ liệu UTM Source | `crm` |
| [`sgt_bulk_deal`](addons/sgt_bulk_deal) | Bulk Deal from Contacts | Wizard & Server Action tạo nhanh cơ hội kinh doanh (Opportunities) từ danh sách Contacts | `base`, `contacts`, `crm` |

### 4. 🔗 Integrations, Multi-System Sync & REST APIs (7 modules)

| Module | Tên hiển thị | Mô tả ngắn | Phụ thuộc chính |
| :--- | :--- | :--- | :--- |
| [`sgt_hubspot_contact`](addons/sgt_hubspot_contact) | HubSpot Contact Integration | Bổ sung trường `x_hubspot_contact_id` (indexed, unique) trên `res.partner` và form view | `base` |
| [`sgt_contact_sync`](addons/sgt_contact_sync) | Contact Sync (Odoo & HubSpot) | Đồng bộ Contact giữa Odoo 1 ↔ Odoo 2 và đồng bộ 2 chiều HubSpot Contact/Deal kèm Conflict Resolution Engine | `crm`, `sgt_hubspot_contact` |
| [`sgt_deal_sync`](addons/sgt_deal_sync) | Deal Sync Odoo 1 → Odoo 2 | Tạo và đồng bộ Deal sang Odoo 2 với mã `x_deal_id=NL{id}`, retry queue và Cron tự động | `crm`, `sgt_contact_sync` |
| [`sgt_deal_gsheet`](addons/sgt_deal_gsheet) | Deal Google Sheet Logger | Log Deal (11 trường giám sát) ra Google Sheet qua Queue & Auto-Retry (Mock / Apps Script Webhook / API v4) | `crm`, `sgt_bulk_contact_deal`, `sgt_deal_sync` |
| [`sgt_gsheet_importer`](addons/sgt_gsheet_importer) | Google Sheet CRM Queue Importer | Nhập Deal từ hàng đợi Google Sheet (`NEW → PROCESSING → DONE/ERROR`), chống trùng idempotent & sync Odoo 2 | `crm`, `sgt_deal_sync`, `sgt_bulk_contact_deal` |
| [`sgt_attachment_api`](addons/sgt_attachment_api) | Attachment REST API | REST API nhận ảnh Base64 từ app ngoài gắn vào CRM Deal (validate MIME/size, nén/resize, xác thực API Key) | `crm` |
| [`sgt_social_deal`](addons/sgt_social_deal) | Social CRM Deal | Lưu lead từ Facebook/TikTok vào CRM qua REST API hỗ trợ xác thực API Key và CORS | `crm` |

### 5. 👥 Human Resources, Attendance & AI Vision (6 modules)

| Module | Tên hiển thị | Mô tả ngắn | Phụ thuộc chính |
| :--- | :--- | :--- | :--- |
| [`sgt_hrm`](addons/sgt_hrm) | HRM Employee Management | Quản lý vòng đời nhân sự từ tuyển dụng đến onboarding và làm việc qua Kanban 16 giai đoạn & cấu hình deadline | `base`, `mail`, `hr` |
| [`sgt_hr_employee_profile`](addons/sgt_hr_employee_profile) | HR Employee Profile | Mở rộng `hr.employee` theo layout Work/Personal SaigonTrade (headcount, hồ sơ, tài liệu đính kèm tối ưu `fields_get()`) | `hr` |
| [`sgt_hr_employee_view_fix`](addons/sgt_hr_employee_view_fix) | HR Employee View Fix | Chuẩn hóa Employee List View gọn gàng và loại bỏ request icon bị lỗi | `hr` |
| [`sgt_hrm_cv_scanner`](addons/sgt_hrm_cv_scanner) | HRM CV Scanner (Gemini AI) | Quét đa nguồn tài liệu nhân sự (CV, Phiếu thông tin, Sơ yếu lý lịch, CCCD) bằng Gemini AI, phát hiện xung đột & merge vào HRM | `mail`, `sgt_hrm`, `sgt_hr_employee_profile` |
| [`sgt_hr_attendance_dashboard`](addons/sgt_hr_attendance_dashboard) | HR Attendance Dashboard (OWL) | Dashboard chấm công thời gian thực (Present, Absent, Late, Early Leave, On Leave), tích hợp `resource.calendar` & auto-refresh | `hr`, `hr_attendance`, `hr_holidays`, `web` |
| [`sgt_meeting_evaluation`](addons/sgt_meeting_evaluation) | Meeting Compliance & Evaluation | Chấm điểm tác phong họp B2B (Đồng phục, Thẻ đeo, Logo, Background) qua Gemini Vision API & Local CV, xuất PDF | `mail`, `hr`, `calendar`, `crm` |

### 6. 🎨 Enterprise Theme & Brand Identity (1 module)

| Module | Tên hiển thị | Mô tả ngắn | Phụ thuộc chính |
| :--- | :--- | :--- | :--- |
| [`sgt_theme_saigontrade`](addons/sgt_theme_saigontrade) | SGT Theme Saigon Trade | Giao diện doanh nghiệp SaigonTrade: Top Red Navbar, Vector Logo, Language Switcher, Login, Business Dashboard & Integration Center | `web`, `crm` |

---

## ⚙️ Hướng dẫn cài đặt

### 1. Clone repository

```bash
git clone https://github.com/thienthanh6344/Odoo_19.git
cd Odoo_19
```

### 2. Mount `addons/` vào Odoo 19

**Cách 1 — Qua Docker Compose:**

```yaml
services:
  odoo:
    image: odoo:19
    volumes:
      - ./addons:/mnt/extra-addons
```

**Cách 2 — Qua `odoo.conf`:**

```ini
[options]
addons_path = /usr/lib/python3/dist-packages/odoo/addons,/mnt/extra-addons
```

### 3. Cài đặt module & cấu hình khóa tích hợp

1. Khởi động lại service Odoo, bật **Developer Mode**, vào **Apps → Update Apps List** và cài đặt module cần dùng (một số module có `external_dependencies` hoặc dùng API ngoài như `requests`, openpyxl/report tùy tác vụ).
2. Cấu hình các thông số bảo mật qua **Settings / System Parameters (`ir.config_parameter`)** hoặc biến môi trường (tuyệt đối không hardcode secret vào source code):
   - **HubSpot Sync:** `HUBSPOT_ACCESS_TOKEN` / `sgt_hubspot.access_token`
   - **Google Sheets:** `GSHEET_MODE`, `GSHEET_SPREADSHEET_ID`, `GSHEET_WEBHOOK_URL` hoặc Service Account JSON
   - **Goong Maps (Project Heatmap):** `GOONG_API_KEY` / `sgt.goong.api_key`
   - **Gemini AI (CV Scanner & Meeting Evaluation):** cấu hình trực tiếp trong **Settings** của Odoo (`cv_scanner_gemini_api_key`, `meeting_gemini_api_key`)

---

## 📁 Cấu trúc repository

```text
Odoo_19/
├── .gitignore                        # Chặn __pycache__, *.pyc, .env, file backup .zip và file ngoài addons/
├── README.md                         # Tài liệu tổng quan hệ sinh thái addons
└── addons/                           # Thư mục mount vào /mnt/extra-addons của Odoo 19
    ├── SGT_LMS.xlsx                  # Tài liệu/dữ liệu mẫu LMS đính kèm
    ├── sgt_attachment_api/
    ├── sgt_bulk_contact_deal/
    ├── sgt_bulk_deal/
    ├── sgt_contact_matchmaking/
    ├── sgt_contact_sync/
    ├── sgt_crm_analytics/
    ├── sgt_crm_pipeline_export/
    ├── sgt_customer_360_pdf/
    ├── sgt_customer_journey/
    ├── sgt_deal_gsheet/
    ├── sgt_deal_sync/
    ├── sgt_event_performance_dashboard/
    ├── sgt_executive_sales_dashboard/
    ├── sgt_gsheet_importer/
    ├── sgt_hr_attendance_dashboard/
    ├── sgt_hr_employee_profile/
    ├── sgt_hr_employee_view_fix/
    ├── sgt_hrm/
    ├── sgt_hrm_cv_scanner/
    ├── sgt_hubspot_contact/
    ├── sgt_lead_scoring/
    ├── sgt_lead_source_tracking/
    ├── sgt_lost_deal_analysis/
    ├── sgt_meeting_evaluation/
    ├── sgt_pipeline_aging/
    ├── sgt_project_heatmap/
    ├── sgt_sales_commission/
    ├── sgt_sales_kpi/
    ├── sgt_sales_quotation_pdf/
    ├── sgt_social_deal/
    └── sgt_theme_saigontrade/
```

---

## 📄 Bản quyền

Tất cả các module trong repository được khai báo giấy phép **LGPL-3** theo chuẩn hệ sinh thái Odoo.

<div align="center">
  <sub>Phát triển cho hệ thống <strong>Odoo 19 Enterprise / SaigonTrade</strong></sub>
</div>

# Task 57 – SGT CRM Lead Scoring Addon (`sgt_lead_scoring`)

## 1. Mục Tiêu (Objectives)
Module độc lập `sgt_lead_scoring` xây dựng hệ thống **Lead Scoring tự động** cho Odoo 19 CRM SaigonTrade.
Hệ thống cho phép:
- Tự động đánh giá và chấm điểm định lượng cho từng Lead / Opportunity (`crm.lead`).
- Phân tích đa tiêu chí: Nguồn Lead (Source), Quốc gia (Country), Ngành nghề (Industry), Mức độ quan tâm (Interest Level), Số lượng hoạt động bán hàng (Activity Count), và Lịch sử tương tác trực tiếp (Interactions: Meetings, Customer Emails, Phone Calls).
- Phân loại trực quan theo 3 cấp độ:
  - 🔥 **HOT** (Mặc định: 70+ điểm)
  - ⚡ **WARM** (Mặc định: 40–69 điểm)
  - ❄️ **COLD** (Mặc định: 0–39 điểm)
- Cung cấp **Score Breakdown** giải thích minh bạch chi tiết điểm của từng thành phần.
- Lưu trữ **Score History** vết thay đổi điểm (delta, ngày giờ, người thực hiện, lý do).
- Dashboard phân tích OWL tương tác thời gian thực với Chart.js (Phân bổ điểm, tỷ lệ Hot/Warm/Cold, điểm trung bình theo nguồn, quốc gia, ngành).
- Xuất dữ liệu **Machine-Learning-Ready CSV Dataset** với 18 trường dữ liệu chuẩn hóa phục vụ huấn luyện mô hình dự đoán.
- Hoàn toàn độc lập, kế thừa chuẩn Odoo ORM, không gây xung đột hay phá vỡ các module cũ (HubSpot, Google Sheets, Contact Matchmaking, Sales KPI, Sales Commission, v.v.).

---

## 2. Features (Tính Năng Nổi Bật)
1. **Multi-Criteria Rules Engine (`sgt.lead.scoring.rule`)**: Cho phép Admin cấu hình không giới hạn các quy tắc chấm điểm linh hoạt với các toán tử `=`, `!=`, `contains`, `>=`, `<=`, `>`, `<`, `in`.
2. **Explainable Score Breakdown**: Bảng giải thích chi tiết điểm số trên Lead Form (Source Score, Country Score, Industry Score, Interest Score, Activity Score, Interaction Score).
3. **Automated & Safe Real-Time Recalculation**: Tự động cập nhật điểm khi Lead thay đổi các thuộc tính chính (Source, Country, Industry, Interest) hoặc khi thêm/hoàn thành hoạt động bán hàng (`mail.activity`).
4. **Manual & Batch Recalculation**:
   - Nút "Recalculate Score" trên từng Lead form với thông báo toast.
   - Wizard "Recalculate All Leads" xử lý theo batch (100 leads/lô) an toàn tuyệt đối, không gây quá tải server.
5. **Score Audit Trail (`sgt.lead.score.history`)**: Theo dõi toàn bộ lịch sử biến động điểm số kèm lý do và số điểm chênh lệch ($\Delta$).
6. **Executive OWL Analytics Dashboard**: Tích hợp Chart.js, KPI Cards, và bộ lọc động theo Thời gian, Cấp độ điểm, Nhân viên kinh doanh, Nguồn Lead.
7. **ML-Ready CSV Export Wizard**: Xuất 18 cột dữ liệu sạch, định dạng RFC 4180 và UTF-8 BOM hiển thị chuẩn tiếng Việt trên Microsoft Excel và Python pandas.
8. **Role-Based Security**: Phân quyền chuẩn Odoo: User (Xem Lead, Score, Dashboard) và Manager (Cấu hình Rules, Chạy Batch Recalculate, Export ML Dataset).

---

## 3. Cấu Trúc Thư Mục (Module Structure)
```text
sgt_lead_scoring/
├── __init__.py
├── __manifest__.py
├── models/
│   ├── __init__.py
│   ├── crm_lead.py                  # Kế thừa crm.lead, scoring engine, mail.activity hook & RPC
│   ├── scoring_rule.py              # Model sgt.lead.scoring.rule & dynamic condition evaluator
│   ├── score_history.py             # Model sgt.lead.score.history lưu vết audit
│   └── res_config_settings.py       # Cấu hình ngưỡng điểm Hot/Warm/Cold trong Settings
├── views/
│   ├── crm_lead_views.xml           # Form breakdown, Kanban badge, List view & Search filters
│   ├── scoring_rule_views.xml       # List, form & search views quản lý scoring rules
│   ├── score_history_views.xml      # List & search views lịch sử audit
│   ├── res_config_settings_views.xml# Cấu hình thresholds trong CRM settings
│   ├── dashboard_views.xml          # Client action định tuyến OWL dashboard
│   └── menu_views.xml               # Menu CRM -> Lead Scoring -> Dashboard/Leads/Rules/History
├── wizard/
│   ├── __init__.py
│   ├── lead_score_export.py         # Wizard xuất ML dataset CSV
│   ├── lead_score_export_views.xml
│   ├── lead_recalculate_wizard.py   # Wizard batch recalculate điểm toàn bộ Lead
│   └── lead_recalculate_wizard_views.xml
├── security/
│   ├── security.xml                 # Nhóm quyền User và Manager
│   └── ir.model.access.csv          # ACL bảng quyền truy cập model
├── data/
│   ├── default_scoring_rules.xml    # 21 rules chuẩn mẫu ban đầu
│   └── demo_leads_data.xml          # Dữ liệu demo mẫu
├── static/
│   └── src/
│       ├── js/lead_scoring_dashboard.js
│       ├── xml/lead_scoring_dashboard.xml
│       └── css/lead_scoring_dashboard.css
├── tests/
│   └── test_lead_scoring.py         # 10 integration test cases tự động
└── README.md
```

---

## 4. Configuration (Cấu Hình Ngưỡng Điểm)
Admin có thể tùy chỉnh ngưỡng phân loại trong **CRM -> Configuration -> Settings -> Lead Scoring & Classification Thresholds**:
- `Cold Score Ceiling (<=)`: Mặc định **39** (Điểm từ 0 đến 39 là COLD).
- `Warm Score Ceiling (<=)`: Mặc định **69** (Điểm từ 40 đến 69 là WARM).
- `Hot Score Floor (>=)`: Mặc định **70** (Điểm >= 70 là HOT).

Các tham số này được lưu trong `ir.config_parameter`:
- `sgt_lead_scoring.cold_max_score`
- `sgt_lead_scoring.warm_max_score`
- `sgt_lead_scoring.hot_min_score`

---

## 5. Scoring Rules Engine & Rules Mặc Định
Module khởi tạo sẵn 21 quy tắc mẫu chuẩn:

| Rule Name | Rule Type | Operator | Target Value | Points | Rationale |
|---|---|---|---|---|---|
| Website Lead | `source` | `contains` | `Website` | **+15** | Khách truy cập web điền form |
| Referral Lead | `source` | `contains` | `Referral` | **+20** | Giới thiệu uy tín chất lượng cao |
| Facebook Lead | `source` | `contains` | `Facebook` | **+10** | Lead từ quảng cáo mạng xã hội |
| Google Search | `source` | `contains` | `Google` | **+10** | Tìm kiếm chủ động |
| Vietnam Domestic | `country` | `contains` | `Vietnam` | **+10** | Thị trường nội địa trọng tâm |
| Singapore | `country` | `contains` | `Singapore` | **+15** | Thị trường trung tâm tài chính |
| United States | `country` | `contains` | `United States` | **+15** | Khách hàng quốc tế |
| Technology & IT | `industry` | `contains` | `Technology` | **+20** | Ngành mục tiêu chuyển đổi số |
| IT / Communication | `industry` | `contains` | `IT` | **+20** | Ngành công nghệ thông tin |
| Manufacturing | `industry` | `contains` | `Manufacturing` | **+15** | Doanh nghiệp sản xuất lớn |
| Retail & E-commerce | `industry` | `contains` | `Retail` | **+10** | Chuỗi bán lẻ |
| Very High Interest | `interest` | `=` | `very_high` | **+30** | Đã sẵn sàng ngân sách và mua ngay |
| High Interest | `interest` | `=` | `high` | **+20** | Quan tâm cao, yêu cầu demo |
| Medium Interest | `interest` | `=` | `medium` | **+10** | Quan tâm trung bình |
| Low Interest | `interest` | `=` | `low` | **+5** | Khảo sát thông tin |
| 5+ Activities | `activity` | `>=` | `5` | **+15** | Đội sales tương tác >= 5 hoạt động |
| 3–4 Activities | `activity` | `>=` | `3` | **+10** | Tương tác 3-4 hoạt động |
| 1–2 Activities | `activity` | `>=` | `1` | **+5** | Bắt đầu tiếp cận 1-2 hoạt động |
| Meeting Completed | `interaction` | `contains` | `meeting` | **+15** | Đã hoàn thành cuộc họp / demo |
| Email Response | `interaction` | `contains` | `email` | **+10** | Khách đã phản hồi email |
| Phone Call | `interaction` | `contains` | `phone` | **+10** | Đã trao đổi qua điện thoại |

---

## 6. Score Calculation Formula
$$\text{Lead Score} = \text{Source} + \text{Country} + \text{Industry} + \text{Interest} + \text{Activity} + \text{Interaction}$$

Ví dụ một Lead:
- Nguồn: Website (+15)
- Quốc gia: Vietnam (+10)
- Ngành: Technology (+20)
- Mức quan tâm: High (+20)
- Hoạt động: 5 activities (+15)
- Tương tác: 1 Meeting (+15)
$$\text{Tổng điểm} = 15 + 10 + 20 + 20 + 15 + 15 = 95 \implies \mathbf{HOT}$$

---

## 7. Machine Learning Dataset Export (CSV)
Chức năng xuất dữ liệu chuẩn hóa phục vụ Machine Learning:
- Menu: **CRM -> Lead Scoring -> Export ML Dataset**
- Hoặc bấm nút trên Dashboard: **Export ML Dataset**
- 18 cột dữ liệu:
  1. `lead_id`: ID định danh duy nhất của Lead
  2. `lead_name`: Tên Lead / Opportunity
  3. `source`: Tên nguồn Lead (Website, Referral, Google, ...)
  4. `country`: Tên quốc gia khách hàng
  5. `industry`: Ngành nghề phân loại
  6. `interest_level`: Cấp độ quan tâm (`low`, `medium`, `high`, `very_high`)
  7. `activity_count`: Tổng số hoạt động (mở + đã hoàn thành)
  8. `message_count`: Số tin nhắn trao đổi
  9. `meeting_count`: Số cuộc họp/demo đã lên lịch/thực hiện
  10. `phone_call_count`: Số cuộc gọi điện thoại
  11. `lead_score`: Điểm tổng thể hiện tại
  12. `score_level`: `HOT`, `WARM`, `COLD`
  13. `stage`: Giai đoạn bán hàng hiện tại
  14. `probability`: Xác suất thành công (%)
  15. `create_date`: Thời điểm tạo Lead
  16. `write_date`: Thời điểm cập nhật gần nhất
  17. `date_closed`: Thời điểm chốt Deal (nếu có)
  18. `won`: Nhãn mục tiêu `1` (Won) hoặc `0` (Chưa won / Lost)

---

## 8. Dashboard Analytics
- Truy cập: **CRM -> Lead Scoring -> Dashboard**
- **6 KPI Cards**: Total Leads, Hot Leads (kèm %), Warm Leads (kèm %), Cold Leads (kèm %), Average Score, Highest Score.
- **5 Biểu đồ Chart.js**:
  1. Score Distribution Histogram (Phân bố theo nhóm điểm 0-19, 20-39, 40-59, 60-79, 80+)
  2. Leads by Score Level (Biểu đồ tròn Doughnut: Hot 🔥, Warm ⚡, Cold ❄️)
  3. Average Score by Source (Biểu đồ cột ngang điểm trung bình theo nguồn)
  4. Average Score by Country (Biểu đồ cột ngang theo quốc gia)
  5. Average Score by Industry (Biểu đồ cột theo ngành nghề)
- **Bộ lọc tức thì**: Thời gian, Phân loại điểm, Nhân viên kinh doanh, Nguồn Lead.

---

## 9. Security & Access Rights
- **Lead Scoring User (`group_lead_scoring_user`)**:
  - Tự động gán cho Sales User (`sales_team.group_sale_salesman`).
  - Quyền: Xem Lead, xem Score Breakdown, xem Dashboard, xuất ML Dataset.
- **Lead Scoring Manager (`group_lead_scoring_manager`)**:
  - Tự động gán cho Sales Manager (`sales_team.group_sale_manager`).
  - Toàn quyền: Tạo, sửa, xóa, cấu hình Scoring Rules, chạy Batch Recalculation toàn bộ Lead, điều chỉnh ngưỡng điểm.

---

## 10. Automated Tests & Verification
Chạy test suite tự động:
```powershell
& "C:\Users\trant\AppData\Local\Python\bin\python.exe" "C:\Odoo\odoo19_01\addons\sgt_lead_scoring\tests\test_lead_scoring.py"
```
Kết quả kiểm tra:
- **Test 1**: Lead trống không có dữ liệu $\rightarrow$ Score = 0.0, Level = Cold [PASS]
- **Test 2**: Lead Website (+15) + Vietnam (+10) $\rightarrow$ Score = 25.0, Level = Cold [PASS]
- **Test 3**: Website + Vietnam + Tech (+20) + High Interest (+20) $\rightarrow$ Score = 65.0, Level = Warm [PASS]
- **Test 4**: Thêm Activities + Messages $\rightarrow$ Score = 90.0, Level = Hot [PASS]
- **Test 5**: Đổi Source từ Website sang Referral $\rightarrow$ Điểm tự động tăng lên 30.0 [PASS]
- **Test 6**: Nút Recalculate Score thủ công trả về toast notification thành công [PASS]
- **Test 7**: Score History ghi nhận 2 bản ghi audit kèm delta và lý do [PASS]
- **Test 8**: ML Dataset CSV xuất đủ 18 cột chuẩn xác [PASS]
- **Test 9**: Dashboard RPC API tổng hợp dữ liệu KPI và chart tức thì [PASS]
- **Test 10**: Kiểm tra quyền User & Manager phân quyền chính xác [PASS]
- **Tỷ lệ thành công: 10/10 (100% PASSED)**

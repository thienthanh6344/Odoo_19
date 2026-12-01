# SGT Lost Deal Analysis & AI Insights (`sgt_lost_deal_analysis`)

**Odoo 19 Enterprise Addon**  
**Version:** `19.0.1.0.0`  
**Category:** `Sales/CRM`  
**License:** `LGPL-3`  

---

## 1. Giới thiệu tổng quan (Task 30)

Module `sgt_lost_deal_analysis` được phát triển nhằm tối ưu hóa tỷ lệ thắng (Win Rate) của doanh nghiệp thông qua việc phân tích chuyên sâu các nguyên nhân thất bại của cơ hội kinh doanh (Lost Deals).

Module cung cấp:
- **Ràng buộc bắt buộc (Enforce Mandatory Reason)**: Bắt buộc chọn Lý do thất bại (`lost_reason_id`) khi đánh dấu Deal là Lost, ngăn chặn tình trạng đóng deal tùy tiện mà không có lý do.
- **Quản lý Đối thủ cạnh tranh (`crm.competitor`)**: Theo dõi các đối thủ cạnh tranh trực tiếp trên thị trường (MISA, Viettel Solutions, Base.vn, 1Office, Salesforce, SAP,...) cùng thống kê số deal và doanh thu bị mất trước từng đối thủ.
- **Công cụ phân tích từ khóa AI (AI Root-Cause NLP Engine)**:
  - Tự động bóc tách và phân loại phản hồi của khách hàng thành 6 nhóm nguyên nhân cốt lõi: Giá cả & Ngân sách (`pricing`), Tính năng & Sản phẩm (`product_fit`), Thua đối thủ (`competitor`), Thời điểm & Hoãn dự án (`timing`), Dịch vụ & Tư vấn (`service`), Thẩm quyền (`authority`).
  - Tự động trích xuất các từ khóa phàn nàn chính từ khách hàng (`lost_keywords`).
  - Phân tích sắc thái phản hồi (`lost_sentiment`: Negative, Neutral, Constructive).
- **Mở rộng Wizard "Mark as Lost"**: Bổ sung chọn đối thủ cạnh tranh và hiển thị gợi ý phân loại AI tức thì khi nhân viên nhập ghi chú.
- **Báo cáo đa chiều SQL View (`sgt.lost.deal.report`)**: Phân tích Pivot Matrix, Graph Bar/Line và List View theo Lý do, Salesperson, Nguồn (Source), Sự kiện (Event) và Thời gian (Tháng/Năm).
- **Interactive OWL 2 Dashboard**:
  - 5 Thẻ KPI: Tổng Deal thất bại, Doanh thu thất thoát, Tỷ lệ Thắng/Thua, Lý do lớn nhất, Đối thủ gây thiệt hại lớn nhất.
  - 4 Đồ thị Chart.js v4: Tỷ trọng lý do thất bại, Doanh thu mất theo đối thủ, Doanh thu và số deal mất theo nhân viên, Phân bổ 6 nhóm nguyên nhân AI.
  - Hộp Khuyến nghị Chiến lược AI (Strategic Recommendations).
  - Đám mây từ khóa (Keyword Cloud).
  - Bảng hành động nhanh Top 10 cơ hội thất bại có giá trị lớn nhất.

---

## 2. Mô hình dữ liệu & Trường chính

### Kế thừa `crm.lead`:
- `lost_reason_id`: Lý do thất bại (Many2one `crm.lost.reason`, bắt buộc khi Lost).
- `competitor_id`: Đối thủ cạnh tranh (Many2one `crm.competitor`).
- `lost_notes`: Ghi chú phản hồi chi tiết từ khách hàng.
- `lost_date`: Thời điểm đóng deal thất bại.
- `lost_category`: Phân nhóm nguyên nhân theo AI (`pricing`, `product_fit`, `competitor`, `timing`, `service`, `authority`, `other`).
- `lost_keywords`: Các từ khóa chính được AI trích xuất.
- `lost_sentiment`: Sắc thái phản hồi (`negative`, `neutral`, `constructive`).
- `ai_analysis_summary`: Tóm tắt đánh giá từ AI.
- `is_lost_deal`: Cờ đánh dấu deal đã thất bại hoàn toàn.

### Model `crm.competitor`:
- `name`: Tên đối thủ cạnh tranh.
- `website`: Website đối thủ.
- `market_share_tier`: Phân khúc thị phần (Tier 1, Tier 2, Tier 3).
- `strengths`: Điểm mạnh của đối thủ.
- `weaknesses`: Điểm yếu của đối thủ.
- `lost_lead_count`: Số deal thất bại trước đối thủ này.
- `lost_revenue_total`: Tổng giá trị doanh thu thất thoát.

### Model Báo cáo SQL: `sgt.lost.deal.report`:
- SQL View tổng hợp phục vụ Pivot Table & Graph phân tích ma trận.

---

## 3. Kiểm thử tự động (12 Test Cases)

Bộ kiểm thử tự động đạt 12/12 test cases:
1. `test_01_mandatory_lost_reason_on_write`: Chặn việc đánh dấu Lost mà không chọn lý do.
2. `test_02_marking_lost_with_reason_succeeds`: Thành công khi chọn lý do và tự động lưu `lost_date`.
3. `test_03_ai_analyzer_pricing_category`: Phân loại chính xác phản hồi về giá cả.
4. `test_04_ai_analyzer_competitor_detection`: Tự động nhận diện tên đối thủ cạnh tranh trong ghi chú.
5. `test_05_ai_analyzer_product_fit`: Nhận diện phản hồi về thiếu tính năng / sản phẩm.
6. `test_06_ai_analyzer_timing`: Nhận diện phản hồi về hoãn dự án / chưa có nhu cầu.
7. `test_07_ai_analyzer_service_and_sentiment`: Nhận diện phản hồi về dịch vụ và sắc thái tiêu cực.
8. `test_08_wizard_application`: Wizard crm.lead.lost gán đầy đủ lý do, đối thủ và phân tích AI.
9. `test_09_competitor_statistics`: Tính toán chính xác số deal và doanh thu mất theo đối thủ.
10. `test_10_sql_report_view`: SQL View truy vấn chính xác dữ liệu thất bại.
11. `test_11_dashboard_data_api`: API Dashboard tính toán đầy đủ KPI, biểu đồ và khuyến nghị.
12. `test_12_zero_data_safety`: An toàn tuyệt đối với dữ liệu rỗng (chống ZeroDivisionError).

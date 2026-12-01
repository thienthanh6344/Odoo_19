# SGT Sales Pipeline Aging Report (`sgt_pipeline_aging`)

**Odoo 19 Enterprise Addon**  
**Version:** `19.0.1.0.0`  
**Category:** `Sales/CRM`  
**License:** `LGPL-3`  

---

## 1. Giới thiệu tổng quan

Module `sgt_pipeline_aging` được phát triển nhằm giải quyết triệt để vấn đề cơ hội kinh doanh nằm quá lâu tại một giai đoạn (Deal Stagnation / Pipeline Aging).

Module cung cấp:
- Ghi nhận chính xác thời điểm vào từng giai đoạn (`entered_stage_date`).
- Tự động tính toán số ngày lưu lại tại giai đoạn (`age_days`).
- Thiết lập SLA thời gian tối đa (`max_days`) và ngưỡng cảnh báo (`warning_days`) trên từng giai đoạn của Pipeline.
- Cảnh báo trực quan bằng màu sắc trên Form, List và Kanban view:
  - 🟢 **On Track**: Trong hạn quy định.
  - 🟡 **At Risk**: Sắp chạm ngưỡng thời gian tối đa.
  - 🔴 **Overdue / Stagnant**: Quá hạn SLA cho phép.
- Lưu trữ lịch sử chuyển giai đoạn (`sgt.pipeline.stage.history`).
- Báo cáo đa chiều Pivot & Graph theo Giai đoạn, Nhân viên kinh doanh, Đội ngũ và Phân khúc tuổi thọ (`aging_bracket`).
- Tự động hóa: Scheduled Action chạy hàng ngày quét các deal quá hạn, gửi email cảnh báo và lên lịch Activity ưu tiên cho Sales Manager.
- Dashboard trực quan OWL 2 & Chart.js với bảng điều khiển thời gian thực và hành động xử lý deal nhanh.

---

## 2. Mô hình dữ liệu & Trường chính

### Kế thừa `crm.lead`:
- `entered_stage_date`: Thời điểm vào giai đoạn hiện tại.
- `age_days`: Số ngày đã ở giai đoạn hiện tại (Integer).
- `age_days_float`: Số ngày chính xác (Float).
- `days_overdue`: Số ngày vượt ngưỡng cho phép (Integer).
- `is_overdue_stage`: Đánh dấu Deal bị quá hạn SLA tại stage (Boolean).
- `stage_aging_status`: Trạng thái tiến độ (`normal`, `warning`, `overdue`).
- `aging_bracket`: Phân khúc tuổi (`0-7 Days`, `8-14 Days`, `15-30 Days`, `30+ Days`).
- `stage_history_ids`: Liên kết lịch sử các lần chuyển stage của deal.
- `overdue_alert_sent`: Cờ đánh dấu đã gửi thông báo/activity quá hạn.

### Kế thừa `crm.stage`:
- `max_days`: Số ngày tối đa cho phép một deal nằm tại stage này (SLA).
- `warning_days`: Ngưỡng cảnh báo cận hạn (mặc định = 70% của `max_days`).
- `manager_id`: Quản lý phụ trách giai đoạn này (được gán activity khi quá hạn).
- `auto_activity`: Tự động tạo activity nhắc nhở Sales Manager.
- `auto_email`: Tự động gửi email cảnh báo cho Sales Manager.

### Model Lịch sử: `sgt.pipeline.stage.history`:
- `lead_id`: Cơ hội kinh doanh.
- `stage_id`: Giai đoạn.
- `user_id`: Người phụ trách tại thời điểm đó.
- `entered_date`: Thời điểm vào.
- `exit_date`: Thời điểm chuyển đi.
- `duration_days`: Thời gian lưu tại giai đoạn (ngày).
- `was_overdue`: Đánh dấu từng bị quá hạn tại giai đoạn đó.

### Model Báo cáo SQL: `sgt.pipeline.aging.report`:
- SQL View tổng hợp phục vụ Pivot & Graph Matrix theo Stage / User / Aging Bracket.

---

## 3. Tự động hóa & Cảnh báo nâng cao

1. **Daily Cron Job**:
   - Chạy định kỳ hàng ngày tính lại số ngày tuổi (`age_days`) cho toàn bộ cơ hội đang mở.
   - Phát hiện các cơ hội mới bị quá hạn (`is_overdue_stage == True`).
2. **Tự động sinh Activity cho Sales Manager**:
   - Tạo `mail.activity` hạn chót hôm nay với nội dung cảnh báo chi tiết (Tên deal, số ngày quá hạn, doanh thu kỳ vọng, salesperson phụ trách).
3. **Tự động gửi Email Template**:
   - Gửi email cảnh báo chuẩn định dạng HTML chuyên nghiệp đến hòm thư của Quản lý kinh doanh và Salesperson.
4. **Nút gửi cảnh báo thủ công**:
   - Trên Form view của Deal quá hạn có nút **"Gửi Cảnh Báo Quá Hạn"** cho phép quản lý hoặc đồng nghiệp gửi cảnh báo ngay tức thì.

---

## 4. Kiểm thử tự động (12 Test Cases)

Bộ kiểm thử đạt 12/12 test cases:
- `test_01_entered_stage_date_on_create`: Tạo lead khởi tạo ngày vào stage và lịch sử.
- `test_02_stage_change_updates_date_and_history`: Đổi stage đóng lịch sử cũ, mở lịch sử mới và cập nhật ngày.
- `test_03_age_days_calculation`: Tính toán chính xác số ngày tuổi của cơ hội.
- `test_04_overdue_flag_and_days_overdue`: Xác định chính xác cờ quá hạn và số ngày vượt ngưỡng.
- `test_05_warning_status`: Trạng thái cận hạn (At Risk).
- `test_06_won_lost_deals_not_overdue`: Các deal Won / Lost không bị tính là quá hạn.
- `test_07_cron_check_and_escalation`: Scheduled action quét và cập nhật cờ thông báo.
- `test_08_activity_and_email_escalation`: Sinh activity thành công cho Sales Manager.
- `test_09_manual_escalation_button`: Nút bấm gửi cảnh báo thủ công.
- `test_10_sql_aging_report_view`: Báo cáo SQL view truy vấn chính xác.
- `test_11_dashboard_data_api`: API Dashboard tính toán đầy đủ KPI và biểu đồ.
- `test_12_zero_data_safety`: An toàn với dữ liệu rỗng (ZeroDivisionError).

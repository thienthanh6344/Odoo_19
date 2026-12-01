# SGT Deal Google Sheet Logger (`sgt_deal_gsheet`)

Addon Odoo 19 phục vụ **Task 13 trong file SGT_LMS.xlsx**:
> **Bối cảnh**: Khi tạo Deal bằng wizard (Bulk Deal Wizard - Task 9), tự động ghi log sang Google Sheet phục vụ monitoring và quản lý tập trung.  
> **Yêu cầu bắt buộc**: Lỗi kết nối Google Sheet API / Webhook **tuyệt đối không làm transaction tạo Deal thất bại**; phải log lỗi riêng.  
> **Yêu cầu nâng cao**: Hệ thống **Queue bất đồng bộ & Auto-Retry** định kỳ qua Cron job và nút bấm thủ công.

---

## 1. Danh sách 11 Cột Giám sát trên Google Sheet

| STT | Tên Cột | Odoo Source Field | Kiểu dữ liệu | Ví dụ |
| :---: | :--- | :--- | :--- | :--- |
| **1** | **Deal ID** | `crm.lead.x_deal_id` | Char | `NL56` |
| **2** | **Deal Name** | `crm.lead.name` | Char | `Deal Triển khai ERP` |
| **3** | **Contact** | `crm.lead.partner_id.name` | Char | `Nguyễn Văn Bình` |
| **4** | **Phone** | `crm.lead.phone` / `mobile` | Char | `0988112233` |
| **5** | **Email** | `crm.lead.email_from` | Char | `binh.tran@example.com` |
| **6** | **Amount** | `crm.lead.expected_revenue` | Float | `50000000.0` |
| **7** | **Salesperson** | `crm.lead.user_id.name` | Char | `Marc Demo` |
| **8** | **Event** | `crm.lead.sgt_event` / `x_event` | Char | `AI Summit 2026` |
| **9** | **Event Location** | `crm.lead.sgt_event_location` | Char | `Saigon Exhibition Center` |
| **10** | **Created Date** | `crm.lead.create_date` | Datetime (string) | `2026-09-28 12:00:00` |
| **11** | **Sync Odoo2 Status** | `crm.lead.deal_sync_state` | Selection | `success` / `error` / `not_synced` |

---

## 2. Kiến trúc & Cơ chế Hoạt động

### A. Failure Isolation (Cách ly lỗi 100%)
- Toàn bộ tiến trình enqueue và sync sang Google Sheet được bọc trong các khối `try ... except Exception`.
- Khi Google Sheet gặp sự cố (mất mạng, hết quota 503, sai credentials, lỗi URL Webhook):
  1. Transaction tạo Deal từ Wizard / Form View **vẫn commit thành công 100%**.
  2. Bản ghi trong Queue chuyển sang trạng thái `failed`.
  3. Chi tiết lỗi được lưu vào trường `error_message` và tạo bản ghi lịch sử trong `sgt.deal.gsheet.log`.
  4. Trạng thái Deal hiển thị cảnh báo `GSheet Sync: Failed` trên Form View để nhân viên dễ theo dõi.

### B. Queue Bất đồng bộ & Auto-Retry
- **Model Hàng đợi**: `sgt.deal.gsheet.queue`
  - Các trạng thái: `draft` (Trong hàng đợi) $\rightarrow$ `processing` (Đang xử lý) $\rightarrow$ `done` (Đã đồng bộ) / `failed` (Thất bại).
  - Tự động lưu trữ payload JSON 11 cột để phục vụ retry mà không cần query lại database phức tạp.
- **Auto-Retry Cron Job**:
  - Tên job: `Google Sheet Deal Sync: Process Queue`.
  - Tần suất: Chạy mỗi 5 phút một lần, tự động lọc các bản ghi `failed` hoặc `draft` có `retry_count < 5` để gửi lại.
- **Nút bấm Thủ công**:
  - Nút **"Retry Synchronization"** trực tiếp trên từng bản ghi hàng đợi hoặc trên form CRM Lead.
  - Action hàng loạt: Chọn nhiều Deal trên List View $\rightarrow$ **Action > Sync to Google Sheet**.

---

## 3. Các Chế độ Đồng bộ (Sync Modes)

Cấu hình tại menu **CRM > Configuration > Settings > Google Sheet Deal Sync (Task 13)**:

1. **Mock / Simulator (Mặc định)**:
   - Chạy giả lập nội bộ, không phụ thuộc kết nối Internet hoặc tài khoản GCP.
   - Hỗ trợ cờ kiểm thử `Simulate Failure (Test Mode)` để test khả năng cách ly lỗi và auto-retry.
2. **Google Apps Script Webhook (Khuyên dùng trong thực tế)**:
   - Dùng Google Apps Script gắn với Google Sheet (xem template tại `docs/google_apps_script_template.js`).
   - Cung cấp Webhook URL đơn giản, bảo mật, không cần trả phí GCP hay tạo Service Account phức tạp.
3. **Google Sheets REST API v4**:
   - Sử dụng Google Cloud Service Account JSON Key để gửi trực tiếp đến endpoint `sheets.googleapis.com/v4`.

---

## 4. Kiểm thử Tự động

Chạy kịch bản kiểm thử toàn diện 8 test cases:
```powershell
python c:\Odoo\odoo19_01\addons\sgt_deal_gsheet\tests\test_deal_gsheet_task13.py
```
Kịch bản kiểm thử bao gồm:
1. Tạo Deal hàng loạt bằng Wizard (`sgt.bulk.deal.wizard`) và xác minh tự động ghi log sang Google Sheet.
2. Kiểm tra tính đầy đủ và chính xác của 11 cột dữ liệu monitoring.
3. Kiểm tra tính năng **Failure Isolation** (khi Google Sheet lỗi, Deal vẫn tạo thành công và error được log riêng).
4. Kiểm tra xử lý hàng đợi Queue (`draft` $\rightarrow$ `done`).
5. Kiểm tra cơ chế Manual Retry.
6. Kiểm tra cơ chế Cron Auto-Retry.
7. Kiểm tra tính năng Multi-Select Sync từ CRM List view.
8. Kiểm tra liên kết trạng thái đồng bộ Odoo 2 (`Sync Odoo2 Status`).

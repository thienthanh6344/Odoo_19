# SGT Deal Sync (Task 10) - Đồng bộ Deal đồng thời trên Odoo 1 và Odoo 2

## 1. Giới thiệu tổng quan
Module `sgt_deal_sync` triển khai yêu cầu **Task 10 (SGT LMS)**:
- Tự động đồng bộ Deal (Opportunity) từ **Odoo 1** sang **Odoo 2** qua giao thức **XML-RPC**.
- Gán mã định danh duy nhất: `x_deal_id = NL{ODOO1_LEAD_ID}` (ví dụ: `NL35`).
- **Cơ chế Non-blocking (Không rollback)**: Nếu kết nối Odoo 2 bị lỗi hoặc Odoo 2 từ chối, Deal tại Odoo 1 **vẫn được lưu thành công** (không rollback), trạng thái đồng bộ chuyển sang `error`, lưu chi tiết lỗi và đếm số lần retry (`deal_sync_retry_count`).
- **Nút bấm Thử lại (Retry Sync)**: Cho phép người dùng thử lại ngay trên form Deal hoặc thực hiện hàng loạt trên danh sách Deals.
- **Hàng đợi tự động (Cron Queue)**: Tác vụ định kỳ tự động quét và thử lại các Deals bị lỗi đồng bộ.

---

## 2. Luồng hoạt động (Architecture & Flow)
1. **Tạo Deal Local trên Odoo 1**:
   - Khi Deal được tạo (từ Wizard Bulk Contacts ở Task 9 hoặc tạo trực tiếp trong CRM), Odoo 1 tạo Deal thành công và sinh `id`.
   - Hệ thống tự động gán `x_deal_id = f"NL{lead.id}"`.
2. **Đồng bộ sang Odoo 2**:
   - Lấy cấu hình kết nối từ `sgt.remote.odoo`.
   - Đảm bảo Odoo 2 có các trường `x_deal_id`, `x_event`, `x_event_location` (tự động tạo qua `ir.model.fields` nếu thiếu).
   - Tự động tìm kiếm hoặc liên kết Contact tương ứng trên Odoo 2 theo Phone / Email / Name.
   - Kiểm tra `crm.lead` trên Odoo 2 theo `x_deal_id`:
     - Nếu đã có: Cập nhật (write) Deal trên Odoo 2.
     - Nếu chưa có: Tạo mới (create) Deal trên Odoo 2 với `x_deal_id`.
3. **Xử lý thành công**:
   - Cập nhật Odoo 1: `deal_sync_state = 'success'`, `remote_deal_id = {id_odoo2}`, `deal_sync_last_attempt = now`, `deal_sync_last_error = False`.
   - Ghi log vào `sgt.deal.sync.log`.
4. **Xử lý lỗi (Failure & Isolation)**:
   - Toàn bộ thao tác XML-RPC được bao bọc trong `try...except`.
   - Khi có lỗi (Odoo 2 tắt, sai mật khẩu, timeout, lỗi dữ liệu):
     - Giao dịch Odoo 1 **KHÔNG ROLLBACK**.
     - Cập nhật Odoo 1: `deal_sync_state = 'error'`, `deal_sync_last_error = {thông tin lỗi}`, `deal_sync_retry_count += 1`.
     - Ghi log lỗi vào `sgt.deal.sync.log`.
5. **Thử lại (Retry Sync)**:
   - **Thủ công trên Form**: Bấm nút **Retry Sync Deal Odoo 2**.
   - **Thủ công hàng loạt trên List**: Chọn các Deals -> Action -> **Retry Sync to Odoo 2**.
   - **Tự động qua Cron**: Tác vụ nền chạy mỗi 15 phút quét các Deals lỗi có `deal_sync_retry_count < 10` để tự động đồng bộ lại.

---

## 3. Cấu trúc trường dữ liệu
### Trên Odoo 1 (`crm.lead`):
- `x_deal_id`: Mã Deal dạng `NL{id}` (Char, Indexed, Readonly).
- `deal_sync_state`: Trạng thái đồng bộ (`not_synced`, `success`, `error`).
- `deal_sync_last_attempt`: Thời gian thử đồng bộ gần nhất (Datetime).
- `deal_sync_last_error`: Nội dung lỗi chi tiết nếu đồng bộ thất bại (Text).
- `deal_sync_retry_count`: Số lần đã thử lại (Integer).
- `remote_deal_id`: ID của Deal tương ứng trên Odoo 2 (Integer).
- `deal_sync_log_ids`: Lịch sử các lần đồng bộ (`sgt.deal.sync.log`).

### Trên Odoo 2 (`crm.lead`):
- `x_deal_id`: Lưu mã `NL{ODOO1_LEAD_ID}` từ Odoo 1.
- `name`: Tên Deal.
- `type`: `opportunity`.
- `expected_revenue`: Doanh thu dự kiến (Amount).
- `description`: Ghi chú (Notes).
- `partner_id`: Khách hàng liên kết trên Odoo 2.
- `x_event`: Sự kiện tham gia.
- `x_event_location`: Địa điểm sự kiện.

---

## 4. Kiểm thử & Demo
Xem file kiểm thử tự động tại `tests/test_deal_sync_task10.py`.

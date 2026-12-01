# SGT Contact Sync (Odoo 19)

Addon này chạy trên **Odoo 1**. Trên Lead form, nút **Tạo Contact Odoo 1 & Odoo 2** lấy `name`, `contact_name`, `phone`, `mobile`, và `email_from` của Lead để đồng bộ Contact (`res.partner`) ở cả hai Odoo, đồng thời đồng bộ đầy đủ toàn bộ 20 trường tùy chỉnh (Custom Fields) từ Lead Odoo 1 sang Contact Odoo 2.

## Cấu hình bắt buộc

1. Đăng nhập Odoo 1 bằng tài khoản quản trị.
2. Vào **CRM → Configuration → Odoo 2 Configuration**.
3. Tạo đúng một cấu hình đang hoạt động:
   - URL: `http://host.docker.internal:8071` hoặc `http://odoo2:8069` (URL kết nối giữa 2 container/host)
   - Database: `odoo_02`
   - Login và Password: tài khoản Odoo 2 có quyền đọc/tạo/sửa Contacts.
   - Timeout: 10 giây hoặc giá trị phù hợp.
4. Chỉ System Administrator nhìn/sửa được cấu hình và mật khẩu. Không có URL, database hay mật khẩu nào bị hard-code trong addon.

## Quy tắc đồng bộ (Task 6 & Task 7)

- **Thông tin cơ bản**: Cần Phone và tên Contact (ưu tiên `contact_name`, nếu trống dùng tiêu đề Lead).
- **Trạng thái & Chống trùng**: Tìm chính xác theo Phone tại từng Odoo. Không có Contact thì tạo; có đúng một Contact thì cập nhật các giá trị Lead không trống mà không làm thay đổi Remote Contact ID.
- **Trường tùy chỉnh (Task 7)**:
  - Chỉ gửi các trường tùy chỉnh từ Lead Odoo 1 tới Contact Odoo 2 (`res.partner`).
  - Hỗ trợ các kiểu dữ liệu vô hướng: `char`, `text`, `html`, `integer`, `float`, `boolean`, `date`, `datetime`, `selection`.
  - Kiểm tra kiểu dữ liệu giữa nguồn (Odoo 1) và đích (Odoo 2) qua XML-RPC `fields_get`. Chỉ ghi khi kiểu dữ liệu trùng khớp.
  - **Tự động tạo trường tùy chỉnh trên Odoo 2 nếu thiếu (theo yêu cầu Col 9)**: Khi phát hiện trường tùy chỉnh đích (bắt đầu bằng `x_`) chưa tồn tại trên `res.partner` của Odoo 2, addon sẽ tự động gọi XML-RPC tạo trường mới trong `ir.model.fields` trên Odoo 2 rồi lưu dữ liệu ngay lập tức, không cần cấu hình thủ công.
  - Trường không tương thích kiểu dữ liệu hoặc kiểu quan hệ (`many2one`, `many2many`) chưa có quy tắc chuyển đổi sẽ được ghi log cảnh báo (`_logger.warning`) và tự động bỏ qua; **không làm gián đoạn việc đồng bộ các trường hợp lệ**.

## Bảng Đầy Đủ 20 Cặp Mapping Trường Tùy Chỉnh (Task 7)

Toàn bộ 20 cặp trường đã được khai báo trên model, tạo cột trong CSDL, cấu hình hiển thị trên giao diện người dùng và kiểm thử đồng bộ thực tế thành công:

| STT | Nguồn Odoo 1 (`crm.lead`) | Đích Odoo 2 (`res.partner`) | Kiểu dữ liệu | Trạng thái thực tế |
|:---:|---|---|:---:|:---:|
| 1 | `x_firstname` | `x_custome_fields_firstname` | `char` | **Đã có & Đồng bộ OK** |
| 2 | `x_lastname` | `x_custome_fields_lastname` | `char` | **Đã có & Đồng bộ OK** |
| 3 | `x_mobilephone` | `x_custome_fields_mobilephone` | `char` | **Đã có & Đồng bộ OK** |
| 4 | `x_jobtitle` | `x_custome_fields_jobtitle` | `char` | **Đã có & Đồng bộ OK** |
| 5 | `x_website` | `x_website` | `char` | **Đã có & Đồng bộ OK** |
| 6 | `x_salutation` | `x_custome_fields_salutation` | `char` | **Đã có & Đồng bộ OK** |
| 7 | `x_country` | `x_custome_fields_sgt_country` | `char` | **Đã có & Đồng bộ OK** |
| 8 | `x_getfly_id` | `x_id` | `char` | **Đã có & Đồng bộ OK** |
| 9 | `x_notes` | `x_custome_fields_notes` | `text` | **Đã có & Đồng bộ OK** |
| 10 | `x_product_category` | `x_custome_fields_product_category` | `char` | **Đã có & Đồng bộ OK** |
| 11 | `x_product_details` | `x_custome_fields_product_details` | `text` | **Đã có & Đồng bộ OK** |
| 12 | `x_fb_industry` | `x_custome_fields_fb_industry` | `char` | **Đã có & Đồng bộ OK** |
| 13 | `x_url_zalo_group` | `x_custome_fields_url_zalo_group` | `char` | **Đã có & Đồng bộ OK** |
| 14 | `x_url_whatsapp_group` | `x_custome_fields_url_whatsapp_group` | `char` | **Đã có & Đồng bộ OK** |
| 15 | `x_url_fb_profile` | `x_custome_fields_url_fb_profile` | `char` | **Đã có & Đồng bộ OK** |
| 16 | `x_type_contact` | `x_custome_fields_type_contact` | `char` | **Đã có & Đồng bộ OK** |
| 17 | `BD` | `x_expo` | `char` | **Đã có & Đồng bộ OK** |
| 18 | `x_event` | `x_custome_fields_event` | `char` | **Đã có & Đồng bộ OK** |
| 19 | `x_event_location` | `x_custome_fields_event_location` | `char` | **Đã có & Đồng bộ OK** |
| 20 | `x_email_report` | `x_custome_fields_email_report` | `char` | **Đã có & Đồng bộ OK** |

## Giao diện người dùng (UI)

- **Odoo 1 (`crm.lead`)**: Tab **"Đồng bộ Contact"** chia thành 3 nhóm trực quan:
  - *Thông tin tùy chỉnh Contact*: First Name, Last Name, Salutation, Job Title, Mobile Phone (Custom), Country, Website, Type Contact, Getfly ID, BD, Event, Event Location, Email Report, FB Industry, Product Category, URL Zalo Group, URL WhatsApp Group, URL FB Profile.
  - *Chi tiết & Ghi chú*: Product Details, SGT Notes.
  - *Trạng thái đồng bộ Odoo 2*: Trạng thái, Lần thử cuối, ID Contact Odoo 2, Chi tiết lỗi (nếu có), Danh sách log lịch sử.
- **Odoo 2 (`res.partner`)**: Tab **"Thông tin SGT (Custom Fields)"** hiển thị đầy đủ 20 trường tương ứng để nhân viên kiểm tra hoặc chỉnh sửa trực tiếp.

## Lệnh Kiểm Thử & Kiểm Tra SQL

### Running Python Test Suite
Chạy script kiểm thử tự động toàn diện 20 trường tùy chỉnh:

```powershell
python C:\Odoo\odoo19_01\addons\sgt_contact_sync\tests\test_contact_sync_task7.py
```

### Đối chiếu dữ liệu bằng SQL (PostgreSQL)

**Trên Odoo 1 (`odoo_01`):**
```sql
SELECT id, name, phone, x_firstname, x_lastname, x_mobilephone, x_jobtitle, "BD", x_event, remote_sync_state, remote_partner_id FROM crm_lead WHERE phone='+84 98 888 77 66';
```

**Trên Odoo 2 (`odoo_02`):**
```sql
SELECT id, name, phone, x_custome_fields_firstname, x_custome_fields_lastname, x_custome_fields_mobilephone, x_custome_fields_jobtitle, x_expo, x_custome_fields_event FROM res_partner WHERE phone='+84 98 888 77 66';
```

## Cài hoặc nâng cấp Addon

Khi cập nhật mã, chạy lệnh nâng cấp từ container Odoo 1:

```powershell
docker exec -t odoo19_01-odoo-1 odoo -d odoo_01 --db_host db -r odoo -w Db01_ThayBangMatKhauMoi123 -u sgt_contact_sync --stop-after-init
docker restart odoo19_01-odoo-1
```

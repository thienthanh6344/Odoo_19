# SGT Google Sheet CRM Queue Importer (`sgt_gsheet_importer`)

Addon Odoo 19 phục vụ **Task 14 trong file SGT_LMS.xlsx**:
> **Bối cảnh**: Dùng Google Sheet làm Message Queue / Ingestion Queue để nhập Deal vào CRM Odoo.  
> **Yêu cầu bắt buộc**:
> 1. Chỉ đọc các dòng có trạng thái `NEW`.
> 2. Tuân thủ nghiêm ngặt State Machine chuyển tiếp trạng thái: `NEW` $\rightarrow$ `PROCESSING` $\rightarrow$ `DONE` hoặc `ERROR`.
> 3. Không xử lý cùng một dòng 2 lần (Khóa dòng chống xung đột & Idempotency tuyệt đối).  
> **Yêu cầu nâng cao**:
> - Khóa dòng bằng trạng thái `PROCESSING`.
> - Trường `retry_count` và quản lý retry tối đa $N$ lần cho các dòng bị `ERROR`.
> - Tự động đối soát và khớp Contact (`res.partner`) theo Phone / Email.
> - Tự động đồng bộ Deal sang Odoo 2 (thông qua Task 10).

---

## 1. Cấu trúc 12 Cột trong Google Sheet Queue

| Cột | Tên Cột | Bắt buộc | Mô tả |
| :---: | :--- | :---: | :--- |
| **A** | **Row ID** | Có | Idempotency Key / Mã định danh duy nhất (ví dụ `GSQ-001`) |
| **B** | **Status** | Có | `NEW`, `PROCESSING`, `DONE`, `ERROR` |
| **C** | **Deal Name** | **Có** | Tên cơ hội kinh doanh cần tạo |
| **D** | **Contact Name** | Không | Tên đối tác / khách hàng |
| **E** | **Phone** | Không | Số điện thoại |
| **F** | **Email** | Không | Email khách hàng |
| **G** | **Event** | Không | Tên sự kiện / Chiến dịch |
| **H** | **Amount** | Không | Doanh thu dự kiến |
| **I** | **Retry Count** | Hệ thống | Số lần thử lại (tự động tăng khi gặp lỗi) |
| **J** | **Odoo Deal ID** | Hệ thống | Mã Deal Odoo sau khi tạo (ví dụ `NL85`) |
| **K** | **Processed At** | Hệ thống | Thời điểm xử lý dòng |
| **L** | **Error Details** | Hệ thống | Chi tiết thông báo lỗi nếu thất bại |

---

## 2. Quy trình Xử lý Hàng đợi (Queue State Machine)

```mermaid
stateDiagram-v2
    [*] --> NEW: Thêm dòng từ Web / Nhân viên
    NEW --> PROCESSING: Worker đọc & Lock dòng
    PROCESSING --> DONE: Tạo CRM Deal thành công
    PROCESSING --> ERROR: Thiếu deal_name hoặc lỗi xác thực
    ERROR --> PROCESSING: Cron / Retry khi retry_count < max_retries
    ERROR --> [*]: Vượt quá max_retries (Dừng)
    DONE --> [*]: Hoàn tất & Ghi nhận NL-ID
```

1. **Giai đoạn Lock**: Khi worker nhận dòng `NEW`, lập tức cập nhật trạng thái thành `PROCESSING`. Điều này ngăn các tiến trình worker khác xử lý đồng thời.
2. **Kiểm tra Idempotency**: Tra cứu trong `crm.lead` xem đã tồn tại Deal có `x_gsheet_row_id == Row ID` hay chưa. Nếu đã tồn tại, đánh dấu ngay là `DONE` trên Sheet và bỏ qua bước tạo mới.
3. **Phân giải Đối tác (Contact Matching)**: Tìm kiếm `res.partner` theo Email hoặc Phone. Nếu chưa có, tự động tạo mới Contact để liên kết với Deal.
4. **Tạo Deal Odoo**: Tạo bản ghi `crm.lead` (`type='opportunity'`). Addon Task 10 sẽ tự động gán `x_deal_id = 'NL...'` và đồng bộ sang Odoo 2.
5. **Cập nhật Trạng thái Cuối**:
   - Nếu thành công: Sheet cập nhật `Status = 'DONE'`, điền `Odoo Deal ID` và `Processed At`.
   - Nếu lỗi: Sheet cập nhật `Status = 'ERROR'`, tăng `Retry Count += 1`, ghi chi tiết lỗi vào `Error Details`.

---

## 3. Chế độ Kiểm thử & Vận hành

Cấu hình tại menu **CRM > Configuration > Settings > Google Sheet CRM Ingestion Queue (Task 14)**:
- **Mock / Simulator Mode**: Lưu trạng thái hàng đợi giả lập, cho phép kiểm thử tự động offline 100%.
- **Google Apps Script Webhook**: Triển khai mã nguồn từ `docs/google_apps_script_queue_template.js` lên Google Sheet.

---

## 4. Kiểm thử Tự động

Chạy kịch bản kiểm thử toàn diện:
```powershell
python c:\Odoo\odoo19_01\addons\sgt_gsheet_importer\tests\test_gsheet_importer_task14.py
```
Kịch bản kiểm thử bao gồm:
1. Đọc và lọc chính xác các dòng có trạng thái `NEW`.
2. Chuyển tiếp trạng thái chuẩn: `NEW` $\rightarrow$ `PROCESSING` $\rightarrow$ `DONE`.
3. Kiểm tra tính năng Idempotency / Concurrency Lock (không xử lý cùng 1 dòng 2 lần).
4. Xử lý dòng lỗi thiếu dữ liệu (`deal_name` rỗng): chuyển sang `ERROR`, tăng `retry_count`, ghi log lỗi.
5. Kiểm tra cơ chế tự động thử lại (Retry) khi `retry_count < max_retries`.
6. Khớp hoặc tạo đối tác (`res.partner`) tự động từ Phone/Email.
7. Tích hợp tự động sinh `x_deal_id` (NL-ID) và đồng bộ Odoo 2 (Task 10).
8. Khởi chạy Cron job tự động quét queue định kỳ.

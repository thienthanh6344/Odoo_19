# SGT Attachment API (Task 12) - Upload Screenshot từ Ứng dụng ngoài vào Odoo Deal

## 1. Giới thiệu tổng quan
Module `sgt_attachment_api` triển khai yêu cầu **Task 12 (SGT LMS)**:
- Cung cấp REST API endpoint nhận ảnh base64 từ ứng dụng ngoài (Mobile App, Webhook Facebook/Zalo/TikTok, Portal, v.v.) và gắn trực tiếp vào Deal trong CRM (`crm.lead`).
- **Validate Base64**: Kiểm tra tính hợp lệ của chuỗi mã hóa base64 và hỗ trợ cả định dạng Data URL (`data:image/png;base64,...`).
- **Kiểm tra dung lượng**: Từ chối file rỗng (0 bytes) và file vượt quá giới hạn tối đa (15MB).
- **Kiểm tra định dạng ảnh (MIME Type & Integrity)**: Dùng thư viện Pillow (PIL) để phân tích binary thực tế, phát hiện ảnh lỗi hoặc file giả mạo định dạng.
- **Tự động nén & Resize ảnh (Bonus Feature)**: Thu nhỏ ảnh vượt quá kích thước chuẩn (mặc định 1920px) bằng thuật toán LANCZOS và nén tối ưu dung lượng trước khi lưu.
- **Chuẩn hóa tên file (`filename theo chuẩn`)**: Đặt tên file theo quy chuẩn an toàn: `deal_{lead_id}_{timestamp}_{sanitized_name}`.
- **Tạo `ir.attachment` & Gắn Chatter**: Tạo bản ghi đính kèm liên kết trực tiếp vào `crm.lead`, đồng thời tự động gửi thông báo kèm ảnh vào Chatter của Deal.
- **Giao diện Odoo**: Nút đếm **Screenshots** (Stat button) trên Form Deal để quản lý và xem nhanh toàn bộ ảnh đính kèm.

---

## 2. Đặc tả REST API: `POST /api/crm/deal/attachment`
- **Endpoints hỗ trợ**:
  - `POST /api/crm/deal/attachment`
  - `POST /deal/attachment/upload`
- **Method**: `POST`, `OPTIONS`
- **Headers**:
  - `Content-Type: application/json`
  - `X-API-Key: sgt_secret_api_key_2026` (hoặc `Authorization: Bearer sgt_secret_api_key_2026`)

### Payload JSON mẫu:
```json
{
  "lead_id": 53,
  "image_base64": "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mNk+M9QDwADhgGAWjR9awAAAABJRU5ErkJggg==",
  "filename": "screenshot_chuyen_khoan.png",
  "description": "Ảnh chụp màn hình ủy nhiệm chi ngân hàng",
  "auto_compress": true,
  "max_dimension": 1920,
  "quality": 85
}
```

### Phản hồi thành công (`201 Created`):
```json
{
  "status": "success",
  "attachment_id": 142,
  "lead_id": 53,
  "deal_name": "Facebook Lead - Khách hỏi Fanpage",
  "x_deal_id": "NL53",
  "filename": "deal_53_20260928_192000_screenshot_chuyen_khoan.png",
  "mimetype": "image/png",
  "file_size": 8540,
  "original_size": 65400,
  "compressed": true,
  "dimensions": {
    "width": 1200,
    "height": 800
  },
  "download_url": "/web/content/142?download=true",
  "message": "Screenshot uploaded and attached to Deal successfully"
}
```

---

## 3. Các mã lỗi kiểm tra (Validation Codes)
- `400 MISSING_LEAD_ID`: Chưa truyền ID của Deal.
- `404 DEAL_NOT_FOUND`: Deal với ID hoặc `x_deal_id` không tồn tại trong CRM.
- `400 MISSING_IMAGE_DATA`: Chưa truyền chuỗi `image_base64`.
- `400 INVALID_BASE64`: Dữ liệu base64 bị hỏng hoặc không giải mã được.
- `400 EMPTY_FILE`: File ảnh sau khi giải mã có kích thước 0 byte.
- `413 FILE_TOO_LARGE`: Dung lượng file vượt quá giới hạn 15MB.
- `400 INVALID_IMAGE`: Nội dung không phải là file ảnh hợp lệ.
- `400 UNSUPPORTED_IMAGE_TYPE`: Định dạng ảnh không được hỗ trợ (chỉ hỗ trợ JPEG, PNG, WEBP, GIF, BMP).
- `401 UNAUTHORIZED`: Thiếu hoặc sai API Key.

---

## 4. Kiểm thử tự động
Xem file kiểm thử tự động tại `tests/test_attachment_api_task12.py`.

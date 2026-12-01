# SGT Social CRM Deal (Task 11) - Lưu thông tin khách hàng Facebook/TikTok vào CRM

## 1. Giới thiệu tổng quan
Module `sgt_social_deal` triển khai yêu cầu **Task 11 (SGT LMS)**:
- Bổ sung 6 trường thông tin mạng xã hội vào CRM Lead (`crm.lead`).
- Cung cấp REST API endpoint: `POST /social_deal/create` để các ứng dụng webhook/middleware từ Facebook Lead Ads, Messenger, TikTok Lead Generation gọi trực tiếp vào Odoo.
- **Xác thực bảo mật**: Kiểm tra API Key qua Header `X-API-Key` hoặc `Authorization: Bearer <key>`.
- **Hỗ trợ CORS**: Đầy đủ Header CORS và xử lý yêu cầu preflight `OPTIONS` để có thể gọi từ web app / single-page apps.
- **Tự động đối soát Contact**: Tự động tìm kiếm Contact đã có theo Số điện thoại / Email / Tên mạng xã hội, hoặc tự động tạo mới Contact trong Odoo.
- **Tương thích hoàn hảo với Task 10**: Khi Deal được tạo qua API, hệ thống tự động sinh `x_deal_id = NL{id}` và đồng bộ sang Odoo 2.

---

## 2. Danh sách trường dữ liệu mạng xã hội
Trên model `crm.lead`:
- `x_social_platform`: Nền tảng (`facebook`, `tiktok`, `other`).
- `x_social_profile_name`: Tên tài khoản / người dùng trên mạng xã hội.
- `x_social_profile_url`: Đường dẫn trang cá nhân của khách hàng.
- `x_social_post_url`: Đường dẫn bài viết, quảng cáo hoặc video mà khách hàng tương tác.
- `x_social_page_url`: Đường dẫn Fanpage hoặc kênh TikTok của doanh nghiệp.
- `x_social_post_text`: Nội dung bình luận, tin nhắn hoặc câu hỏi từ khách hàng.

---

## 3. Đặc tả REST API: `POST /social_deal/create`
- **URL**: `http://127.0.0.1:8070/social_deal/create`
- **Method**: `POST`
- **Headers**:
  - `Content-Type: application/json`
  - `X-API-Key: sgt_secret_api_key_2026` (hoặc `Authorization: Bearer sgt_secret_api_key_2026`)

### Payload JSON mẫu:
```json
{
  "platform": "facebook",
  "profile_name": "Nguyễn Hoàng Nam",
  "profile_url": "https://facebook.com/nam.nguyen.12345",
  "post_url": "https://facebook.com/sgtedu/posts/99887766",
  "page_url": "https://facebook.com/sgtedu",
  "post_text": "Tư vấn cho mình gói dịch vụ ERP và CRM nhé shop!",
  "name": "Facebook Lead - Khách hỏi Messenger",
  "phone": "0912345678",
  "email": "nam.nguyen@example.com",
  "expected_revenue": 20000000.0,
  "notes": "Khách tương tác từ chiến dịch Ads tháng 9",
  "event": "Workshop Chuyển Đổi Số",
  "event_location": "Hà Nội"
}
```

### Phản hồi thành công (`201 Created`):
```json
{
  "status": "success",
  "lead_id": 52,
  "deal_name": "Facebook Lead - Khách hỏi Messenger",
  "x_deal_id": "NL52",
  "partner_id": 18,
  "partner_name": "Nguyễn Hoàng Nam",
  "social_platform": "facebook",
  "remote_deal_id": 28,
  "deal_sync_state": "success",
  "message": "Social CRM Deal created successfully"
}
```

---

## 4. Ví dụ cURL
```bash
curl -X POST http://127.0.0.1:8070/social_deal/create \
  -H "Content-Type: application/json" \
  -H "X-API-Key: sgt_secret_api_key_2026" \
  -d '{
    "platform": "tiktok",
    "profile_name": "hoang.tiktok",
    "profile_url": "https://tiktok.com/@hoang.tiktok",
    "post_url": "https://tiktok.com/@sgtedu/video/73829102",
    "post_text": "Khóa học này học online hay offline vậy ạ?",
    "phone": "0933221100"
  }'
```

---

## 5. Kiểm thử tự động
Xem file kiểm thử tự động tại `tests/test_social_deal_task11.py`.

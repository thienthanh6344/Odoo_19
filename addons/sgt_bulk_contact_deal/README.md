# Task 9 — Addon tạo Deal từ danh sách Contact

Addon Odoo 19 `sgt_bulk_contact_deal` được cài trên Odoo 1 (`odoo_01`).

## Dùng trên giao diện

1. Mở **Contacts**, chuyển sang danh sách và chọn nhiều Contact bằng ô đánh dấu.
2. Chọn **Action → Create CRM Deals**.
3. Wizard hiển thị các Contact đã chọn. Nhập Deal Name, Amount, Notes (có thể để trống), Event, Event Location. Source mặc định là **Contact bulk wizard**; có thể chọn nguồn khác.
4. Bấm **Create Deals**. Odoo mở danh sách đúng các Deal vừa tạo.
5. Mở từng Deal để kiểm tra Contact, Expected Revenue, Notes, Event, Event Location và Source.

Mỗi Contact được chọn tạo đúng một `crm.lead` loại `opportunity`, liên kết qua `partner_id`. Nếu đã có Deal loại opportunity với cùng Contact và Event, wizard báo trùng trước khi tạo bất kỳ Deal mới nào. Amount âm và các trường bắt buộc trống cũng bị từ chối.

Notes được ghi vào `description` của CRM và cả `x_notes` nếu database đã có trường tùy chỉnh này.

## Cài / nâng cấp

Từ `C:\Odoo\odoo19_01`:

```powershell
docker compose exec -T odoo /entrypoint.sh odoo -d odoo_01 -i sgt_bulk_contact_deal --stop-after-init
docker compose restart odoo
```

Đổi `-i` thành `-u` khi nâng cấp phiên bản đã cài. Không cần cài addon trên Odoo 2.

## Gợi ý ảnh demo

- Danh sách Contacts có ít nhất hai dòng được chọn và menu Action.
- Wizard đã nhập đủ trường.
- Danh sách Deals vừa tạo.
- Form Deal thể hiện Contact, Amount, Source, Event, Event Location.
- Thử lại cùng Event và Contact để thấy cảnh báo trùng.

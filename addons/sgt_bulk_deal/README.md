# Task 9 - Tạo Deal hàng loạt từ Contacts

`sgt_bulk_deal` là addon Odoo 19 độc lập để tạo CRM Opportunity cho nhiều Contact đã chọn trong Contacts.

## Chức năng

1. Mở **Contacts** ở dạng danh sách và chọn một hoặc nhiều Contact.
2. Chọn **Action → Tạo Deal hàng loạt**.
3. Nhập Deal Name, Expected Revenue, Notes, Event, Event Location và Source.
4. Chọn **Create Deals**.
5. Addon tạo một `crm.lead` loại `opportunity` cho mỗi Contact chưa có Opportunity trùng Contact + Event.
6. Odoo thông báo các Contact bị bỏ qua do trùng và mở danh sách các Deal vừa tạo.

Tên Deal được tạo theo mẫu `Deal Name - Contact Name` để dễ nhận biết.

## Chống trùng theo Contact + Event

Trước khi tạo, wizard tìm Opportunity có cùng `partner_id` và Event. Trong database hiện tại, addon kiểm tra runtime các field Event đã xác minh là `x_event` và `sgt_event`; chỉ field nào đang thật sự tồn tại và có kiểu text mới được dùng. Nếu một field custom không tồn tại, addon không truy cập field đó.

Khi có cả hai field, addon ghi Event/Event Location vào cả hai để dữ liệu tương thích với các addon đang cài. Contact đã có Deal trùng bị bỏ qua, còn Contact khác trong cùng lần chạy vẫn được tạo Deal. Nếu tất cả đều trùng, wizard hiển thị thông báo rõ ràng và không tạo Deal mới.

## Cấu trúc addon

```text
sgt_bulk_deal/
├── __init__.py
├── __manifest__.py
├── data/
│   └── server_action.xml
├── security/
│   └── ir.model.access.csv
├── wizard/
│   ├── __init__.py
│   ├── bulk_deal_wizard.py
│   └── bulk_deal_wizard_views.xml
└── README.md
```

## Cài hoặc nâng cấp trên Windows

Mở PowerShell tại `C:\Odoo\odoo19_01`.

```powershell
docker compose ps
docker compose exec -T odoo /entrypoint.sh odoo -d odoo_01 -i sgt_bulk_deal --stop-after-init
docker compose restart odoo
```

Nếu addon đã được cài, thay `-i sgt_bulk_deal` bằng `-u sgt_bulk_deal`.

## Cách test

1. Chọn ba Contact trong Contacts.
2. Mở **Action → Tạo Deal hàng loạt**.
3. Nhập `Tư vấn hội chợ SGT 2026` cho Deal Name và cùng một Event.
4. Nhấn **Create Deals**.
5. Kiểm tra danh sách kết quả có đúng ba Opportunity, mỗi Deal có đúng Contact, Expected Revenue, Source, Notes, Event và Event Location.
6. Lặp lại với cùng ba Contact và Event. Không có Deal mới được tạo; wizard báo tất cả Contact đã có Opportunity cho Event này.

## Kiểm tra PostgreSQL

Sau khi tạo Deal, chạy:

```powershell
docker compose exec -T db psql -U odoo -d odoo_01 -c "SELECT id, name, partner_id, expected_revenue, type, create_date, x_event, x_event_location, sgt_event, sgt_event_location FROM crm_lead ORDER BY id DESC LIMIT 10;"
```

Nếu một trong các field Event custom đã được gỡ khỏi database, bỏ field đó khỏi câu lệnh SQL.

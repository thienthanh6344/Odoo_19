# SGT Customer Journey Tracking (`sgt_customer_journey`)

**Odoo 19 Enterprise Addon**  
**Version:** `19.0.1.0.0`  
**Category:** `Sales/CRM`  
**License:** `LGPL-3`  

---

## 1. Giới thiệu tổng quan

Module `sgt_customer_journey` được thiết kế nhằm theo dõi và phân tích toàn diện toàn bộ vòng đời hành trình của khách hàng qua từng điểm chạm:

$$\text{Lead} \longrightarrow \text{Contact} \longrightarrow \text{Deal} \longrightarrow \text{Sale} \longrightarrow \text{Invoice} \longrightarrow \text{Repeat Purchase}$$

Module cung cấp:
- Ghi nhận sự kiện tự động theo thời gian thực (Zero-Manual-Input).
- Cơ chế chống trùng lặp sự kiện chặt chẽ (`duplicate_key`).
- Tính toán thời lượng chuyển tiếp giữa các bước (`duration_from_previous`).
- Tự động phát hiện điểm nghẽn (`Bottleneck Stage Detection`).
- Tích hợp Contact: Smart Button & Tab "Customer Journey" chi tiết.
- Dashboard tương tác OWL 2 & Chart.js với Funnel, biểu đồ độ trễ, phân bổ mua lại và timeline tương tác.

---

## 2. Mô hình dữ liệu & Trường thông tin

### Model chính: `sgt.customer.journey`
- `name`: Tên sự kiện (tự động tính).
- `customer_id`: Liên kết tới `res.partner`.
- `stage`: Giai đoạn (`lead`, `contact`, `deal`, `sale`, `invoice`, `repeat_purchase`).
- `event_type`: Loại sự kiện (`created`, `converted`, `won`, `lost`, `confirmed`, `invoice_created`, `invoice_paid`, `repeat_purchase`).
- `record_model` & `record_id`: Nguồn gốc bản ghi (`crm.lead`, `sale.order`, `account.move`).
- `record_name`: Mã chứng từ (ví dụ `SO001`, `INV/2026/0001`).
- `datetime`: Thời điểm xảy ra sự kiện.
- `user_id`: Người dùng thực hiện thao tác.
- `salesperson_id` & `team_id`: Nhân viên bán hàng & Đội ngũ kinh doanh.
- `source_id` & `campaign_id`: Nguồn UTM & Chiến dịch tiếp thị.
- `amount`: Giá trị giao dịch (doanh thu / giá trị kỳ vọng).
- `is_repeat_purchase`: Đánh dấu khách hàng quay lại mua tiếp.
- `purchase_number`: Số thứ tự lần mua hàng (1 = đơn đầu, 2, 3... = repeat).
- `previous_event_id`: Sự kiện liền trước của khách hàng.
- `duration_from_previous`: Số ngày chuyển tiếp từ sự kiện trước.
- `duration_display`: Hiển thị số ngày / giờ trực quan.
- `duplicate_key`: Khóa chống trùng lặp: `<customer_id>_<event_type>_<record_model>_<record_id>`.

---

## 3. Cơ chế kích hoạt tự động (Automatic Triggers)

1. **Lead Created**: Khi tạo Lead mới trong CRM (có gắn thông tin liên hệ).
2. **Contact Converted**: Khi Lead được gán thông tin hoặc chuyển thành Contact chính thức.
3. **Deal Created**: Khi Lead chuyển thành Opportunity (Deal).
4. **Deal Won**: Khi Deal đạt trạng thái Thắng (`is_won` hoặc `action_set_won`).
5. **Deal Lost**: Khi Deal bị hủy hoặc chuyển sang Lost (`action_set_lost`).
6. **Sale Confirmed**: Khi Đơn bán hàng (`sale.order`) đầu tiên được xác nhận (`purchase_number=1`, `is_repeat=False`).
7. **Repeat Purchase**: Khi Đơn bán hàng thứ 2, 3... được xác nhận (`purchase_number>=2`, `is_repeat=True`).
8. **Invoice Created**: Khi Hóa đơn khách hàng (`out_invoice`) được phát hành / ghi sổ (`action_post`).
9. **Invoice Paid**: Khi Hóa đơn khách hàng được thanh toán đầy đủ (`payment_state in ('paid', 'in_payment')`).

---

## 4. Tích hợp giao diện Contact (`res.partner`)

Trên form Khách hàng:
- **Stat Button "Journey"**: Thể hiện tổng số sự kiện trong hành trình, click mở view chi tiết.
- **Tab "Customer Journey"**:
  - Tóm tắt: Giai đoạn hiện tại (`journey_stage`), Số lần mua lại (`repeat_purchase_count`), Tổng thời gian đồng hành (`journey_total_duration_display`), Ngày đầu tiên tiếp xúc (`journey_first_contact`), Hoạt động mới nhất (`journey_last_activity`).
  - Danh sách Milestone Timeline Feed đầy đủ với nút mở trực tiếp chứng từ gốc (`action_open_record`).

---

## 5. Dashboard phân tích hành trình khách hàng

Dashboard tương tác hiện đại được xây dựng hoàn toàn trên OWL 2 & Chart.js:
1. **6 Thẻ KPI**:
   - Tracked Customers (Tổng khách hàng được theo dõi)
   - Active Journeys (Hành trình đang hoạt động)
   - Won Customers (Khách hàng đã chốt deal thành công)
   - Repeat Rate (%) & Khách hàng mua lại
   - Avg Journey Time (Thời gian hành trình trung bình)
   - Bottleneck Stage (Điểm nghẽn lớn nhất và thời gian trễ trung bình)
2. **Banner Cảnh báo Bottleneck**:
   - Nêu rõ bước chuyển tiếp có độ trễ lớn nhất và đề xuất giải pháp tối ưu.
3. **End-to-End Funnel**:
   - Tiến trình 6 bước trực quan: Lead $\to$ Contact $\to$ Deal $\to$ Sale $\to$ Invoice $\to$ Repeat Purchase kèm số lượng và tỷ lệ chuyển đổi.
4. **Biểu đồ Chart.js**:
   - Biểu đồ cột: Thời gian trễ trung bình theo từng bước (Lead $\to$ Contact, Contact $\to$ Deal, Deal $\to$ Sale, Sale $\to$ Invoice, Invoice $\to$ Repeat Purchase).
   - Biểu đồ Doughnut: Phân bổ khách hàng theo số lần mua (1, 2, 3, 4+ lần).
   - Biểu đồ ngang: Tốc độ hoàn thành chu kỳ hành trình theo Nhân viên kinh doanh.
5. **Timeline Feed Thời Gian Thực**:
   - Dòng thời gian trực quan dạng sự kiện kèm màu sắc nhận diện và liên kết nhanh.
6. **Bảng Xếp Hạng & Bảng Điểm Khách Hàng**:
   - Bảng điểm chi tiết khách hàng: Giai đoạn, Số sự kiện, Lần mua lại, Tổng số ngày.
7. **Bộ lọc tương tác**:
   - Thời gian (All time, Tháng này, Tháng trước, Quý này, Năm nay).
   - Nhân viên bán hàng.
   - Khách hàng cụ thể.
   - Nút **"Generate Demo Data"** tạo ngay 5 kịch bản khách hàng chuẩn mẫu (Lead, Deal, Lost, In-flight, Repeat Purchase).

---

## 6. Kiểm thử tự động (13 Test Cases)

Bộ kiểm thử đạt 13/13 test cases chuẩn Odoo:
- `test_01_lead_created_event`: Lead created
- `test_02_contact_converted_event`: Contact converted
- `test_03_deal_created_event`: Deal created
- `test_04_deal_won_event`: Deal won
- `test_05_deal_lost_event`: Deal lost
- `test_06_sale_confirmed_event`: Sale confirmed (Purchase #1)
- `test_07_repeat_purchase_event`: Repeat purchase (Purchase #2)
- `test_08_invoice_created_event`: Invoice created (Posted)
- `test_09_invoice_paid_event`: Invoice paid
- `test_10_anti_duplication`: Anti-duplication idempotency
- `test_11_duration_calculation`: Transition duration calculation
- `test_12_bottleneck_detection`: Bottleneck identification
- `test_13_zero_data_safety`: ZeroDivisionError safety

---

## 7. An toàn hệ thống

- Độc lập 100%, có namespace riêng `sgt.customer.journey`.
- Không can thiệp hoặc sửa đổi core Odoo.
- Không xung đột với các module Task 23, 24, 25 (KPI), 26 (Commission), 27 (Lead Source).
- Mọi thao tác ghi nhận sự kiện được bảo vệ an toàn bằng khối `try ... except` để đảm bảo quy trình bán hàng và kế toán luôn vận hành thông suốt.

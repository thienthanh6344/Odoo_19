# SGT Sales Commission Addon (`sgt_sales_commission`)

**Phiên bản:** `19.0.1.0.0`  
**Tác giả:** SaigonTrade (SGT) / Antigravity Team  
**Giấy phép:** `LGPL-3`  
**Phụ thuộc:** `base`, `crm`, `sale`, `account`, `web`

---

## 1. Giới thiệu tổng quan

Addon **SGT Sales Commission** là giải pháp quản lý và tự động hóa chính sách hoa hồng bán hàng dành riêng cho hệ thống ERP Odoo 19 của **Sài Gòn Trade (SGT)**. 

Addon giải quyết triệt để bài toán:
- Tự động hóa tính hoa hồng khi chốt deal CRM (`crm.lead` chuyển sang Won).
- Tự động hóa tính hoa hồng khi khách hàng thanh toán hóa đơn (`account.move` đạt trạng thái Paid / In Payment).
- Rule Engine linh hoạt cấu hình theo Bậc doanh số (Revenue Tier), Sản phẩm đặc thù (Product-specific), và Đội ngũ kinh doanh (Sales Team).
- Cơ chế phân tầng ưu tiên (Rule Priority Hierarchy) giúp luật cụ thể luôn được ưu tiên áp dụng trước luật tổng quát.
- Cơ chế chống trùng hoa hồng (Strict Duplicate Prevention) bảo đảm tính toàn vẹn tài chính, chống gian lận và chống chạy trùng lặp ở cả cấp độ ORM và Database Constraint.
- Quy trình phê duyệt tài chính rõ ràng: `Draft` $\rightarrow$ `Approved` $\rightarrow$ `Paid` (kèm nhật ký người duyệt, thời gian duyệt và ngày chi trả).
- Phân quyền chặt chẽ theo 3 vai trò: Sales User, Sales Manager, và Accounting.

---

## 2. Kiến trúc Models & Dữ liệu

### 2.1. Model Luật hoa hồng: `sgt.sales.commission.rule`

| Tên Field | Kiểu dữ liệu | Ý nghĩa |
| :--- | :--- | :--- |
| `name` | `Char` | Tên quy tắc (ví dụ: Tier 2: 100M - 500M) |
| `active` | `Boolean` | Kích hoạt / Lưu trữ (Archived) |
| `basis` | `Selection` | Sự kiện kích hoạt (`all`, `deal_won`, `paid_invoice`) |
| `min_revenue` | `Monetary` | Mức doanh thu tối thiểu của bậc (Bao gồm) |
| `max_revenue` | `Monetary` | Mức doanh thu tối đa của bậc (0.0 = Không giới hạn) |
| `commission_rate`| `Float` | Tỷ lệ hoa hồng (%) (ví dụ: 5.0%) |
| `product_id` | `Many2one` | Sản phẩm áp dụng đặc thù (`product.product`) |
| `team_id` | `Many2one` | Đội ngũ kinh doanh áp dụng (`crm.team`) |
| `sequence` | `Integer` | Thứ tự ưu tiên cấu hình bổ sung |
| `date_from` | `Date` | Hiệu lực từ ngày |
| `date_to` | `Date` | Hiệu lực đến ngày |
| `company_id` | `Many2one` | Đa công ty (`res.company`) |
| `currency_id` | `Many2one` | Đơn vị tiền tệ liên kết |

### 2.2. Model Bản ghi hoa hồng: `sgt.sales.commission`

| Tên Field | Kiểu dữ liệu | Ý nghĩa |
| :--- | :--- | :--- |
| `name` | `Char` | Mã tham chiếu tự sinh (`COMM/YYYY/00001`) |
| `salesperson_id` | `Many2one` | Nhân viên kinh doanh thụ hưởng (`res.users`) |
| `deal_id` | `Many2one` | Cơ hội CRM nguồn (`crm.lead`) |
| `invoice_id` | `Many2one` | Hóa đơn bán hàng nguồn (`account.move`) |
| `sale_order_id`| `Many2one` | Đơn bán hàng liên quan (`sale.order`) |
| `product_id` | `Many2one` | Sản phẩm phát sinh hoa hồng |
| `team_id` | `Many2one` | Đội ngũ kinh doanh lúc phát sinh |
| `commission_rule_id` | `Many2one` | Quy tắc hoa hồng được áp dụng |
| `basis` | `Selection` | Nguồn gốc (`deal_won` hoặc `paid_invoice`) |
| `source_reference` | `Char` | Tên / Mã tài liệu tham chiếu nguồn |
| `date` | `Date` | Ngày tính hoa hồng |
| `revenue_amount` | `Monetary` | Doanh thu tính hoa hồng |
| `commission_rate`| `Float` | Tỷ lệ hoa hồng (%) |
| `commission_value` | `Monetary` | Tiền hoa hồng thực nhận (đã làm tròn theo tiền tệ) |
| `state` | `Selection` | Trạng thái (`draft`, `approved`, `paid`, `cancelled`) |
| `approved_by` | `Many2one` | Người duyệt hoa hồng |
| `approved_date` | `Datetime` | Thời điểm duyệt |
| `paid_date` | `Datetime` | Thời điểm thanh toán hoa hồng |
| `duplicate_key` | `Char` | Khóa duy nhất chống trùng (`UNIQUE Constraint`) |

---

## 3. Rule Priority Engine (Bộ máy phân tầng ưu tiên)

Hệ thống tính điểm đặc thù (`Specificity Score`) cho từng quy tắc khớp điều kiện (phù hợp thời gian, loại nguồn, công ty và ngưỡng doanh số):

| Cấp bậc | Cấu hình quy tắc | Điểm đặc thù | Thứ tự ưu tiên |
| :---: | :--- | :---: | :---: |
| **1** | Sản phẩm + Đội nhóm + Bậc doanh thu (`Product + Team + Tier`) | **40** | Cao nhất |
| **2** | Sản phẩm + Đội nhóm (`Product + Team`) | **35** | Thứ hai |
| **3** | Sản phẩm + Bậc doanh thu (`Product + Tier`) | **30** | Thứ ba |
| **4** | Sản phẩm cụ thể (`Product only`) | **25** | Thứ tư |
| **5** | Đội nhóm + Bậc doanh thu (`Team + Tier`) | **20** | Thứ năm |
| **6** | Đội nhóm cụ thể (`Team only`) | **15** | Thứ sáu |
| **7** | Bậc doanh thu tổng quát (`Revenue Tier`) | **10** | Thứ bảy |
| **8** | Quy tắc mặc định (`Default Rule`) | **0** | Cơ bản |

**Quy tắc phân định khi bằng điểm (Tie-breaking):**
1. Điểm đặc thù (`score`) cao hơn luôn thắng.
2. Nếu cùng điểm đặc thù: `sequence` nhỏ hơn thắng (ưu tiên người dùng can thiệp).
3. Nếu cùng `sequence`: Bậc doanh thu cao hơn (`min_revenue` lớn hơn) thắng tại ngưỡng biên.
4. Cuối cùng phân định theo `id` ban đầu.

---

## 4. Cơ chế chống trùng lặp (Strict Duplicate Prevention)

Để ngăn ngừa triệt để các rủi ro:
- Nhân viên bấm Won nhiều lần trong CRM.
- Re-open Deal sang New/Proposition rồi bấm Won lại.
- Hóa đơn ghi nhận thanh toán nhiều lần hoặc partial payment.
- Chạy automation/cron quét lại nhiều lần.

Addon thiết lập bảo vệ 2 lớp:
1. **Lớp ORM & Service:** Khóa tổng hợp `duplicate_key` được tính toán trước:
   - Cho Deal Won: `deal_{lead.id}_rule_{rule.id}`
   - Cho Hóa đơn sản phẩm: `inv_{move.id}_line_{line.id}_rule_{rule.id}`
   - Cho Hóa đơn tổng quát: `inv_{move.id}_rule_{rule.id}`
   Kiểm tra `search([('duplicate_key', '=', key)])` trước khi tạo, tự động bỏ qua nếu đã tồn tại bản ghi.
2. **Lớp Database Constraint:**
   `models.Constraint('UNIQUE(duplicate_key)', 'A commission record with this unique key already exists.')` chuẩn Odoo 19 ngăn chặn duplicate ở cấp cơ sở dữ liệu.

---

## 5. Quy trình vòng đời hoa hồng (Financial Lifecycle)

```mermaid
stateDiagram-v2
    [*] --> Draft : Deal Won hoặc Invoice Paid
    Draft --> Approved : action_approve (Sales Manager)
    Approved --> Paid : action_paid (Accounting)
    Approved --> Draft : action_draft (Sales Manager)
    Draft --> Cancelled : action_cancel (Sales Manager)
    Approved --> Cancelled : action_cancel (Sales Manager)
    Cancelled --> Draft : action_draft (Sales Manager)
    Paid --> [*] : Hoàn tất (Không thể hủy)
```

- **Draft:** Tự động tạo khi đủ điều kiện. Nhân viên kinh doanh có thể theo dõi.
- **Approved:** Trưởng phòng kinh doanh duyệt xác nhận kết quả kinh doanh.
- **Paid:** Bộ phận kế toán xác nhận đã chi trả hoa hồng vào bảng lương / chuyển khoản.

---

## 6. Phân quyền người dùng (Security & Roles)

1. **Sales Commission: User** (`group_commission_user`):
   - Tự động gán cho Salesperson (`sales_team.group_sale_salesman`).
   - Quyền Record Rule: Chỉ đọc các bản ghi hoa hồng của chính mình (`salesperson_id == user.id`).
   - Không được sửa, xóa hoặc tự duyệt hoa hồng.
2. **Sales Commission: Manager** (`group_commission_manager`):
   - Tự động gán cho Sales Manager (`sales_team.group_sale_manager`).
   - Toàn quyền CRUD trên mọi bản ghi hoa hồng của toàn bộ công ty.
   - Quản lý cấu hình Rule Engine (`sgt.sales.commission.rule`).
   - Quyền duyệt (`action_approve`), chuyển dự thảo (`action_draft`), hủy (`action_cancel`).
3. **Sales Commission: Accounting** (`group_commission_accounting`):
   - Tự động gán cho Kế toán viên hóa đơn (`account.group_account_invoice`).
   - Quyền xem toàn bộ hoa hồng.
   - Thẩm quyền chuyển trạng thái sang Đã thanh toán (`action_paid`).

---

## 7. Giao diện Odoo 19 hoàn chỉnh

- **List View:** Hiển thị trực quan với thẻ Badge màu theo trạng thái (`draft` xám nhạt, `approved` vàng cam cảnh báo, `paid` xanh lá thành công).
- **Form View:** Bố cục thanh Header chứa nút hành động theo thẩm quyền người dùng, Statusbar, nhóm thông tin Beneficiary và Tài chính, Tab Audit & Security.
- **Smart Buttons:**
  - Trên Form `crm.lead`: Nút thống kê hoa hồng kèm số lượng bản ghi liên kết.
  - Trên Form `account.move`: Nút thống kê hoa hồng khi là hóa đơn bán ra (`out_invoice`).
- **Pivot View:** Phân tích tổng doanh số và tổng tiền hoa hồng theo Nhân viên (`row`) và Trạng thái (`col`).
- **Graph View:** Biểu đồ cột so sánh hoa hồng giữa các Salesperson.
- **Search View & Filters:** Lọc nhanh theo Draft, Approved, Paid, Deal Won, Paid Invoice, Tháng này; Nhóm theo Salesperson, Status, Basis, Sales Team, Tháng.

---

## 8. Kết quả kiểm thử tự động (16/16 Test Cases Passed)

Tất cả 16 test cases bắt buộc đều đạt chuẩn 100% khi chạy qua Odoo Test Suite (`--test-enable --test-tags /sgt_sales_commission`):

| STT | Tên Test Case | Mục tiêu kiểm thử | Trạng thái |
| :---: | :--- | :--- | :---: |
| 1 | `test_01_rule_revenue_tier` | Khớp rule theo các bậc doanh số khác nhau | **PASSED** |
| 2 | `test_02_deal_won_creates_commission` | Lead CRM khi Won tự động tạo bản ghi draft commission | **PASSED** |
| 3 | `test_03_commission_calculation_accuracy` | Tính chính xác số tiền hoa hồng theo tỷ lệ và doanh thu | **PASSED** |
| 4 | `test_04_deal_won_duplicate_prevention` | Bấm Won nhiều lần không tạo trùng hoa hồng | **PASSED** |
| 5 | `test_05_paid_invoice_creates_commission` | Hóa đơn thanh toán tự động tạo hoa hồng | **PASSED** |
| 6 | `test_06_unpaid_invoice_no_commission` | Hóa đơn chưa thanh toán không tạo hoa hồng | **PASSED** |
| 7 | `test_07_paid_invoice_duplicate_prevention` | Thanh toán nhiều lần không bị trùng lặp bản ghi | **PASSED** |
| 8 | `test_08_workflow_draft_approved_paid` | Vòng đời chuyển trạng thái Draft $\rightarrow$ Approved $\rightarrow$ Paid | **PASSED** |
| 9 | `test_09_correct_salesperson` | Gán đúng người thụ hưởng hoa hồng theo Lead / Invoice | **PASSED** |
| 10 | `test_10_team_rule_priority` | Quy tắc theo Team được ưu tiên hơn quy tắc chung | **PASSED** |
| 11 | `test_11_product_rule_priority` | Quy tắc theo Sản phẩm được ưu tiên hơn quy tắc chung | **PASSED** |
| 12 | `test_12_revenue_tier_boundaries` | Kiểm tra giới hạn biên doanh số (min_revenue, max_revenue) | **PASSED** |
| 13 | `test_13_rule_priority_hierarchy` | Kiểm tra thứ tự ưu tiên 5 cấp của Rule Engine | **PASSED** |
| 14 | `test_14_security_roles_access` | Phân quyền Sales User, Manager, Accounting | **PASSED** |
| 15 | `test_15_currency_rounding` | Làm tròn tiền tệ chuẩn xác (VND 0 số lẻ, USD 2 số lẻ) | **PASSED** |
| 16 | `test_16_no_matching_rule_handled` | Xử lý êm đẹp khi không có quy tắc nào khớp | **PASSED** |

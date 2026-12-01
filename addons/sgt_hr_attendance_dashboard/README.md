# SGT HR ATTENDANCE DASHBOARD (TASK 22)

> **Module Name**: `sgt_hr_attendance_dashboard`  
> **Platform**: Odoo 19.0 (Community / Enterprise)  
> **Frontend Engine**: OWL (Odoo Web Library v2) + Chart.js (via `web.chartjs_lib`)  
> **Backend Engine**: Odoo ORM / SQL Aggregation Service  
> **Design Theme**: SaigonTrade Business Dashboard (Brand Red `#C91D25`, Clean Enterprise UI)  

---

## 1. GIỚI THIỆU TỔNG QUAN

Addon `sgt_hr_attendance_dashboard` cung cấp hệ thống **Bảng điều khiển Chấm công Nhân sự chuyên nghiệp (HR Attendance Dashboard)** dành cho Quản lý Nhân sự (HR Manager), Trưởng bộ phận (Manager/Supervisor) và Nhân viên.

Hệ thống kết nối trực tiếp với database thực tế của Odoo, tính toán động các chỉ số chấm công, trễ giờ, về sớm, nghỉ phép và tỷ lệ chuyên cần theo lịch làm việc thực tế (`resource.calendar`).

---

## 2. DEPENDENCIES

Module phụ thuộc vào các module sau (đã khai báo trong `__manifest__.py`):
- `base`: Hệ thống nền tảng Odoo.
- `hr`: Quản lý nhân viên (`hr.employee`), phòng ban (`hr.department`).
- `hr_attendance`: Quản lý chấm công (`hr.attendance`).
- `hr_holidays`: Quản lý nghỉ phép (`hr.leave`).
- `web`: Web client, OWL components, asset bundles.

---

## 3. CÀI ĐẶT & NÂNG CẤP (INSTALLATION)

### Cách 1: Nâng cấp trực tiếp qua Odoo CLI / Docker
```bash
docker exec odoo19_01-odoo-1 odoo -c /etc/odoo/odoo.conf -d odoo_01 -i sgt_hr_attendance_dashboard --no-http --stop-after-init
```

### Cách 2: Qua giao diện Odoo Apps
1. Đăng nhập với tài khoản Administrator.
2. Bật chế độ Nhà phát triển (Developer Mode).
3. Vào **Apps** -> Bấm **Update Apps List**.
4. Tìm kiếm `sgt_hr_attendance_dashboard` hoặc `SGT HR Attendance Dashboard`.
5. Bấm **Activate** (Cài đặt) hoặc **Upgrade** (Nâng cấp).

---

## 4. PHÂN QUYỀN NGƯỜI DÙNG (USER PERMISSIONS)

- **HR Manager (`hr_attendance.group_hr_attendance_manager` hoặc Admin)**:
  - Xem toàn bộ dữ liệu chấm công của toàn công ty.
  - Sử dụng toàn bộ bộ lọc: Phòng ban, Nhân viên, Quản lý, Công ty, Khoảng thời gian.
  - Quyền nạp dữ liệu kiểm thử (Load Demo Data) và xóa dữ liệu kiểm thử (Clear Demo).
  - Drill-down xem toàn bộ record chấm công, nhân viên, ngày nghỉ.
- **HR Officer (`hr_attendance.group_hr_attendance_officer`)**:
  - Xem dữ liệu chấm công thuộc phạm vi phòng ban/chi nhánh được phân công.
- **Regular Employee (Nhân viên thông thường)**:
  - Tự động giới hạn chỉ xem KPI và dữ liệu chấm công của chính mình, bảo mật thông tin nhân sự.

---

## 5. CÁCH MỞ DASHBOARD

Có 2 đường dẫn truy cập thuận tiện:

1. **Từ Ứng dụng Chấm công (Attendances App)**:
   - Menu chính: **Attendances (Điểm danh)**
   - Chọn menu đầu tiên: **Attendance Dashboard**
2. **Từ Ứng dụng Nhân viên (Employees App)**:
   - Menu chính: **Employees (Nhân viên)**
   - Chọn menu: **Attendance Dashboard**

---

## 6. CÁC TÍNH NĂNG CHÍNH

### A. 7 KPI Cards & Attendance Rate
1. **Total Employees**: Tổng số nhân viên đang hoạt động trong phạm vi lọc.
2. **Present**: Số nhân viên đã chấm công hôm nay / trong khoảng thời gian.
3. **Currently Working**: Số nhân viên đang trong ca làm việc (đã check-in, chưa check-out).
4. **Late Arrival**: Số lượt/nhân viên đi trễ (so với giờ bắt đầu trong `resource.calendar`).
5. **Early Leave**: Số lượt/nhân viên về sớm (so với giờ kết thúc trong `resource.calendar`).
6. **Absent**: Số nhân viên vắng mặt (có lịch làm việc nhưng không chấm công và không có phép).
7. **On Leave**: Số nhân viên đang nghỉ phép có phê duyệt (`hr.leave` trạng thái `validate`).
8. **Attendance Rate**: Tỷ lệ chuyên cần (%) = `(Present Days / Expected Working Days) × 100`.

*Mỗi KPI card đều có nhãn xu hướng (% tăng/giảm so với kỳ trước) và có thể CLICK để drill-down sang danh sách Odoo tương ứng.*

### B. Bộ lọc đa chiều (Filter Bar)
- **Chu kỳ nhanh**: `Today`, `This Week`, `This Month`, `Custom Range`.
- **Lọc theo tổ chức**: Phòng ban (`department_id`), Nhân viên (`employee_id`), Quản lý (`manager_id`), Công ty (`company_id`).
- **Nút hành động**: `Apply Filter`, `Reset Filter`.
- **Tự động làm mới (Auto Refresh)**: Tùy chọn `Off`, `30s`, `1m`, `5m` (kèm đèn tín hiệu hoạt động).

### C. Biểu đồ trực quan (Charts)
1. **Attendance Trend (Đường xu hướng)**: Thống kê số lượng Có mặt, Vắng, Đi trễ, Nghỉ phép theo từng ngày.
2. **Status Distribution (Biểu đồ tròn Donut)**: Cơ cấu trạng thái Đúng giờ, Đi trễ, Vắng, Nghỉ phép, Về sớm.
3. **Department Attendance Rate (Biểu đồ cột)**: So sánh tỷ lệ chuyên cần (%) giữa các phòng ban. Bấm vào cột phòng ban sẽ tự động lọc dashboard theo phòng ban đó.

### D. Bảng xếp hạng (Rankings)
- **Top 10 Late Arrivals**: Xếp hạng nhân viên đi trễ nhiều nhất (Kèm số lần trễ, tổng số phút trễ, nút "View All" xem danh sách).
- **Top 10 Absence & Leaves**: Xếp hạng nhân viên có số ngày vắng và nghỉ phép nhiều nhất.

### E. Bảng hoạt động chấm công trực tiếp (Live Today Attendance Table)
- Hiển thị danh sách nhân viên trong ngày:
  - Avatar, Tên nhân viên (bấm để mở hồ sơ `hr.employee`).
  - Phòng ban.
  - Giờ Check In, Giờ Check Out.
  - Tổng giờ làm việc (tính thời gian thực đối với ca đang làm việc).
  - Huy hiệu trạng thái: `Present`, `Working`, `Late`, `Early Leave`, `Absent`, `On Leave`.
  - Độ lệch giờ (Số phút trễ, số phút về sớm).
  - Nút mở chi tiết record chấm công `hr.attendance`.
- Tích hợp ô tìm kiếm tức thì (Search), phân loại theo huy hiệu trạng thái, sắp xếp theo cột và phân trang (Pagination).

---

## 7. CẤU HÌNH GIỜ LÀM VIỆC (WORKING SCHEDULE)

Hệ thống tự động sử dụng cấu hình ca làm việc chuẩn từ:
- `resource.calendar` gán cho nhân viên (`employee.resource_calendar_id`), hoặc
- `resource.calendar` mặc định của công ty (`company.resource_calendar_id`).

Nếu nhân viên thuộc ca 08:00 - 17:00:
- Check-in sau 08:00: Đánh dấu `is_late = True`, tính số phút trễ = `(check_in - 08:00)`.
- Check-out trước 17:00: Đánh dấu `is_early_leave = True`, tính số phút về sớm = `(17:00 - check_out)`.
- Ngày nghỉ/cuối tuần không có ca làm việc sẽ không bị tính vắng hoặc trễ.

---

## 8. HƯỚNG DẪN KIỂM THỬ (TESTING)

Chạy bộ test case tự động (10 test cases) bằng lệnh:
```bash
docker exec odoo19_01-odoo-1 odoo -c /etc/odoo/odoo.conf -d odoo_01 --test-enable --stop-after-init -i sgt_hr_attendance_dashboard
```

### Sử dụng dữ liệu kiểm thử mẫu trên UI:
Khi đăng nhập với quyền HR Manager, trên Filter Bar sẽ xuất hiện 2 nút:
- **Load Demo Data**: Tự động tạo 12 nhân viên mẫu thuộc 5 phòng ban, lịch làm việc, chấm công đúng giờ, đi trễ, về sớm, đang làm việc, nghỉ phép và vắng mặt để quan sát toàn bộ biểu đồ và KPI.
- **Clear Demo**: Xóa sạch toàn bộ dữ liệu mẫu kiểm thử mà không ảnh hưởng đến dữ liệu thực tế khác.

---

## 9. LƯU Ý KỸ THUẬT

- **Không bị lỗi Memory Leak**: Toàn bộ Chart.js instance và setInterval timer đều được tự động dọn dẹp trong `onWillUnmount()`.
- **Zero N+1 Query**: Phía backend gom toàn bộ tính toán thành các truy vấn tổng hợp ORM tối ưu.
- **Múi giờ**: Toàn bộ mốc thời gian UTC từ database được chuyển đổi chính xác theo múi giờ địa phương (`tz`) của người dùng/nhân viên trước khi so sánh với lịch làm việc.

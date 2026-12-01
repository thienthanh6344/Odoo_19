# -*- coding: utf-8 -*-
from odoo.tests.common import TransactionCase
from datetime import datetime, date, time, timedelta
import pytz


class TestHrAttendanceDashboard(TransactionCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.Dashboard = cls.env['hr.attendance.dashboard']
        cls.Attendance = cls.env['hr.attendance']
        cls.Employee = cls.env['hr.employee']
        cls.Department = cls.env['hr.department']
        cls.Leave = cls.env['hr.leave']
        cls.LeaveType = cls.env['hr.leave.type']
        cls.Calendar = cls.env['resource.calendar']

        cls.tz = pytz.timezone('Asia/Ho_Chi_Minh')
        cls.today = datetime.now(cls.tz).date()

        # Find or create Calendar: Mon-Fri 08:00 - 17:00
        cls.calendar = cls.Calendar.search([('name', '=', 'Standard 40 hours/week')], limit=1)
        if not cls.calendar:
            cls.calendar = cls.Calendar.create({
                'name': 'Test Working Calendar',
                'hours_per_day': 8.0,
            })

        # Create 2 Departments
        cls.dept_sales = cls.Department.create({'name': 'Test Sales Dept'})
        cls.dept_it = cls.Department.create({'name': 'Test IT Dept'})

        # Create Manager
        cls.manager = cls.Employee.create({
            'name': 'Manager John',
            'department_id': cls.dept_sales.id,
            'resource_calendar_id': cls.calendar.id,
        })

        # Create Employees
        cls.emp_normal = cls.Employee.create({
            'name': 'Emp Normal',
            'department_id': cls.dept_sales.id,
            'parent_id': cls.manager.id,
            'resource_calendar_id': cls.calendar.id,
        })
        cls.emp_late = cls.Employee.create({
            'name': 'Emp Late',
            'department_id': cls.dept_sales.id,
            'parent_id': cls.manager.id,
            'resource_calendar_id': cls.calendar.id,
        })
        cls.emp_early = cls.Employee.create({
            'name': 'Emp Early Leave',
            'department_id': cls.dept_it.id,
            'resource_calendar_id': cls.calendar.id,
        })
        cls.emp_working = cls.Employee.create({
            'name': 'Emp Currently Working',
            'department_id': cls.dept_it.id,
            'resource_calendar_id': cls.calendar.id,
        })
        cls.emp_leave = cls.Employee.create({
            'name': 'Emp On Leave',
            'department_id': cls.dept_it.id,
            'resource_calendar_id': cls.calendar.id,
        })
        cls.emp_absent = cls.Employee.create({
            'name': 'Emp Absent',
            'department_id': cls.dept_sales.id,
            'resource_calendar_id': cls.calendar.id,
        })

        # Find or create leave type that does not require allocation (e.g. Unpaid or Sick)
        cls.leave_type = cls.LeaveType.search([('requires_allocation', '=', False)], limit=1)
        if not cls.leave_type:
            cls.leave_type = cls.LeaveType.create({
                'name': 'Test Unallocated Leave',
                'time_type': 'leave',
                'requires_allocation': False,
            })

    def _utc_dt(self, target_date, hour, minute):
        dt_local = self.tz.localize(datetime.combine(target_date, time(hour, minute)))
        return dt_local.astimezone(pytz.utc).replace(tzinfo=None)

    def test_01_normal_attendance_present(self):
        """Test 1: Normal on-time attendance increases Present count."""
        cin = self._utc_dt(self.today, 7, 55)
        cout = self._utc_dt(self.today, 17, 5)
        att = self.Attendance.create({
            'employee_id': self.emp_normal.id,
            'check_in': cin,
            'check_out': cout,
        })
        self.assertFalse(att.is_late, "Normal arrival at 07:55 should not be late.")
        self.assertFalse(att.is_early_leave, "Normal departure at 17:05 should not be early leave.")
        self.assertEqual(att.status, 'present')

        data = self.Dashboard.get_dashboard_data({'period': 'today', 'employee_id': self.emp_normal.id})
        self.assertEqual(data['kpis']['present']['value'], 1)

    def test_02_late_check_in(self):
        """Test 2: Check-in after scheduled start time (08:30 > 08:00) marks Late=True with correct minutes."""
        cin = self._utc_dt(self.today, 8, 30)
        cout = self._utc_dt(self.today, 17, 10)
        att = self.Attendance.create({
            'employee_id': self.emp_late.id,
            'check_in': cin,
            'check_out': cout,
        })
        self.assertTrue(att.is_late, "Check-in at 08:30 should be late.")
        self.assertAlmostEqual(att.late_minutes, 30.0, delta=1.0)
        self.assertEqual(att.status, 'late')

        data = self.Dashboard.get_dashboard_data({'period': 'today', 'employee_id': self.emp_late.id})
        self.assertGreaterEqual(data['kpis']['late']['value'], 1)

    def test_03_early_leave_check_out(self):
        """Test 3: Check-out before scheduled end time (16:00 < 17:00) marks Early Leave=True with correct minutes."""
        cin = self._utc_dt(self.today, 8, 0)
        cout = self._utc_dt(self.today, 16, 0)
        att = self.Attendance.create({
            'employee_id': self.emp_early.id,
            'check_in': cin,
            'check_out': cout,
        })
        self.assertTrue(att.is_early_leave, "Check-out at 16:00 should be early leave.")
        self.assertAlmostEqual(att.early_leave_minutes, 60.0, delta=1.0)
        self.assertEqual(att.status, 'early_leave')

        data = self.Dashboard.get_dashboard_data({'period': 'today', 'employee_id': self.emp_early.id})
        self.assertGreaterEqual(data['kpis']['early_leave']['value'], 1)

    def test_04_employee_on_leave(self):
        """Test 4: Employee with approved leave appears in On Leave count."""
        l_from = self._utc_dt(self.today, 8, 0)
        l_to = self._utc_dt(self.today, 17, 0)
        leave = self.Leave.create({
            'name': 'Test Sick Leave',
            'employee_id': self.emp_leave.id,
            'holiday_status_id': self.leave_type.id,
            'date_from': l_from,
            'date_to': l_to,
            'number_of_days': 1.0,
        })
        leave.state = 'validate'

        data = self.Dashboard.get_dashboard_data({'period': 'today', 'employee_id': self.emp_leave.id})
        self.assertEqual(data['kpis']['on_leave']['value'], 1)

    def test_05_employee_absent(self):
        """Test 5: Scheduled employee without attendance and without leave is marked Absent."""
        data = self.Dashboard.get_dashboard_data({'period': 'today', 'employee_id': self.emp_absent.id})
        if self.today.weekday() < 5:
            self.assertEqual(data['kpis']['absent']['value'], 1)

    def test_06_currently_working(self):
        """Test 6: Employee checked in without checkout is Currently Working."""
        cin = self._utc_dt(self.today, 8, 2)
        att = self.Attendance.create({
            'employee_id': self.emp_working.id,
            'check_in': cin,
            'check_out': False,
        })
        self.assertEqual(att.status, 'working')

        data = self.Dashboard.get_dashboard_data({'period': 'today', 'employee_id': self.emp_working.id})
        self.assertEqual(data['kpis']['currently_working']['value'], 1)

    def test_07_filter_department(self):
        """Test 7: Filtering by Department scopes KPIs and employee stats correctly."""
        cin = self._utc_dt(self.today, 7, 50)
        cout = self._utc_dt(self.today, 17, 0)
        self.Attendance.create({
            'employee_id': self.emp_normal.id,
            'check_in': cin,
            'check_out': cout,
        })

        data_sales = self.Dashboard.get_dashboard_data({'period': 'today', 'department_id': self.dept_sales.id})
        dept_ids = [d['department_id'] for d in data_sales['department_stats']]
        self.assertEqual(dept_ids, [self.dept_sales.id])

        data_it = self.Dashboard.get_dashboard_data({'period': 'today', 'department_id': self.dept_it.id})
        dept_ids_it = [d['department_id'] for d in data_it['department_stats']]
        self.assertEqual(dept_ids_it, [self.dept_it.id])

    def test_08_filter_date_range(self):
        """Test 8: Custom date range filter returns data strictly within boundaries."""
        yesterday = self.today - timedelta(days=1)
        cin_y = self._utc_dt(yesterday, 8, 0)
        cout_y = self._utc_dt(yesterday, 17, 0)
        self.Attendance.create({
            'employee_id': self.emp_normal.id,
            'check_in': cin_y,
            'check_out': cout_y,
        })

        filters = {
            'period': 'custom',
            'date_from': yesterday.strftime('%Y-%m-%d'),
            'date_to': yesterday.strftime('%Y-%m-%d'),
            'employee_id': self.emp_normal.id,
        }
        data = self.Dashboard.get_dashboard_data(filters)
        self.assertEqual(data['filter_summary']['date_from'], yesterday.strftime('%Y-%m-%d'))
        self.assertEqual(data['kpis']['present']['value'], 1)

    def test_09_kpi_drill_down_domains(self):
        """Test 9: KPI cards provide valid drill_model and domain structures."""
        data = self.Dashboard.get_dashboard_data({'period': 'today'})
        kpis = data['kpis']
        self.assertEqual(kpis['present']['drill_model'], 'hr.attendance')
        self.assertEqual(kpis['late']['drill_model'], 'hr.attendance')
        self.assertEqual(kpis['absent']['drill_model'], 'hr.employee')
        self.assertEqual(kpis['on_leave']['drill_model'], 'hr.leave')
        self.assertEqual(kpis['currently_working']['drill_model'], 'hr.attendance')

    def test_10_security_user_restriction(self):
        """Test 10: Non-HR user is restricted to viewing only their own employee records."""
        # Use existing standard user without HR manager or officer group
        test_user = self.env['res.users'].create({
            'name': 'Regular Employee User Test',
            'login': 'reg_emp_user_test_unique',
        })
        test_emp = self.Employee.create({
            'name': 'Linked Employee',
            'user_id': test_user.id,
            'department_id': self.dept_sales.id,
        })

        data = self.Dashboard.with_user(test_user).get_dashboard_data({'period': 'today'})
        self.assertEqual(data['filter_summary']['total_employees'], 1)
        if data['today_attendance']:
            for row in data['today_attendance']:
                self.assertEqual(row['employee_id'], test_emp.id)

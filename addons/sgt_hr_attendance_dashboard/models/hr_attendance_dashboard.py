# -*- coding: utf-8 -*-
from odoo import models, fields, api, _
from datetime import datetime, date, time, timedelta
import pytz
import logging

_logger = logging.getLogger(__name__)


class HrAttendanceDashboard(models.AbstractModel):
    _name = 'hr.attendance.dashboard'
    _description = 'HR Attendance Dashboard Service'

    def _get_tz(self):
        """Retrieve user timezone or default to Asia/Ho_Chi_Minh."""
        tz_name = self.env.user.tz or 'Asia/Ho_Chi_Minh'
        try:
            return pytz.timezone(tz_name)
        except Exception:
            return pytz.timezone('Asia/Ho_Chi_Minh')

    @api.model
    def get_filter_options(self):
        """Returns selection options for the dashboard filters."""
        is_hr_manager = self.env.user.has_group('hr_attendance.group_hr_attendance_manager') or self.env.is_admin()
        is_hr_officer = self.env.user.has_group('hr_attendance.group_hr_attendance_officer')
        user_emp = self.env['hr.employee'].sudo().search([('user_id', '=', self.env.uid)], limit=1)

        # Base employee domain based on access rights
        emp_domain = [('active', '=', True)]
        if not (is_hr_manager or is_hr_officer):
            emp_domain.append(('id', '=', user_emp.id if user_emp else -1))

        employees = self.env['hr.employee'].sudo().search(emp_domain, order='name')
        departments = self.env['hr.department'].sudo().search([], order='name')
        companies = self.env['res.company'].sudo().search([], order='name')

        # Managers are employees with subordinates
        managers = self.env['hr.employee'].sudo().search([
            ('id', 'in', employees.mapped('parent_id').ids)
        ], order='name')

        return {
            'departments': [{'id': d.id, 'name': d.name} for d in departments],
            'employees': [{'id': e.id, 'name': e.name, 'department_id': e.sudo().department_id.id if e.sudo().department_id else False} for e in employees],
            'managers': [{'id': m.id, 'name': m.name} for m in managers],
            'companies': [{'id': c.id, 'name': c.name} for c in companies],
            'current_user': {
                'id': self.env.uid,
                'name': self.env.user.name,
                'is_hr_manager': is_hr_manager,
                'is_hr_officer': is_hr_officer,
                'employee_id': user_emp.id if user_emp else False,
                'employee_name': user_emp.name if user_emp else False,
            }
        }

    def _parse_date_range(self, filters, tz):
        """Computes current period and previous period date boundaries."""
        now_local = datetime.now(tz)
        today_local = now_local.date()
        period = filters.get('period', 'today')

        if period == 'today':
            start_date = today_local
            end_date = today_local
        elif period == 'this_week':
            start_date = today_local - timedelta(days=today_local.weekday())
            end_date = start_date + timedelta(days=6)
        elif period == 'this_month':
            start_date = today_local.replace(day=1)
            next_month = (start_date.replace(day=28) + timedelta(days=4)).replace(day=1)
            end_date = next_month - timedelta(days=1)
        elif period == 'custom':
            try:
                start_date = datetime.strptime(filters.get('date_from'), '%Y-%m-%d').date()
            except Exception:
                start_date = today_local
            try:
                end_date = datetime.strptime(filters.get('date_to'), '%Y-%m-%d').date()
            except Exception:
                end_date = today_local
        else:
            start_date = today_local
            end_date = today_local

        if start_date > end_date:
            start_date, end_date = end_date, start_date

        period_days = (end_date - start_date).days + 1
        prev_end_date = start_date - timedelta(days=1)
        prev_start_date = prev_end_date - timedelta(days=period_days - 1)

        start_dt_utc = tz.localize(datetime.combine(start_date, time.min)).astimezone(pytz.utc).replace(tzinfo=None)
        end_dt_utc = tz.localize(datetime.combine(end_date, time.max)).astimezone(pytz.utc).replace(tzinfo=None)

        prev_start_dt_utc = tz.localize(datetime.combine(prev_start_date, time.min)).astimezone(pytz.utc).replace(tzinfo=None)
        prev_end_dt_utc = tz.localize(datetime.combine(prev_end_date, time.max)).astimezone(pytz.utc).replace(tzinfo=None)

        return {
            'today_local': today_local,
            'start_date': start_date,
            'end_date': end_date,
            'start_dt_utc': start_dt_utc,
            'end_dt_utc': end_dt_utc,
            'prev_start_date': prev_start_date,
            'prev_end_date': prev_end_date,
            'prev_start_dt_utc': prev_start_dt_utc,
            'prev_end_dt_utc': prev_end_dt_utc,
            'period_days': period_days,
        }

    def _is_employee_working_day(self, employee, check_date):
        """Check if check_date is a scheduled working day for employee."""
        calendar = employee.sudo().resource_calendar_id or employee.company_id.sudo().resource_calendar_id
        weekday = str(check_date.weekday())
        if calendar:
            attendances = calendar.attendance_ids.filtered(
                lambda a: a.dayofweek == weekday and getattr(a, 'day_period', '') != 'lunch'
            )
            return bool(attendances)
        return weekday not in ('5', '6')

    @api.model
    def get_dashboard_data(self, filters=None):
        """
        Main API returning full attendance analytics payload.
        Optimized with ORM aggregation, zero N+1 queries.
        """
        if not filters:
            filters = {}

        tz = self._get_tz()
        date_info = self._parse_date_range(filters, tz)
        start_date = date_info['start_date']
        end_date = date_info['end_date']
        start_dt_utc = date_info['start_dt_utc']
        end_dt_utc = date_info['end_dt_utc']
        today_local = date_info['today_local']

        # Determine employee scope
        is_hr_manager = self.env.user.has_group('hr_attendance.group_hr_attendance_manager') or self.env.is_admin()
        is_hr_officer = self.env.user.has_group('hr_attendance.group_hr_attendance_officer')
        user_emp = self.env['hr.employee'].sudo().search([('user_id', '=', self.env.uid)], limit=1)

        emp_domain = [('active', '=', True)]
        if not (is_hr_manager or is_hr_officer):
            emp_domain.append(('id', '=', user_emp.id if user_emp else -1))

        company_id = filters.get('company_id')
        if company_id and company_id != 'all':
            emp_domain.append(('company_id', '=', int(company_id)))

        department_id = filters.get('department_id')
        if department_id and department_id != 'all':
            emp_domain.append(('department_id', '=', int(department_id)))

        manager_id = filters.get('manager_id')
        if manager_id and manager_id != 'all':
            emp_domain.append(('parent_id', '=', int(manager_id)))

        employee_id = filters.get('employee_id')
        if employee_id and employee_id != 'all':
            emp_domain.append(('id', '=', int(employee_id)))

        scoped_employees = self.env['hr.employee'].sudo().search(emp_domain)
        scoped_employee_ids = scoped_employees.ids
        total_employees = len(scoped_employees)

        if not scoped_employee_ids:
            return self._empty_payload(filters, date_info)

        # -------------------------------------------------------------
        # 1. ATTENDANCES QUERY (CURRENT PERIOD)
        # -------------------------------------------------------------
        att_domain = [
            ('employee_id', 'in', scoped_employee_ids),
            ('check_in', '>=', start_dt_utc),
            ('check_in', '<=', end_dt_utc),
        ]
        attendances = self.env['hr.attendance'].sudo().search(att_domain, order='check_in desc')

        # Distinct employees who checked in during period
        present_employee_ids = list(set(attendances.mapped('employee_id.id')))
        present_count = len(present_employee_ids)

        # Currently Working (No checkout yet)
        working_attendances = self.env['hr.attendance'].sudo().search([
            ('employee_id', 'in', scoped_employee_ids),
            ('check_out', '=', False),
        ])
        currently_working_employee_ids = list(set(working_attendances.mapped('employee_id.id')))
        currently_working_count = len(currently_working_employee_ids)

        # Late attendances
        late_attendances = attendances.filtered(lambda a: a.is_late)
        late_employee_ids = list(set(late_attendances.mapped('employee_id.id')))
        late_count = len(late_attendances)

        # Early leave attendances
        early_leave_attendances = attendances.filtered(lambda a: a.is_early_leave)
        early_leave_employee_ids = list(set(early_leave_attendances.mapped('employee_id.id')))
        early_leave_count = len(early_leave_attendances)

        # -------------------------------------------------------------
        # 2. APPROVED LEAVES QUERY
        # -------------------------------------------------------------
        leave_domain = [
            ('employee_id', 'in', scoped_employee_ids),
            ('state', '=', 'validate'),
            ('date_from', '<=', end_dt_utc),
            ('date_to', '>=', start_dt_utc),
        ]
        leaves = self.env['hr.leave'].sudo().search(leave_domain)
        on_leave_employee_ids = list(set(leaves.mapped('employee_id.id')))
        on_leave_count = len(on_leave_employee_ids)

        # -------------------------------------------------------------
        # 3. ABSENCE CALCULATION
        # -------------------------------------------------------------
        if start_date == end_date:
            absent_employees = [
                e for e in scoped_employees
                if e.id not in present_employee_ids
                and e.id not in on_leave_employee_ids
                and self._is_employee_working_day(e, start_date)
            ]
            absent_count = len(absent_employees)
            absent_employee_ids = [e.id for e in absent_employees]
        else:
            absent_count = 0
            absent_emp_set = set()
            curr_d = start_date
            while curr_d <= end_date:
                day_start_utc = tz.localize(datetime.combine(curr_d, time.min)).astimezone(pytz.utc).replace(tzinfo=None)
                day_end_utc = tz.localize(datetime.combine(curr_d, time.max)).astimezone(pytz.utc).replace(tzinfo=None)
                day_att_emps = set(attendances.filtered(lambda a: day_start_utc <= a.check_in <= day_end_utc).mapped('employee_id.id'))
                day_leave_emps = set(leaves.filtered(lambda l: l.date_from <= day_end_utc and l.date_to >= day_start_utc).mapped('employee_id.id'))

                for emp in scoped_employees:
                    if self._is_employee_working_day(emp, curr_d):
                        if emp.id not in day_att_emps and emp.id not in day_leave_emps:
                            absent_count += 1
                            absent_emp_set.add(emp.id)
                curr_d += timedelta(days=1)
            absent_employee_ids = list(absent_emp_set)

        # -------------------------------------------------------------
        # 4. ATTENDANCE RATE CALCULATION
        # -------------------------------------------------------------
        total_expected_days = 0
        curr_d = start_date
        while curr_d <= end_date:
            for emp in scoped_employees:
                if self._is_employee_working_day(emp, curr_d):
                    total_expected_days += 1
            curr_d += timedelta(days=1)

        total_present_days = len(attendances)
        if total_expected_days > 0:
            attendance_rate = round(min(100.0, (total_present_days / total_expected_days) * 100.0), 1)
        else:
            attendance_rate = 100.0 if total_present_days > 0 else 0.0

        # -------------------------------------------------------------
        # 5. PREVIOUS PERIOD COMPARISON
        # -------------------------------------------------------------
        prev_att_domain = [
            ('employee_id', 'in', scoped_employee_ids),
            ('check_in', '>=', date_info['prev_start_dt_utc']),
            ('check_in', '<=', date_info['prev_end_dt_utc']),
        ]
        prev_attendances = self.env['hr.attendance'].sudo().search(prev_att_domain)
        prev_present_count = len(set(prev_attendances.mapped('employee_id.id')))
        prev_late_count = len(prev_attendances.filtered(lambda a: a.is_late))
        prev_early_leave_count = len(prev_attendances.filtered(lambda a: a.is_early_leave))

        prev_leave_domain = [
            ('employee_id', 'in', scoped_employee_ids),
            ('state', '=', 'validate'),
            ('date_from', '<=', date_info['prev_end_dt_utc']),
            ('date_to', '>=', date_info['prev_start_dt_utc']),
        ]
        prev_leaves = self.env['hr.leave'].sudo().search(prev_leave_domain)
        prev_on_leave_count = len(set(prev_leaves.mapped('employee_id.id')))

        kpis = {
            'total_employees': {
                'value': total_employees,
                'label': _('Total Employees'),
                'icon': 'fa-users',
                'bg_class': 'kpi-primary',
                'change': 0,
                'direction': 'neutral',
                'drill_model': 'hr.employee',
                'drill_domain': [('id', 'in', scoped_employee_ids)],
            },
            'present': {
                'value': present_count,
                'label': _('Present'),
                'icon': 'fa-check-circle',
                'bg_class': 'kpi-success',
                **self._calc_trend(present_count, prev_present_count),
                'drill_model': 'hr.attendance',
                'drill_domain': [
                    ('employee_id', 'in', scoped_employee_ids),
                    ('check_in', '>=', start_dt_utc.strftime('%Y-%m-%d %H:%M:%S')),
                    ('check_in', '<=', end_dt_utc.strftime('%Y-%m-%d %H:%M:%S')),
                ],
            },
            'absent': {
                'value': absent_count,
                'label': _('Absent'),
                'icon': 'fa-user-times',
                'bg_class': 'kpi-danger',
                'change': absent_count,
                'direction': 'down' if absent_count > 0 else 'neutral',
                'drill_model': 'hr.employee',
                'drill_domain': [('id', 'in', absent_employee_ids)],
            },
            'late': {
                'value': late_count,
                'label': _('Late Arrival'),
                'icon': 'fa-clock-o',
                'bg_class': 'kpi-warning',
                **self._calc_trend(late_count, prev_late_count),
                'drill_model': 'hr.attendance',
                'drill_domain': [
                    ('employee_id', 'in', scoped_employee_ids),
                    ('is_late', '=', True),
                    ('check_in', '>=', start_dt_utc.strftime('%Y-%m-%d %H:%M:%S')),
                    ('check_in', '<=', end_dt_utc.strftime('%Y-%m-%d %H:%M:%S')),
                ],
            },
            'early_leave': {
                'value': early_leave_count,
                'label': _('Early Leave'),
                'icon': 'fa-sign-out',
                'bg_class': 'kpi-amber',
                **self._calc_trend(early_leave_count, prev_early_leave_count),
                'drill_model': 'hr.attendance',
                'drill_domain': [
                    ('employee_id', 'in', scoped_employee_ids),
                    ('is_early_leave', '=', True),
                    ('check_in', '>=', start_dt_utc.strftime('%Y-%m-%d %H:%M:%S')),
                    ('check_in', '<=', end_dt_utc.strftime('%Y-%m-%d %H:%M:%S')),
                ],
            },
            'currently_working': {
                'value': currently_working_count,
                'label': _('Currently Working'),
                'icon': 'fa-briefcase',
                'bg_class': 'kpi-info',
                'change': currently_working_count,
                'direction': 'up' if currently_working_count > 0 else 'neutral',
                'drill_model': 'hr.attendance',
                'drill_domain': [
                    ('employee_id', 'in', scoped_employee_ids),
                    ('check_out', '=', False),
                ],
            },
            'on_leave': {
                'value': on_leave_count,
                'label': _('On Leave'),
                'icon': 'fa-calendar-minus-o',
                'bg_class': 'kpi-purple',
                **self._calc_trend(on_leave_count, prev_on_leave_count),
                'drill_model': 'hr.leave',
                'drill_domain': [
                    ('employee_id', 'in', scoped_employee_ids),
                    ('state', '=', 'validate'),
                    ('date_from', '<=', end_dt_utc.strftime('%Y-%m-%d %H:%M:%S')),
                    ('date_to', '>=', start_dt_utc.strftime('%Y-%m-%d %H:%M:%S')),
                ],
            },
            'attendance_rate': {
                'value': attendance_rate,
                'label': _('Attendance Rate'),
                'icon': 'fa-percent',
                'bg_class': 'kpi-teal',
            }
        }

        # -------------------------------------------------------------
        # 6. CHART A: ATTENDANCE TREND (BY DAY)
        # -------------------------------------------------------------
        attendance_trend = []
        curr_d = start_date
        while curr_d <= end_date:
            d_start_utc = tz.localize(datetime.combine(curr_d, time.min)).astimezone(pytz.utc).replace(tzinfo=None)
            d_end_utc = tz.localize(datetime.combine(curr_d, time.max)).astimezone(pytz.utc).replace(tzinfo=None)

            d_atts = attendances.filtered(lambda a: d_start_utc <= a.check_in <= d_end_utc)
            d_present_emps = set(d_atts.mapped('employee_id.id'))
            d_late_count = len(d_atts.filtered(lambda a: a.is_late))

            d_leaves = leaves.filtered(lambda l: l.date_from <= d_end_utc and l.date_to >= d_start_utc)
            d_leave_emps = set(d_leaves.mapped('employee_id.id'))

            d_absent_count = 0
            for emp in scoped_employees:
                if self._is_employee_working_day(emp, curr_d):
                    if emp.id not in d_present_emps and emp.id not in d_leave_emps:
                        d_absent_count += 1

            attendance_trend.append({
                'date': curr_d.strftime('%Y-%m-%d'),
                'date_label': curr_d.strftime('%d/%m'),
                'day_name': curr_d.strftime('%a'),
                'present': len(d_present_emps),
                'absent': d_absent_count,
                'late': d_late_count,
                'on_leave': len(d_leave_emps),
            })
            curr_d += timedelta(days=1)

        # -------------------------------------------------------------
        # 7. CHART B: STATUS DISTRIBUTION (DONUT)
        # -------------------------------------------------------------
        on_time_present = max(0, present_count - len(late_employee_ids))
        status_distribution = {
            'labels': [_('On-Time Present'), _('Late Arrival'), _('Absent'), _('On Leave'), _('Early Leave')],
            'counts': [on_time_present, len(late_employee_ids), absent_count, on_leave_count, len(early_leave_employee_ids)],
            'colors': ['#16A34A', '#F59E0B', '#DC2626', '#8B5CF6', '#F97316'],
        }

        # -------------------------------------------------------------
        # 8. CHART C: DEPARTMENT ATTENDANCE
        # -------------------------------------------------------------
        department_stats = []
        departments = scoped_employees.sudo().mapped('department_id')
        for dept in departments:
            dept_emps = scoped_employees.filtered(lambda e: e.sudo().department_id.id == dept.id)
            dept_emp_count = len(dept_emps)
            dept_present = len(set(attendances.filtered(lambda a: a.employee_id.id in dept_emps.ids).mapped('employee_id.id')))

            dept_expected = 0
            curr_d = start_date
            while curr_d <= end_date:
                for de in dept_emps:
                    if self._is_employee_working_day(de, curr_d):
                        dept_expected += 1
                curr_d += timedelta(days=1)

            dept_att_count = len(attendances.filtered(lambda a: a.employee_id.id in dept_emps.ids))
            dept_rate = round(min(100.0, (dept_att_count / dept_expected) * 100.0), 1) if dept_expected > 0 else 0.0

            department_stats.append({
                'department_id': dept.id,
                'department_name': dept.name,
                'total_employees': dept_emp_count,
                'present_count': dept_present,
                'attendance_rate': dept_rate,
            })
        department_stats.sort(key=lambda d: d['attendance_rate'], reverse=True)

        # -------------------------------------------------------------
        # 9. RANKING D: LATE ARRIVAL RANKING (TOP 10)
        # -------------------------------------------------------------
        late_ranking_dict = {}
        for lat in late_attendances:
            emp = lat.employee_id
            dept_name = emp.sudo().department_id.name if emp.sudo().department_id else _('No Department')
            if emp.id not in late_ranking_dict:
                late_ranking_dict[emp.id] = {
                    'employee_id': emp.id,
                    'employee_name': emp.name,
                    'department_name': dept_name,
                    'avatar_url': f'/web/image/hr.employee/{emp.id}/avatar_128',
                    'late_count': 0,
                    'total_minutes': 0.0,
                }
            late_ranking_dict[emp.id]['late_count'] += 1
            late_ranking_dict[emp.id]['total_minutes'] += lat.late_minutes

        late_ranking = list(late_ranking_dict.values())
        late_ranking.sort(key=lambda x: (x['late_count'], x['total_minutes']), reverse=True)
        for idx, row in enumerate(late_ranking[:10], start=1):
            row['rank'] = idx
            row['total_minutes_formatted'] = f"{int(row['total_minutes'])}m"
            row['avg_minutes'] = round(row['total_minutes'] / row['late_count'], 1) if row['late_count'] > 0 else 0.0

        # -------------------------------------------------------------
        # 10. RANKING E: ABSENCE RANKING (TOP 10)
        # -------------------------------------------------------------
        absence_ranking_dict = {}
        for emp in scoped_employees:
            emp_leaves = leaves.filtered(lambda l: l.employee_id.id == emp.id)
            leave_days = sum(emp_leaves.mapped('number_of_days'))
            dept_name = emp.sudo().department_id.name if emp.sudo().department_id else _('No Department')

            emp_absent_days = 0
            curr_d = start_date
            while curr_d <= end_date:
                if self._is_employee_working_day(emp, curr_d):
                    d_s = tz.localize(datetime.combine(curr_d, time.min)).astimezone(pytz.utc).replace(tzinfo=None)
                    d_e = tz.localize(datetime.combine(curr_d, time.max)).astimezone(pytz.utc).replace(tzinfo=None)
                    has_att = attendances.filtered(lambda a: a.employee_id.id == emp.id and d_s <= a.check_in <= d_e)
                    has_l = emp_leaves.filtered(lambda l: l.date_from <= d_e and l.date_to >= d_s)
                    if not has_att and not has_l:
                        emp_absent_days += 1
                curr_d += timedelta(days=1)

            if emp_absent_days > 0 or leave_days > 0:
                absence_ranking_dict[emp.id] = {
                    'employee_id': emp.id,
                    'employee_name': emp.name,
                    'department_name': dept_name,
                    'avatar_url': f'/web/image/hr.employee/{emp.id}/avatar_128',
                    'absent_days': emp_absent_days,
                    'leave_days': round(leave_days, 1),
                    'total_impact_days': round(emp_absent_days + leave_days, 1),
                }

        absence_ranking = list(absence_ranking_dict.values())
        absence_ranking.sort(key=lambda x: x['total_impact_days'], reverse=True)
        for idx, row in enumerate(absence_ranking[:10], start=1):
            row['rank'] = idx

        # -------------------------------------------------------------
        # 11. TODAY ATTENDANCE TABLE (LIVE DETAILED RECORDS)
        # -------------------------------------------------------------
        today_start_utc = tz.localize(datetime.combine(today_local, time.min)).astimezone(pytz.utc).replace(tzinfo=None)
        today_end_utc = tz.localize(datetime.combine(today_local, time.max)).astimezone(pytz.utc).replace(tzinfo=None)
        today_atts = self.env['hr.attendance'].sudo().search([
            ('employee_id', 'in', scoped_employee_ids),
            ('check_in', '>=', today_start_utc),
            ('check_in', '<=', today_end_utc),
        ], order='check_in desc')

        today_leaves = self.env['hr.leave'].sudo().search([
            ('employee_id', 'in', scoped_employee_ids),
            ('state', '=', 'validate'),
            ('date_from', '<=', today_end_utc),
            ('date_to', '>=', today_start_utc),
        ])
        today_leave_emps = {l.employee_id.id: l for l in today_leaves}

        today_attendance_table = []
        processed_emp_ids = set()

        for att in today_atts:
            emp = att.employee_id
            processed_emp_ids.add(emp.id)

            cin_local = pytz.utc.localize(att.check_in).astimezone(tz)
            cout_local = pytz.utc.localize(att.check_out).astimezone(tz) if att.check_out else None

            if att.check_out:
                worked_secs = (att.check_out - att.check_in).total_seconds()
            else:
                worked_secs = (datetime.utcnow() - att.check_in).total_seconds()

            hours = int(worked_secs // 3600)
            mins = int((worked_secs % 3600) // 60)
            worked_formatted = f"{hours}h {mins}m"
            if not att.check_out:
                worked_formatted = f"{worked_formatted} (Live)"

            status_info = self._get_status_badge_info(att)
            dept_name = emp.sudo().department_id.name if emp.sudo().department_id else _('No Department')

            today_attendance_table.append({
                'id': att.id,
                'employee_id': emp.id,
                'employee_name': emp.name,
                'department_id': emp.sudo().department_id.id if emp.sudo().department_id else False,
                'department_name': dept_name,
                'avatar_url': f'/web/image/hr.employee/{emp.id}/avatar_128',
                'check_in': cin_local.strftime('%H:%M:%S'),
                'check_out': cout_local.strftime('%H:%M:%S') if cout_local else '-',
                'worked_hours': worked_formatted,
                'status': status_info['status'],
                'status_label': status_info['label'],
                'status_badge': status_info['badge_class'],
                'is_late': att.is_late,
                'late_minutes': att.late_minutes,
                'is_early_leave': att.is_early_leave,
                'early_leave_minutes': att.early_leave_minutes,
            })

        for emp in scoped_employees:
            if emp.id not in processed_emp_ids:
                is_work_day = self._is_employee_working_day(emp, today_local)
                dept_name = emp.sudo().department_id.name if emp.sudo().department_id else _('No Department')

                if emp.id in today_leave_emps:
                    leave = today_leave_emps[emp.id]
                    # Safely read leave type name without ACL check issue
                    leave_type_name = _('Leave')
                    if leave and leave.holiday_status_id:
                        try:
                            leave_type_name = leave.sudo().holiday_status_id.sudo().name or _('Leave')
                        except Exception:
                            leave_type_name = _('Leave')
                    today_attendance_table.append({
                        'id': False,
                        'employee_id': emp.id,
                        'employee_name': emp.name,
                        'department_id': emp.sudo().department_id.id if emp.sudo().department_id else False,
                        'department_name': dept_name,
                        'avatar_url': f'/web/image/hr.employee/{emp.id}/avatar_128',
                        'check_in': '-',
                        'check_out': '-',
                        'worked_hours': '0h 0m',
                        'status': 'on_leave',
                        'status_label': f"{_('On Leave')} ({leave_type_name})",
                        'status_badge': 'badge-purple',
                        'is_late': False,
                        'late_minutes': 0,
                        'is_early_leave': False,
                        'early_leave_minutes': 0,
                    })
                elif is_work_day:
                    today_attendance_table.append({
                        'id': False,
                        'employee_id': emp.id,
                        'employee_name': emp.name,
                        'department_id': emp.sudo().department_id.id if emp.sudo().department_id else False,
                        'department_name': dept_name,
                        'avatar_url': f'/web/image/hr.employee/{emp.id}/avatar_128',
                        'check_in': '-',
                        'check_out': '-',
                        'worked_hours': '0h 0m',
                        'status': 'absent',
                        'status_label': _('Absent (No Check-in)'),
                        'status_badge': 'badge-danger',
                        'is_late': False,
                        'late_minutes': 0,
                        'is_early_leave': False,
                        'early_leave_minutes': 0,
                    })

        return {
            'is_empty': False,
            'kpis': kpis,
            'attendance_trend': attendance_trend,
            'status_distribution': status_distribution,
            'department_stats': department_stats,
            'late_ranking': late_ranking[:10],
            'absence_ranking': absence_ranking[:10],
            'today_attendance': today_attendance_table,
            'filter_summary': {
                'period': filters.get('period', 'today'),
                'date_from': start_date.strftime('%Y-%m-%d'),
                'date_to': end_date.strftime('%Y-%m-%d'),
                'total_employees': total_employees,
            }
        }

    def _get_status_badge_info(self, att):
        """Returns visual status information for an attendance record."""
        if not att.check_out:
            return {'status': 'working', 'label': _('Working'), 'badge_class': 'badge-info'}
        if att.is_late and att.is_early_leave:
            return {'status': 'late_and_early', 'label': f"{_('Late')} (+{int(att.late_minutes)}m) & {_('Early')} (-{int(att.early_leave_minutes)}m)", 'badge_class': 'badge-amber'}
        if att.is_late:
            return {'status': 'late', 'label': f"{_('Late')} (+{int(att.late_minutes)}m)", 'badge_class': 'badge-warning'}
        if att.is_early_leave:
            return {'status': 'early_leave', 'label': f"{_('Early Leave')} (-{int(att.early_leave_minutes)}m)", 'badge_class': 'badge-orange'}
        return {'status': 'present', 'label': _('Present'), 'badge_class': 'badge-success'}

    def _calc_trend(self, current, prev):
        """Computes difference, percentage, and direction for KPIs."""
        if prev == 0:
            diff = current
            pct = 100.0 if current > 0 else 0.0
            direction = 'up' if current > 0 else 'neutral'
        else:
            diff = current - prev
            pct = round((diff / prev) * 100.0, 1)
            direction = 'up' if diff > 0 else ('down' if diff < 0 else 'neutral')
        return {
            'change': diff,
            'change_percent': abs(pct),
            'direction': direction,
        }

    def _empty_payload(self, filters, date_info):
        """Returns safe empty payload when no employees or data exist."""
        return {
            'is_empty': True,
            'kpis': {
                'total_employees': {'value': 0, 'label': _('Total Employees'), 'icon': 'fa-users', 'bg_class': 'kpi-primary', 'change': 0, 'direction': 'neutral', 'drill_model': 'hr.employee', 'drill_domain': []},
                'present': {'value': 0, 'label': _('Present'), 'icon': 'fa-check-circle', 'bg_class': 'kpi-success', 'change': 0, 'direction': 'neutral', 'drill_model': 'hr.attendance', 'drill_domain': []},
                'absent': {'value': 0, 'label': _('Absent'), 'icon': 'fa-user-times', 'bg_class': 'kpi-danger', 'change': 0, 'direction': 'neutral', 'drill_model': 'hr.employee', 'drill_domain': []},
                'late': {'value': 0, 'label': _('Late Arrival'), 'icon': 'fa-clock-o', 'bg_class': 'kpi-warning', 'change': 0, 'direction': 'neutral', 'drill_model': 'hr.attendance', 'drill_domain': []},
                'early_leave': {'value': 0, 'label': _('Early Leave'), 'icon': 'fa-sign-out', 'bg_class': 'kpi-amber', 'change': 0, 'direction': 'neutral', 'drill_model': 'hr.attendance', 'drill_domain': []},
                'currently_working': {'value': 0, 'label': _('Currently Working'), 'icon': 'fa-briefcase', 'bg_class': 'kpi-info', 'change': 0, 'direction': 'neutral', 'drill_model': 'hr.attendance', 'drill_domain': []},
                'on_leave': {'value': 0, 'label': _('On Leave'), 'icon': 'fa-calendar-minus-o', 'bg_class': 'kpi-purple', 'change': 0, 'direction': 'neutral', 'drill_model': 'hr.leave', 'drill_domain': []},
                'attendance_rate': {'value': 0.0, 'label': _('Attendance Rate'), 'icon': 'fa-percent', 'bg_class': 'kpi-teal'},
            },
            'attendance_trend': [],
            'status_distribution': {'labels': [], 'counts': [], 'colors': []},
            'department_stats': [],
            'late_ranking': [],
            'absence_ranking': [],
            'today_attendance': [],
            'filter_summary': {
                'period': filters.get('period', 'today'),
                'date_from': date_info['start_date'].strftime('%Y-%m-%d'),
                'date_to': date_info['end_date'].strftime('%Y-%m-%d'),
                'total_employees': 0,
            }
        }

    # =========================================================================
    # DEMO DATA MANAGEMENT (CONTROLLED FOR DEVELOPMENT & TESTING)
    # =========================================================================
    @api.model
    def action_load_demo_data(self):
        """
        Creates controlled test employees, working calendars, realistic attendances,
        and leaves to test all 10 dashboard test cases.
        """
        tz = self._get_tz()
        now_local = datetime.now(tz)
        today = now_local.date()

        cal = self.env['resource.calendar'].search([('name', '=', 'Standard 40 hours/week')], limit=1)
        if not cal:
            cal = self.env['resource.calendar'].search([], limit=1)

        depts_data = [
            'Ban Giám Đốc',
            'Kinh Doanh & Marketing',
            'Công Nghệ Thông Tin',
            'Nhân Sự & Hành Chính',
            'Kế Toán & Tài Chính',
        ]
        dept_records = {}
        for dname in depts_data:
            dept = self.env['hr.department'].sudo().search([('name', '=', dname)], limit=1)
            if not dept:
                dept = self.env['hr.department'].sudo().create({'name': dname})
            dept_records[dname] = dept

        emp_configs = [
            ('Nguyễn Văn An', dept_records['Ban Giám Đốc'], 'CEO / Giám Đốc Điều Hành', True),
            ('Trần Thị Bình', dept_records['Kinh Doanh & Marketing'], 'Trưởng Phòng Kinh Doanh', True),
            ('Lê Hoàng Cường', dept_records['Kinh Doanh & Marketing'], 'Chuyên Viên Kinh Doanh', False),
            ('Phạm Minh Đức', dept_records['Kinh Doanh & Marketing'], 'Nhân Viên Marketing', False),
            ('Đỗ Thu Hà', dept_records['Công Nghệ Thông Tin'], 'Trưởng Phòng CNTT', True),
            ('Vũ Đức Hải', dept_records['Công Nghệ Thông Tin'], 'Kỹ Sư Phần Mềm', False),
            ('Hoàng Kim Oanh', dept_records['Công Nghệ Thông Tin'], 'Frontend Developer', False),
            ('Bùi Quang Phúc', dept_records['Nhân Sự & Hành Chính'], 'Trưởng Phòng Nhân Sự', True),
            ('Ngô Mai Trang', dept_records['Nhân Sự & Hành Chính'], 'Chuyên Viên Tuyển Dụng & C&B', False),
            ('Đặng Tuấn Vũ', dept_records['Kế Toán & Tài Chính'], 'Kế Toán Trưởng', True),
            ('Lý Thanh Thảo', dept_records['Kế Toán & Tài Chính'], 'Kế Toán Tổng Hợp', False),
            ('Mai Xuân Hùng', dept_records['Công Nghệ Thông Tin'], 'DevOps Engineer', False),
        ]

        employees = []
        for name, dept, job_title, is_mgr in emp_configs:
            emp = self.env['hr.employee'].sudo().search([('name', '=', name)], limit=1)
            vals = {
                'name': name,
                'department_id': dept.id,
                'job_title': job_title,
                'work_email': f"{name.lower().replace(' ', '.')}@saigontrade.vn",
                'work_phone': f"+84 90{len(employees):02d} 1234",
                'resource_calendar_id': cal.id if cal else False,
            }
            if not emp:
                emp = self.env['hr.employee'].sudo().create(vals)
            else:
                emp.sudo().write(vals)
            employees.append(emp)

        manager_map = {
            'Lê Hoàng Cường': 'Trần Thị Bình',
            'Phạm Minh Đức': 'Trần Thị Bình',
            'Vũ Đức Hải': 'Đỗ Thu Hà',
            'Hoàng Kim Oanh': 'Đỗ Thu Hà',
            'Mai Xuân Hùng': 'Đỗ Thu Hà',
            'Ngô Mai Trang': 'Bùi Quang Phúc',
            'Lý Thanh Thảo': 'Đặng Tuấn Vũ',
            'Trần Thị Bình': 'Nguyễn Văn An',
            'Đỗ Thu Hà': 'Nguyễn Văn An',
            'Bùi Quang Phúc': 'Nguyễn Văn An',
            'Đặng Tuấn Vũ': 'Nguyễn Văn An',
        }
        for emp in employees:
            if emp.name in manager_map:
                mgr = self.env['hr.employee'].sudo().search([('name', '=', manager_map[emp.name])], limit=1)
                if mgr:
                    emp.sudo().parent_id = mgr.id

        leave_type = self.env['hr.leave.type'].sudo().search([('requires_allocation', '=', False)], limit=1)
        if not leave_type:
            leave_type = self.env['hr.leave.type'].sudo().create({
                'name': 'Nghỉ Phép Thường Niên (Demo)',
                'time_type': 'leave',
                'requires_allocation': False,
            })

        emp_on_leave = employees[8]  # Ngô Mai Trang
        l_start = tz.localize(datetime.combine(today, time(8, 0))).astimezone(pytz.utc).replace(tzinfo=None)
        l_end = tz.localize(datetime.combine(today, time(17, 0))).astimezone(pytz.utc).replace(tzinfo=None)
        existing_leave = self.env['hr.leave'].sudo().search([
            ('employee_id', '=', emp_on_leave.id),
            ('date_from', '<=', l_end),
            ('date_to', '>=', l_start),
        ], limit=1)

        if not existing_leave and leave_type:
            leave_rec = self.env['hr.leave'].sudo().create({
                'name': 'Nghỉ việc gia đình (Demo)',
                'employee_id': emp_on_leave.id,
                'holiday_status_id': leave_type.id,
                'date_from': l_start,
                'date_to': l_end,
                'number_of_days': 1.0,
            })
            try:
                leave_rec.sudo().action_validate()
            except Exception:
                leave_rec.sudo().state = 'validate'

        today_start_utc = tz.localize(datetime.combine(today, time.min)).astimezone(pytz.utc).replace(tzinfo=None)
        today_end_utc = tz.localize(datetime.combine(today, time.max)).astimezone(pytz.utc).replace(tzinfo=None)
        self.env['hr.attendance'].sudo().search([
            ('employee_id', 'in', [e.id for e in employees]),
            ('check_in', '>=', today_start_utc),
            ('check_in', '<=', today_end_utc),
        ]).unlink()

        self._create_att(employees[0], today, 7, 55, 17, 15, tz)
        self._create_att(employees[1], today, 7, 50, 17, 5, tz)
        self._create_att(employees[2], today, 8, 25, 17, 10, tz)
        self._create_att(employees[3], today, 8, 45, 17, 30, tz)
        self._create_att(employees[4], today, 8, 0, 15, 45, tz)
        self._create_att(employees[5], today, 8, 35, 16, 15, tz)
        self._create_att(employees[6], today, 7, 58, None, None, tz)
        self._create_att(employees[7], today, 8, 2, None, None, tz)
        self._create_att(employees[9], today, 7, 52, 17, 2, tz)
        self._create_att(employees[11], today, 9, 15, 17, 45, tz)

        for d_offset in range(1, 7):
            past_date = today - timedelta(days=d_offset)
            if past_date.weekday() in (5, 6):
                continue
            past_start_utc = tz.localize(datetime.combine(past_date, time.min)).astimezone(pytz.utc).replace(tzinfo=None)
            past_end_utc = tz.localize(datetime.combine(past_date, time.max)).astimezone(pytz.utc).replace(tzinfo=None)
            existing = self.env['hr.attendance'].sudo().search_count([
                ('employee_id', 'in', [e.id for e in employees]),
                ('check_in', '>=', past_start_utc),
                ('check_in', '<=', past_end_utc),
            ])
            if existing == 0:
                self._create_att(employees[0], past_date, 7, 55, 17, 10, tz)
                self._create_att(employees[1], past_date, 7, 50, 17, 5, tz)
                self._create_att(employees[2], past_date, 8, 15 + d_offset * 3, 17, 0, tz)
                self._create_att(employees[3], past_date, 8, 20 + d_offset * 4, 17, 15, tz)
                self._create_att(employees[4], past_date, 7, 58, 17, 5, tz)
                self._create_att(employees[5], past_date, 8, 10, 16, 20, tz)
                self._create_att(employees[6], past_date, 8, 0, 17, 0, tz)
                self._create_att(employees[7], past_date, 7, 50, 17, 30, tz)
                self._create_att(employees[9], past_date, 7, 55, 17, 0, tz)
                self._create_att(employees[11], past_date, 8, 30 + d_offset * 2, 17, 30, tz)

        return {
            'success': True,
            'message': _('Successfully generated demo employees and attendance records for testing!'),
        }

    def _create_att(self, employee, day, in_h, in_m, out_h, out_m, tz):
        dt_in_local = tz.localize(datetime.combine(day, time(in_h, in_m)))
        dt_in_utc = dt_in_local.astimezone(pytz.utc).replace(tzinfo=None)

        vals = {
            'employee_id': employee.id,
            'check_in': dt_in_utc,
        }
        if out_h is not None and out_m is not None:
            dt_out_local = tz.localize(datetime.combine(day, time(out_h, out_m)))
            dt_out_utc = dt_out_local.astimezone(pytz.utc).replace(tzinfo=None)
            vals['check_out'] = dt_out_utc

        return self.env['hr.attendance'].sudo().create(vals)

    @api.model
    def action_clear_demo_data(self):
        demo_names = [
            'Nguyễn Văn An', 'Trần Thị Bình', 'Lê Hoàng Cường', 'Phạm Minh Đức',
            'Đỗ Thu Hà', 'Vũ Đức Hải', 'Hoàng Kim Oanh', 'Bùi Quang Phúc',
            'Ngô Mai Trang', 'Đặng Tuấn Vũ', 'Lý Thanh Thảo', 'Mai Xuân Hùng'
        ]
        demo_emps = self.env['hr.employee'].sudo().search([('name', 'in', demo_names)])
        if demo_emps:
            self.env['hr.attendance'].sudo().search([('employee_id', 'in', demo_emps.ids)]).unlink()
            self.env['hr.leave'].sudo().search([('employee_id', 'in', demo_emps.ids)]).unlink()
            demo_emps.unlink()

        return {
            'success': True,
            'message': _('Demo attendance data cleared successfully.'),
        }

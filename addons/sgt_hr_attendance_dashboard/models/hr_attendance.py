# -*- coding: utf-8 -*-
from odoo import models, fields, api
from datetime import datetime
import pytz


class HrAttendance(models.Model):
    _inherit = 'hr.attendance'

    is_late = fields.Boolean(
        string="Is Late",
        compute="_compute_attendance_metrics",
        store=True,
        index=True,
        help="Check-in was after the expected schedule start time."
    )
    late_minutes = fields.Float(
        string="Late (Minutes)",
        compute="_compute_attendance_metrics",
        store=True,
        help="Number of minutes late past the scheduled start time."
    )
    is_early_leave = fields.Boolean(
        string="Is Early Leave",
        compute="_compute_attendance_metrics",
        store=True,
        index=True,
        help="Check-out was before the expected schedule end time."
    )
    early_leave_minutes = fields.Float(
        string="Early Leave (Minutes)",
        compute="_compute_attendance_metrics",
        store=True,
        help="Number of minutes left early before the scheduled end time."
    )
    status = fields.Selection([
        ('working', 'Currently Working'),
        ('present', 'Present (On Time)'),
        ('late', 'Late Arrival'),
        ('early_leave', 'Early Leave'),
        ('late_and_early', 'Late & Early Leave'),
    ], string="Attendance Status", compute="_compute_attendance_metrics", store=True, index=True)

    def _get_employee_tz(self, employee):
        """Get employee timezone or fallback to user timezone or Asia/Ho_Chi_Minh."""
        if employee and employee.tz:
            try:
                return pytz.timezone(employee.tz)
            except Exception:
                pass
        if self.env.user.tz:
            try:
                return pytz.timezone(self.env.user.tz)
            except Exception:
                pass
        return pytz.timezone('Asia/Ho_Chi_Minh')

    def _get_day_schedule(self, employee, check_date):
        """
        Returns (expected_start_hour, expected_end_hour, is_working_day) as decimal hours.
        E.g. (8.0, 17.0, True).
        """
        calendar = employee.resource_calendar_id or employee.company_id.resource_calendar_id
        weekday = str(check_date.weekday())  # 0 is Monday, 6 is Sunday
        if calendar:
            attendances = calendar.attendance_ids.filtered(
                lambda a: a.dayofweek == weekday and getattr(a, 'day_period', '') != 'lunch'
            )
            if attendances:
                start_hour = min(attendances.mapped('hour_from'))
                end_hour = max(attendances.mapped('hour_to'))
                return start_hour, end_hour, True
            return 8.0, 17.0, False
        # Fallback if no calendar
        return 8.0, 17.0, weekday not in ('5', '6')

    @api.depends('employee_id', 'check_in', 'check_out')
    def _compute_attendance_metrics(self):
        for att in self:
            if not att.check_in or not att.employee_id:
                att.is_late = False
                att.late_minutes = 0.0
                att.is_early_leave = False
                att.early_leave_minutes = 0.0
                att.status = 'working' if att.check_in and not att.check_out else 'present'
                continue

            tz = att._get_employee_tz(att.employee_id)
            # Localize check-in
            check_in_utc = pytz.utc.localize(att.check_in) if not att.check_in.tzinfo else att.check_in
            check_in_local = check_in_utc.astimezone(tz)
            start_hour, end_hour, is_working_day = att._get_day_schedule(att.employee_id, check_in_local.date())

            if not is_working_day:
                # If working on a scheduled day off/weekend, not penalized as late/early leave
                att.is_late = False
                att.late_minutes = 0.0
                att.is_early_leave = False
                att.early_leave_minutes = 0.0
                att.status = 'working' if not att.check_out else 'present'
                continue

            check_in_hour_dec = check_in_local.hour + check_in_local.minute / 60.0 + check_in_local.second / 3600.0

            # 1-minute grace tolerance to avoid false positives for clock tick
            if check_in_hour_dec > (start_hour + 1.0 / 60.0):
                att.is_late = True
                att.late_minutes = round((check_in_hour_dec - start_hour) * 60.0, 1)
            else:
                att.is_late = False
                att.late_minutes = 0.0

            # Localize check-out
            if att.check_out:
                check_out_utc = pytz.utc.localize(att.check_out) if not att.check_out.tzinfo else att.check_out
                check_out_local = check_out_utc.astimezone(tz)
                check_out_hour_dec = check_out_local.hour + check_out_local.minute / 60.0 + check_out_local.second / 3600.0

                if check_out_hour_dec < (end_hour - 1.0 / 60.0):
                    att.is_early_leave = True
                    att.early_leave_minutes = round((end_hour - check_out_hour_dec) * 60.0, 1)
                else:
                    att.is_early_leave = False
                    att.early_leave_minutes = 0.0
            else:
                att.is_early_leave = False
                att.early_leave_minutes = 0.0

            # Set status
            if not att.check_out:
                att.status = 'working'
            elif att.is_late and att.is_early_leave:
                att.status = 'late_and_early'
            elif att.is_late:
                att.status = 'late'
            elif att.is_early_leave:
                att.status = 'early_leave'
            else:
                att.status = 'present'

# -*- coding: utf-8 -*-
{
    "name": "SGT HR Attendance Dashboard",
    "version": "19.0.1.0.0",
    "category": "Human Resources/Attendances",
    "summary": "Enterprise HR Attendance Dashboard with Real-time KPIs, Charts, Drill-downs & Analytics (Task 22)",
    "description": """
SaigonTrade HR Attendance Dashboard
===================================
Professional Attendance Dashboard designed for HR Managers and Supervisors:
- Real-time KPI Cards: Total Employees, Present, Absent, Late, Early Leave, Currently Working, On Leave.
- Multi-dimensional Filtering: Today, This Week, This Month, Custom Date Range, Department, Employee, Manager, Company.
- Interactive Visual Analytics: Attendance Trend, Status Distribution, Department Attendance Rate, Late Arrival Ranking, Absence Ranking.
- Live Today Attendance Table with real-time status badges, search, sort, pagination.
- Full Drill-down capabilities to native Odoo records.
- Working calendar integration via resource.calendar for accurate late/early leave detection.
- Auto-refresh options (Off, 30s, 1m, 5m).
- Responsive SaigonTrade Enterprise theme.
    """,
    "author": "SaigonTrade / Antigravity Team",
    "license": "LGPL-3",
    "depends": [
        "base",
        "hr",
        "hr_attendance",
        "hr_holidays",
        "web",
    ],
    "data": [
        "security/ir.model.access.csv",
        "views/hr_attendance_views.xml",
        "views/hr_attendance_dashboard_views.xml",
    ],
    "assets": {
        "web.assets_backend": [
            ("include", "web.chartjs_lib"),
            "sgt_hr_attendance_dashboard/static/src/css/hr_attendance_dashboard.css",
            "sgt_hr_attendance_dashboard/static/src/components/kpi_card/kpi_card.js",
            "sgt_hr_attendance_dashboard/static/src/components/kpi_card/kpi_card.xml",
            "sgt_hr_attendance_dashboard/static/src/components/filter_bar/filter_bar.js",
            "sgt_hr_attendance_dashboard/static/src/components/filter_bar/filter_bar.xml",
            "sgt_hr_attendance_dashboard/static/src/components/attendance_chart/attendance_chart.js",
            "sgt_hr_attendance_dashboard/static/src/components/attendance_chart/attendance_chart.xml",
            "sgt_hr_attendance_dashboard/static/src/components/status_donut_chart/status_donut_chart.js",
            "sgt_hr_attendance_dashboard/static/src/components/status_donut_chart/status_donut_chart.xml",
            "sgt_hr_attendance_dashboard/static/src/components/department_chart/department_chart.js",
            "sgt_hr_attendance_dashboard/static/src/components/department_chart/department_chart.xml",
            "sgt_hr_attendance_dashboard/static/src/components/rankings_table/rankings_table.js",
            "sgt_hr_attendance_dashboard/static/src/components/rankings_table/rankings_table.xml",
            "sgt_hr_attendance_dashboard/static/src/components/attendance_table/attendance_table.js",
            "sgt_hr_attendance_dashboard/static/src/components/attendance_table/attendance_table.xml",
            "sgt_hr_attendance_dashboard/static/src/hr_attendance_dashboard.js",
            "sgt_hr_attendance_dashboard/static/src/hr_attendance_dashboard.xml",
        ],
    },
    "application": True,
    "installable": True,
    "auto_install": False,
}

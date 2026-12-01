/** @odoo-module **/
import { Component, onMounted, onWillStart, onWillUnmount, useState } from "@odoo/owl";
import { registry } from "@web/core/registry";
import { useService } from "@web/core/utils/hooks";
import { loadBundle } from "@web/core/assets";

import { KpiCard } from "./components/kpi_card/kpi_card";
import { FilterBar } from "./components/filter_bar/filter_bar";
import { AttendanceChart } from "./components/attendance_chart/attendance_chart";
import { StatusDonutChart } from "./components/status_donut_chart/status_donut_chart";
import { DepartmentChart } from "./components/department_chart/department_chart";
import { RankingsTable } from "./components/rankings_table/rankings_table";
import { AttendanceTable } from "./components/attendance_table/attendance_table";

export class HrAttendanceDashboard extends Component {
    static template = "sgt_hr_attendance_dashboard.HrAttendanceDashboard";
    static components = {
        KpiCard,
        FilterBar,
        AttendanceChart,
        StatusDonutChart,
        DepartmentChart,
        RankingsTable,
        AttendanceTable,
    };

    setup() {
        this.orm = useService("orm");
        this.notification = useService("notification");
        this.actionService = useService("action");

        this.refreshTimer = null;

        this.state = useState({
            loading: true,
            error: null,
            is_empty: false,
            autoRefreshInterval: 0,

            filters: {
                period: "today",
                date_from: "",
                date_to: "",
                department_id: "all",
                employee_id: "all",
                manager_id: "all",
                company_id: "all",
            },

            filterOptions: {
                departments: [],
                employees: [],
                managers: [],
                companies: [],
                current_user: {},
            },

            kpis: {},
            attendanceTrend: [],
            statusDistribution: {},
            departmentStats: [],
            lateRanking: [],
            absenceRanking: [],
            todayAttendance: [],
        });

        onWillStart(async () => {
            try {
                await loadBundle("web.chartjs_lib");
            } catch (err) {
                console.warn("Could not load web.chartjs_lib bundle:", err);
            }
        });

        onMounted(async () => {
            await this.loadFilterOptions();
            await this.fetchDashboardData();
        });

        onWillUnmount(() => {
            this.clearAutoRefresh();
        });
    }

    // -------------------------------------------------------------
    // DATA FETCHING & FILTER MANAGEMENT
    // -------------------------------------------------------------
    async loadFilterOptions() {
        try {
            const options = await this.orm.call("hr.attendance.dashboard", "get_filter_options", []);
            this.state.filterOptions = options;
        } catch (e) {
            console.error("Failed to load filter options:", e);
        }
    }

    async fetchDashboardData(showLoading = true) {
        if (showLoading) {
            this.state.loading = true;
        }
        this.state.error = null;

        try {
            const data = await this.orm.call("hr.attendance.dashboard", "get_dashboard_data", [
                this.state.filters,
            ]);

            this.state.is_empty = data.is_empty;
            this.state.kpis = data.kpis || {};
            this.state.attendanceTrend = data.attendance_trend || [];
            this.state.statusDistribution = data.status_distribution || {};
            this.state.departmentStats = data.department_stats || [];
            this.state.lateRanking = data.late_ranking || [];
            this.state.absenceRanking = data.absence_ranking || [];
            this.state.todayAttendance = data.today_attendance || [];

            if (data.filter_summary) {
                if (!this.state.filters.date_from) {
                    this.state.filters.date_from = data.filter_summary.date_from;
                }
                if (!this.state.filters.date_to) {
                    this.state.filters.date_to = data.filter_summary.date_to;
                }
            }
        } catch (e) {
            console.error("Error fetching attendance dashboard data:", e);
            this.state.error = e.message || "Failed to load dashboard data.";
        } finally {
            if (showLoading) {
                this.state.loading = false;
            }
        }
    }

    onFilterChange(field, value) {
        this.state.filters[field] = value;
    }

    onPeriodChange(period) {
        this.state.filters.period = period;
        this.fetchDashboardData(true);
    }

    applyFilters() {
        this.fetchDashboardData(true);
    }

    resetFilters() {
        this.state.filters = {
            period: "today",
            date_from: "",
            date_to: "",
            department_id: "all",
            employee_id: "all",
            manager_id: "all",
            company_id: "all",
        };
        this.fetchDashboardData(true);
    }

    // -------------------------------------------------------------
    // AUTO REFRESH
    // -------------------------------------------------------------
    onAutoRefreshChange(intervalMs) {
        this.state.autoRefreshInterval = intervalMs;
        this.clearAutoRefresh();

        if (intervalMs > 0) {
            this.refreshTimer = setInterval(() => {
                this.fetchDashboardData(false);
            }, intervalMs);
            this.notification.add(`Auto-refresh enabled (${intervalMs / 1000}s)`, {
                type: "info",
            });
        } else {
            this.notification.add("Auto-refresh disabled", { type: "info" });
        }
    }

    clearAutoRefresh() {
        if (this.refreshTimer) {
            clearInterval(this.refreshTimer);
            this.refreshTimer = null;
        }
    }

    // -------------------------------------------------------------
    // DRILL-DOWN ACTIONS (NATIVE ODOO VIEWS)
    // -------------------------------------------------------------
    onKpiClick(card) {
        if (!card || !card.drill_model) return;

        this.actionService.doAction({
            type: "ir.actions.act_window",
            name: `${card.label} Records`,
            res_model: card.drill_model,
            views: [
                [false, "list"],
                [false, "form"],
            ],
            domain: card.drill_domain || [],
            target: "current",
        });
    }

    onDepartmentFilter(deptId) {
        this.state.filters.department_id = deptId;
        this.applyFilters();
    }

    onEmployeeClick(empId) {
        if (!empId) return;
        this.actionService.doAction({
            type: "ir.actions.act_window",
            name: "Employee Profile",
            res_model: "hr.employee",
            res_id: empId,
            views: [[false, "form"]],
            target: "current",
        });
    }

    onAttendanceClick(attId) {
        if (!attId) return;
        this.actionService.doAction({
            type: "ir.actions.act_window",
            name: "Attendance Record",
            res_model: "hr.attendance",
            res_id: attId,
            views: [[false, "form"]],
            target: "current",
        });
    }

    onViewAllLate() {
        const lateCard = this.state.kpis.late;
        const domain = lateCard && lateCard.drill_domain ? lateCard.drill_domain : [["is_late", "=", true]];
        this.actionService.doAction({
            type: "ir.actions.act_window",
            name: "Late Arrival Records",
            res_model: "hr.attendance",
            views: [
                [false, "list"],
                [false, "form"],
            ],
            domain: domain,
            target: "current",
        });
    }

    // -------------------------------------------------------------
    // DEMO DATA ACTIONS
    // -------------------------------------------------------------
    async onLoadDemoData() {
        try {
            this.state.loading = true;
            const res = await this.orm.call("hr.attendance.dashboard", "action_load_demo_data", []);
            this.notification.add(res.message || "Demo data loaded successfully!", {
                type: "success",
            });
            await this.loadFilterOptions();
            await this.fetchDashboardData(true);
        } catch (e) {
            console.error("Failed to load demo data:", e);
            this.notification.add("Failed to load demo data: " + e.message, { type: "danger" });
            this.state.loading = false;
        }
    }

    async onClearDemoData() {
        try {
            this.state.loading = true;
            const res = await this.orm.call("hr.attendance.dashboard", "action_clear_demo_data", []);
            this.notification.add(res.message || "Demo data cleared.", {
                type: "info",
            });
            await this.loadFilterOptions();
            await this.fetchDashboardData(true);
        } catch (e) {
            console.error("Failed to clear demo data:", e);
            this.notification.add("Failed to clear demo data: " + e.message, { type: "danger" });
            this.state.loading = false;
        }
    }
}

// Register OWL Client Action into Odoo 19 actions registry
registry.category("actions").add("hr_attendance_dashboard", HrAttendanceDashboard);

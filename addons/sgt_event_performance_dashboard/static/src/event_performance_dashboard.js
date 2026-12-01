/** @odoo-module **/
import { Component, onMounted, onWillStart, onWillUnmount, useRef, useState } from "@odoo/owl";
import { registry } from "@web/core/registry";
import { useService } from "@web/core/utils/hooks";

export class EventPerformanceDashboard extends Component {
    static template = "sgt_event_performance_dashboard.EventPerformanceDashboard";

    setup() {
        this.orm = useService("orm");
        this.notification = useService("notification");
        this.actionService = useService("action");

        this.comparisonCanvasRef = useRef("comparisonCanvas");
        this.countryCanvasRef = useRef("countryCanvas");
        this.funnelCanvasRef = useRef("funnelCanvas");

        this.comparisonChartInstance = null;
        this.countryChartInstance = null;
        this.funnelChartInstance = null;

        this.state = useState({
            loading: true,
            activeTab: "comparison",
            filters: {
                event_id: "all",
                user_id: "all",
                country_id: "all",
                period: "all",
                date_from: "",
                date_to: "",
            },
            filterOptions: {
                events: [],
                salespersons: [],
                countries: [],
                current_user: {},
            },
            data: {
                event_title: "Tất Cả Sự Kiện & Hội Chợ",
                event_location: "",
                event_dates: "",
                is_single_event: false,
                period_label: "All",
                date_from: "",
                date_to: "",
                kpis: [],
                event_comparison: [],
                comparison_chart: {
                    labels: [],
                    revenues: [],
                    costs: [],
                    rois: [],
                },
                country_breakdown: [],
                pipeline_funnel: [],
                top_salespersons: [],
                recent_leads: [],
            },
        });

        onWillStart(async () => {
            await this.loadFilterOptions();
            await this.fetchDashboardData();
        });

        onMounted(() => {
            this.renderAllCharts();
        });

        onWillUnmount(() => {
            this.destroyAllCharts();
        });
    }

    async loadFilterOptions() {
        try {
            const res = await this.orm.call("event.performance.dashboard", "get_filter_options", []);
            this.state.filterOptions = res || {};
        } catch (e) {
            console.error("Failed to load event filter options:", e);
        }
    }

    async fetchDashboardData() {
        try {
            this.state.loading = true;
            const res = await this.orm.call("event.performance.dashboard", "get_dashboard_data", [this.state.filters]);
            this.state.data = res || {};
            this.state.loading = false;

            // Re-render Chart.js on next tick
            setTimeout(() => {
                this.renderAllCharts();
            }, 50);
        } catch (e) {
            console.error("Failed to fetch event performance dashboard data:", e);
            this.notification.add("Không thể tải dữ liệu Event Dashboard: " + e.message, { type: "danger" });
            this.state.loading = false;
        }
    }

    // -------------------------------------------------------------
    // BỘ LỌC DỮ LIỆU (FILTERS)
    // -------------------------------------------------------------
    onEventChange(ev) {
        this.state.filters.event_id = ev.target.value;
        this.fetchDashboardData();
    }

    onUserChange(ev) {
        this.state.filters.user_id = ev.target.value;
        this.fetchDashboardData();
    }

    onCountryChange(ev) {
        this.state.filters.country_id = ev.target.value;
        this.fetchDashboardData();
    }

    onPeriodChange(ev) {
        this.state.filters.period = ev.target.value;
        this.fetchDashboardData();
    }

    onCustomDateApply() {
        if (this.state.filters.date_from && this.state.filters.date_to) {
            this.state.filters.period = "custom";
            this.fetchDashboardData();
        }
    }

    onResetFilters() {
        this.state.filters = {
            event_id: "all",
            user_id: "all",
            country_id: "all",
            period: "all",
            date_from: "",
            date_to: "",
        };
        this.fetchDashboardData();
    }

    setTab(tab) {
        this.state.activeTab = tab;
    }

    // -------------------------------------------------------------
    // VẼ BIỂU ĐỒ TRỰC QUAN (CHART.JS)
    // -------------------------------------------------------------
    destroyAllCharts() {
        if (this.comparisonChartInstance) {
            try { this.comparisonChartInstance.destroy(); } catch (e) {}
            this.comparisonChartInstance = null;
        }
        if (this.countryChartInstance) {
            try { this.countryChartInstance.destroy(); } catch (e) {}
            this.countryChartInstance = null;
        }
        if (this.funnelChartInstance) {
            try { this.funnelChartInstance.destroy(); } catch (e) {}
            this.funnelChartInstance = null;
        }
    }

    renderAllCharts() {
        if (!window.Chart) {
            return;
        }
        this.renderComparisonChart();
        this.renderCountryChart();
        this.renderFunnelChart();
    }

    renderComparisonChart() {
        if (this.comparisonChartInstance) {
            try { this.comparisonChartInstance.destroy(); } catch (e) {}
            this.comparisonChartInstance = null;
        }
        const canvas = this.comparisonCanvasRef.el;
        if (!canvas) return;

        const chartData = this.state.data.comparison_chart || {};
        const labels = chartData.labels || [];
        const revenues = chartData.revenues || [];
        const costs = chartData.costs || [];
        const rois = chartData.rois || [];

        this.comparisonChartInstance = new window.Chart(canvas, {
            type: "bar",
            data: {
                labels: labels,
                datasets: [
                    {
                        label: "Doanh thu chốt (VND)",
                        data: revenues,
                        backgroundColor: "#2563eb",
                        borderRadius: 6,
                        yAxisID: "y",
                        order: 2,
                    },
                    {
                        label: "Chi phí tổ chức (VND)",
                        data: costs,
                        backgroundColor: "#ef4444",
                        borderRadius: 6,
                        yAxisID: "y",
                        order: 3,
                    },
                    {
                        label: "Chỉ số ROI (%)",
                        data: rois,
                        type: "line",
                        borderColor: "#10b981",
                        backgroundColor: "#10b981",
                        borderWidth: 3,
                        pointBackgroundColor: "#ffffff",
                        pointBorderColor: "#10b981",
                        pointBorderWidth: 2,
                        pointRadius: 5,
                        yAxisID: "y1",
                        tension: 0.2,
                        order: 1,
                    },
                ],
            },
            options: {
                responsive: true,
                maintainAspectRatio: false,
                plugins: {
                    legend: {
                        position: "top",
                        labels: { font: { size: 12 } },
                    },
                    tooltip: {
                        callbacks: {
                            label: function (ctx) {
                                const val = ctx.raw || 0;
                                if (ctx.dataset.label.includes("ROI")) {
                                    return ` ROI: ${val >= 0 ? "+" : ""}${val.toFixed(1)}%`;
                                }
                                return ` ${ctx.dataset.label}: ${val.toLocaleString("vi-VN")} ₫`;
                            },
                        },
                    },
                },
                scales: {
                    y: {
                        type: "linear",
                        display: true,
                        position: "left",
                        beginAtZero: true,
                        grid: { color: "#f1f5f9" },
                        ticks: {
                            callback: function (val) {
                                if (val >= 1e9) return (val / 1e9).toFixed(1) + " tỷ";
                                if (val >= 1e6) return (val / 1e6).toFixed(0) + " tr";
                                if (val >= 1e3) return (val / 1e3).toFixed(0) + "k";
                                return val;
                            },
                        },
                    },
                    y1: {
                        type: "linear",
                        display: true,
                        position: "right",
                        grid: { drawOnChartArea: false },
                        ticks: {
                            callback: function (val) {
                                return val + "%";
                            },
                        },
                    },
                    x: {
                        grid: { display: false },
                        ticks: {
                            maxRotation: 25,
                            minRotation: 0,
                            font: { size: 11 },
                        },
                    },
                },
            },
        });
    }

    renderCountryChart() {
        if (this.countryChartInstance) {
            try { this.countryChartInstance.destroy(); } catch (e) {}
            this.countryChartInstance = null;
        }
        const canvas = this.countryCanvasRef.el;
        if (!canvas) return;

        const countries = this.state.data.country_breakdown || [];
        const labels = countries.map((c) => c.country_name);
        const counts = countries.map((c) => c.count);
        const colors = ["#2563eb", "#0ea5e9", "#10b981", "#f59e0b", "#8b5cf6", "#ec4899", "#94a3b8"];

        this.countryChartInstance = new window.Chart(canvas, {
            type: "doughnut",
            data: {
                labels: labels,
                datasets: [
                    {
                        data: counts,
                        backgroundColor: colors.slice(0, labels.length),
                        borderWidth: 2,
                        borderColor: "#ffffff",
                    },
                ],
            },
            options: {
                responsive: true,
                maintainAspectRatio: false,
                cutout: "65%",
                plugins: {
                    legend: {
                        position: "bottom",
                        labels: { boxWidth: 12, font: { size: 11 } },
                    },
                    tooltip: {
                        callbacks: {
                            label: function (ctx) {
                                const item = countries[ctx.dataIndex];
                                return ` ${item.country_name}: ${item.count} leads (${item.revenue_formatted})`;
                            },
                        },
                    },
                },
            },
        });
    }

    renderFunnelChart() {
        if (this.funnelChartInstance) {
            try { this.funnelChartInstance.destroy(); } catch (e) {}
            this.funnelChartInstance = null;
        }
        const canvas = this.funnelCanvasRef.el;
        if (!canvas) return;

        const funnel = this.state.data.pipeline_funnel || [];
        const labels = funnel.map((f) => f.stage_name);
        const counts = funnel.map((f) => f.count);
        const colors = funnel.map((f) => f.color || "#3b82f6");

        this.funnelChartInstance = new window.Chart(canvas, {
            type: "bar",
            data: {
                labels: labels,
                datasets: [
                    {
                        label: "Số lượng cơ hội",
                        data: counts,
                        backgroundColor: colors,
                        borderRadius: 6,
                    },
                ],
            },
            options: {
                indexAxis: "y",
                responsive: true,
                maintainAspectRatio: false,
                plugins: {
                    legend: { display: false },
                    tooltip: {
                        callbacks: {
                            label: function (ctx) {
                                const item = funnel[ctx.dataIndex];
                                return ` ${item.count} cơ hội | Giá trị: ${item.revenue_formatted}`;
                            },
                        },
                    },
                },
                scales: {
                    x: {
                        beginAtZero: true,
                        grid: { color: "#f1f5f9" },
                        ticks: { stepSize: 1 },
                    },
                    y: {
                        grid: { display: false },
                    },
                },
            },
        });
    }

    // -------------------------------------------------------------
    // YÊU CẦU NÂNG CAO: DRILL-DOWN VÀO RECORD ODOO
    // -------------------------------------------------------------
    onKpiClick(card) {
        if (!card || !card.drill_model) return;
        this.actionService.doAction({
            type: "ir.actions.act_window",
            name: card.drill_name || card.label,
            res_model: card.drill_model,
            views: [
                [false, "list"],
                [false, "form"],
            ],
            domain: card.drill_domain || [],
            target: "current",
        });
    }

    onEventRowClick(evt) {
        if (!evt || !evt.drill_domain) return;
        this.actionService.doAction({
            type: "ir.actions.act_window",
            name: evt.drill_name || `Leads từ ${evt.name}`,
            res_model: evt.drill_model || "crm.lead",
            views: [
                [false, "list"],
                [false, "kanban"],
                [false, "form"],
            ],
            domain: evt.drill_domain,
            target: "current",
        });
    }

    onCountryClick(item) {
        if (!item || !item.drill_domain) return;
        this.actionService.doAction({
            type: "ir.actions.act_window",
            name: item.drill_name || `Leads Quốc Gia: ${item.country_name}`,
            res_model: "crm.lead",
            views: [
                [false, "list"],
                [false, "form"],
            ],
            domain: item.drill_domain,
            target: "current",
        });
    }

    onFunnelStageClick(stage) {
        if (!stage || !stage.drill_domain) return;
        this.actionService.doAction({
            type: "ir.actions.act_window",
            name: stage.drill_name || `Leads: ${stage.stage_name}`,
            res_model: "crm.lead",
            views: [
                [false, "kanban"],
                [false, "list"],
                [false, "form"],
            ],
            domain: stage.drill_domain,
            target: "current",
        });
    }

    onSalespersonClick(sp) {
        if (!sp || !sp.drill_domain) return;
        this.actionService.doAction({
            type: "ir.actions.act_window",
            name: sp.drill_name || `Leads của ${sp.name}`,
            res_model: "crm.lead",
            views: [
                [false, "list"],
                [false, "form"],
            ],
            domain: sp.drill_domain,
            target: "current",
        });
    }

    onRecordClick(model, id) {
        if (!model || !id) return;
        this.actionService.doAction({
            type: "ir.actions.act_window",
            res_model: model,
            res_id: id,
            views: [[false, "form"]],
            target: "current",
        });
    }
}

// Đăng ký OWL Client Action vào registry Odoo 19
registry.category("actions").add("event_performance_dashboard", EventPerformanceDashboard);

/** @odoo-module **/
import { Component, onMounted, onWillStart, onWillUnmount, useRef, useEffect, useState } from "@odoo/owl";
import { registry } from "@web/core/registry";
import { useService } from "@web/core/utils/hooks";

export class ExecutiveSalesDashboard extends Component {
    static template = "sgt_executive_sales_dashboard.ExecutiveSalesDashboard";

    setup() {
        this.orm = useService("orm");
        this.notification = useService("notification");
        this.actionService = useService("action");

        this.revenueCanvasRef = useRef("revenueCanvas");
        this.sourceCanvasRef = useRef("sourceCanvas");
        this.funnelCanvasRef = useRef("funnelCanvas");

        this.revenueChartInstance = null;
        this.sourceChartInstance = null;
        this.funnelChartInstance = null;

        this.state = useState({
            loading: true,
            activeTab: "orders",
            filters: {
                period: "this_year",
                team_id: "all",
                source_id: "all",
                user_id: "all",
                date_from: "",
                date_to: "",
            },
            filterOptions: {
                teams: [],
                sources: [],
                salespersons: [],
                current_user: {},
            },
            data: {
                period_label: "",
                date_from: "",
                date_to: "",
                kpis: [],
                revenue_trend: [],
                pipeline_funnel: [],
                top_salespersons: [],
                source_breakdown: [],
                recent_orders: [],
                recent_deals: [],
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
            const res = await this.orm.call("sales.executive.dashboard", "get_filter_options", []);
            this.state.filterOptions = res || {};
        } catch (e) {
            console.error("Failed to load dashboard filter options:", e);
        }
    }

    async fetchDashboardData() {
        try {
            this.state.loading = true;
            const res = await this.orm.call("sales.executive.dashboard", "get_dashboard_data", [this.state.filters]);
            this.state.data = res || {};
            this.state.loading = false;

            // Re-render charts on next tick
            setTimeout(() => {
                this.renderAllCharts();
            }, 50);
        } catch (e) {
            console.error("Failed to fetch executive sales dashboard data:", e);
            this.notification.add("Không thể tải dữ liệu Dashboard: " + e.message, { type: "danger" });
            this.state.loading = false;
        }
    }

    // -------------------------------------------------------------
    // BỘ LỌC DỮ LIỆU (FILTERS)
    // -------------------------------------------------------------
    onPeriodChange(ev) {
        this.state.filters.period = ev.target.value;
        this.fetchDashboardData();
    }

    onTeamChange(ev) {
        this.state.filters.team_id = ev.target.value;
        this.fetchDashboardData();
    }

    onSourceChange(ev) {
        this.state.filters.source_id = ev.target.value;
        this.fetchDashboardData();
    }

    onUserChange(ev) {
        this.state.filters.user_id = ev.target.value;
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
            period: "this_year",
            team_id: "all",
            source_id: "all",
            user_id: "all",
            date_from: "",
            date_to: "",
        };
        this.fetchDashboardData();
    }

    setTab(tab) {
        this.state.activeTab = tab;
    }

    // -------------------------------------------------------------
    // BIỂU ĐỒ TRỰC QUAN (CHART.JS)
    // -------------------------------------------------------------
    destroyAllCharts() {
        if (this.revenueChartInstance) {
            try { this.revenueChartInstance.destroy(); } catch (e) {}
            this.revenueChartInstance = null;
        }
        if (this.sourceChartInstance) {
            try { this.sourceChartInstance.destroy(); } catch (e) {}
            this.sourceChartInstance = null;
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
        this.renderRevenueChart();
        this.renderSourceChart();
        this.renderFunnelChart();
    }

    renderRevenueChart() {
        if (this.revenueChartInstance) {
            try { this.revenueChartInstance.destroy(); } catch (e) {}
            this.revenueChartInstance = null;
        }
        const canvas = this.revenueCanvasRef.el;
        if (!canvas) return;

        const trendData = this.state.data.revenue_trend || [];
        const labels = trendData.map((d) => d.label);
        const revenues = trendData.map((d) => d.revenue);
        const wonRevs = trendData.map((d) => d.won_revenue);

        this.revenueChartInstance = new window.Chart(canvas, {
            type: "bar",
            data: {
                labels: labels,
                datasets: [
                    {
                        label: "Doanh số chốt (VND)",
                        data: revenues,
                        backgroundColor: "#2563eb",
                        borderRadius: 6,
                        order: 2,
                    },
                    {
                        label: "Doanh thu Deal Won (VND)",
                        data: wonRevs,
                        type: "line",
                        borderColor: "#f59e0b",
                        backgroundColor: "#f59e0b",
                        borderWidth: 3,
                        pointBackgroundColor: "#ffffff",
                        pointBorderColor: "#f59e0b",
                        pointBorderWidth: 2,
                        pointRadius: 5,
                        tension: 0.3,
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
                        labels: { font: { size: 12, family: "Arial, sans-serif" } },
                    },
                    tooltip: {
                        callbacks: {
                            label: function (ctx) {
                                const val = ctx.raw || 0;
                                return `${ctx.dataset.label}: ${val.toLocaleString("vi-VN")} ₫`;
                            },
                        },
                    },
                },
                scales: {
                    y: {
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
                    x: {
                        grid: { display: false },
                    },
                },
            },
        });
    }

    renderSourceChart() {
        if (this.sourceChartInstance) {
            try { this.sourceChartInstance.destroy(); } catch (e) {}
            this.sourceChartInstance = null;
        }
        const canvas = this.sourceCanvasRef.el;
        if (!canvas) return;

        const sources = this.state.data.source_breakdown || [];
        const labels = sources.map((s) => s.source_name);
        const counts = sources.map((s) => s.count);
        const colors = ["#2563eb", "#0ea5e9", "#10b981", "#f59e0b", "#8b5cf6", "#ec4899", "#94a3b8"];

        this.sourceChartInstance = new window.Chart(canvas, {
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
                                const item = sources[ctx.dataIndex];
                                return ` ${item.source_name}: ${item.count} cơ hội (${item.amount_formatted})`;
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
                                return ` ${item.count} deals | Giá trị: ${item.revenue_formatted}`;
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

    onFunnelStageClick(stage) {
        if (!stage || !stage.drill_domain) return;
        this.actionService.doAction({
            type: "ir.actions.act_window",
            name: stage.drill_name || `Cơ Hội: ${stage.stage_name}`,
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

    onSalespersonClick(person) {
        if (!person || !person.drill_domain) return;
        this.actionService.doAction({
            type: "ir.actions.act_window",
            name: person.drill_name || `Đơn Hàng: ${person.name}`,
            res_model: "sale.order",
            views: [
                [false, "list"],
                [false, "form"],
            ],
            domain: person.drill_domain,
            target: "current",
        });
    }

    onSourceClick(source) {
        if (!source || !source.drill_domain) return;
        this.actionService.doAction({
            type: "ir.actions.act_window",
            name: source.drill_name || `Cơ Hội Nguồn: ${source.source_name}`,
            res_model: "crm.lead",
            views: [
                [false, "list"],
                [false, "form"],
            ],
            domain: source.drill_domain,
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

// Đăng ký OWL Client Action vào hệ thống Odoo 19
registry.category("actions").add("executive_sales_dashboard", ExecutiveSalesDashboard);

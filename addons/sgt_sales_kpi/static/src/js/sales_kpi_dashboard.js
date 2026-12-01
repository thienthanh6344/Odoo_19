/** @odoo-module **/
import { Component, onMounted, onWillStart, onWillUnmount, useRef, useState } from "@odoo/owl";
import { registry } from "@web/core/registry";
import { useService } from "@web/core/utils/hooks";
import { loadBundle } from "@web/core/assets";

export class SalesKpiDashboard extends Component {
    static template = "sgt_sales_kpi.SalesKpiDashboard";

    setup() {
        this.orm = useService("orm");
        this.notification = useService("notification");
        this.actionService = useService("action");

        this.barChartRef = useRef("targetActualChart");
        this.chartInstance = null;

        this.state = useState({
            loading: true,
            error: null,
            filters: {
                month: "",
                salesperson_id: "all",
            },
            data: {
                selected_month: "",
                selected_salesperson: "all",
                is_manager: false,
                currency_symbol: "₫",
                currency_position: "after",
                available_months: [],
                available_salespeople: [],
                summary: {
                    total_target_revenue: 0,
                    total_actual_revenue: 0,
                    total_forecast_revenue: 0,
                    overall_rev_achievement: 0,
                    total_target_deals: 0,
                    total_won_deals: 0,
                    overall_conversion_rate: 0,
                    salespeople_count: 0,
                },
                chart_data: {
                    labels: [],
                    targets: [],
                    actuals: [],
                    forecasts: [],
                },
                ranking: [],
                alerts: [],
            },
        });

        onWillStart(async () => {
            try {
                await loadBundle("web.chartjs_lib");
            } catch (err) {
                console.warn("[SalesKpiDashboard] Chart.js bundle load error:", err);
            }
            await this.loadData();
        });

        onMounted(() => {
            this.renderChart();
        });

        onWillUnmount(() => {
            if (this.chartInstance) {
                this.chartInstance.destroy();
                this.chartInstance = null;
            }
        });
    }

    async loadData() {
        this.state.loading = true;
        this.state.error = null;
        try {
            const result = await this.orm.call(
                "sgt.sales.kpi",
                "get_dashboard_data",
                [],
                {
                    filters: {
                        month: this.state.filters.month,
                        salesperson_id: this.state.filters.salesperson_id,
                    },
                }
            );
            this.state.data = result;
            if (!this.state.filters.month && result.selected_month) {
                this.state.filters.month = result.selected_month;
            }
            this.state.loading = false;

            // Re-render chart on next microtask
            setTimeout(() => {
                this.renderChart();
            }, 50);
        } catch (err) {
            console.error("[SalesKpiDashboard] Error loading data:", err);
            this.state.error = err.message || "Failed to load Sales KPI data.";
            this.state.loading = false;
        }
    }

    async onMonthChange(ev) {
        this.state.filters.month = ev.target.value;
        await this.loadData();
    }

    async onSalespersonChange(ev) {
        this.state.filters.salesperson_id = ev.target.value;
        await this.loadData();
    }

    async onRefresh() {
        await this.loadData();
        this.notification.add("Sales KPI Dashboard updated successfully.", {
            type: "success",
            title: "Refreshed",
        });
    }

    renderChart() {
        if (!this.barChartRef.el || typeof window.Chart === "undefined") {
            return;
        }

        if (this.chartInstance) {
            this.chartInstance.destroy();
            this.chartInstance = null;
        }

        const chartData = this.state.data.chart_data;
        if (!chartData || !chartData.labels || chartData.labels.length === 0) {
            return;
        }

        const ctx = this.barChartRef.el.getContext("2d");
        this.chartInstance = new window.Chart(ctx, {
            type: "bar",
            data: {
                labels: chartData.labels,
                datasets: [
                    {
                        label: "Target Revenue",
                        data: chartData.targets,
                        backgroundColor: "rgba(59, 130, 246, 0.75)",
                        borderColor: "#2563eb",
                        borderWidth: 1,
                        borderRadius: 4,
                    },
                    {
                        label: "Actual Revenue",
                        data: chartData.actuals,
                        backgroundColor: "rgba(16, 185, 129, 0.75)",
                        borderColor: "#059669",
                        borderWidth: 1,
                        borderRadius: 4,
                    },
                    {
                        label: "Forecast Revenue",
                        data: chartData.forecasts,
                        backgroundColor: "rgba(245, 158, 11, 0.75)",
                        borderColor: "#d97706",
                        borderWidth: 1,
                        borderRadius: 4,
                    },
                ],
            },
            options: {
                responsive: true,
                maintainAspectRatio: false,
                plugins: {
                    legend: {
                        position: "top",
                        labels: {
                            font: { size: 12, weight: "bold" },
                        },
                    },
                    tooltip: {
                        callbacks: {
                            label: (context) => {
                                const val = context.parsed.y || 0;
                                return ` ${context.dataset.label}: ${this.formatCurrency(val)}`;
                            },
                        },
                    },
                },
                scales: {
                    y: {
                        beginAtZero: true,
                        ticks: {
                            callback: (val) => {
                                if (val >= 1e9) return (val / 1e9).toFixed(1) + "B";
                                if (val >= 1e6) return (val / 1e6).toFixed(0) + "M";
                                if (val >= 1e3) return (val / 1e3).toFixed(0) + "k";
                                return val;
                            },
                        },
                    },
                },
            },
        });
    }

    formatCurrency(amount) {
        if (amount === undefined || amount === null) return "0";
        const formatted = Number(amount).toLocaleString("vi-VN", {
            maximumFractionDigits: 0,
        });
        const sym = this.state.data.currency_symbol || "₫";
        return this.state.data.currency_position === "before"
            ? `${sym} ${formatted}`
            : `${formatted} ${sym}`;
    }

    formatPercent(val) {
        if (val === undefined || val === null) return "0.0%";
        return `${Number(val).toFixed(1)}%`;
    }

    openKpiRecord(salespersonId) {
        const monthVal = this.state.filters.month;
        this.actionService.doAction({
            type: "ir.actions.act_window",
            name: "Sales KPI Records",
            res_model: "sgt.sales.kpi",
            views: [[false, "list"], [false, "form"]],
            domain: [
                ("salesperson_id", "=", salespersonId),
                ("month", "=", monthVal),
            ],
            target: "current",
        });
    }

    openCreateKpi() {
        this.actionService.doAction({
            type: "ir.actions.act_window",
            name: "New Sales KPI Target",
            res_model: "sgt.sales.kpi",
            views: [[false, "form"]],
            target: "new",
            context: {
                default_month: this.state.filters.month,
            },
        });
    }
}

registry.category("actions").add("sgt_sales_kpi_dashboard", SalesKpiDashboard);

/** @odoo-module **/

import { Component, onWillStart, onMounted, onWillUnmount, useRef, useState } from "@odoo/owl";
import { registry } from "@web/core/registry";
import { useService } from "@web/core/utils/hooks";
import { _t } from "@web/core/l10n/translation";
import { loadBundle } from "@web/core/assets";

export class CustomerJourneyDashboard extends Component {
    static template = "sgt_customer_journey.CustomerJourneyDashboard";

    setup() {
        this.orm = useService("orm");
        this.action = useService("action");
        this.notification = useService("notification");

        this.chartDurationRef = useRef("chartDuration");
        this.chartRepeatRef = useRef("chartRepeat");
        this.chartSalespersonRef = useRef("chartSalesperson");

        this.charts = {};

        this.state = useState({
            isLoading: true,
            period: "all",
            salespersonId: "",
            customerId: "",
            kpi: {},
            funnel: [],
            duration_metrics: [],
            timeline: [],
            customers_table: [],
            filter_options: {
                customers: [],
                salespeople: [],
                teams: [],
                sources: [],
                campaigns: [],
            },
        });

        onWillStart(async () => {
            try {
                if (!window.Chart) {
                    await loadBundle("web.chartjs");
                }
            } catch (err) {
                console.warn("Chart.js bundle loading fallback", err);
            }
            await this.loadDashboardData();
        });

        onMounted(() => {
            this.renderCharts();
        });

        onWillUnmount(() => {
            this.destroyCharts();
        });
    }

    buildFilters() {
        const filters = {
            period: this.state.period || "all",
        };
        if (this.state.salespersonId) {
            filters.salesperson_id = parseInt(this.state.salespersonId, 10);
        }
        if (this.state.customerId) {
            filters.customer_id = parseInt(this.state.customerId, 10);
        }
        return filters;
    }

    async loadDashboardData() {
        this.state.isLoading = true;
        try {
            const data = await this.orm.call(
                "sgt.customer.journey",
                "get_dashboard_data",
                [this.buildFilters()]
            );

            this.state.kpi = data.kpi || {};
            this.state.funnel = data.funnel || [];
            this.state.duration_metrics = data.duration_metrics || [];
            this.state.chartsData = data.charts || {};
            this.state.timeline = data.timeline || [];
            this.state.customers_table = data.customers_table || [];
            this.state.filter_options = data.filter_options || this.state.filter_options;
        } catch (error) {
            console.error("Failed to load customer journey dashboard data:", error);
            this.notification.add(_t("Error loading Customer Journey metrics: ") + error.message, {
                type: "danger",
            });
        } finally {
            this.state.isLoading = false;
        }
    }

    async onFilterPeriodChange(ev) {
        this.state.period = ev.target.value;
        await this.loadDashboardData();
        this.renderCharts();
    }

    async onFilterSalespersonChange(ev) {
        this.state.salespersonId = ev.target.value;
        await this.loadDashboardData();
        this.renderCharts();
    }

    async onFilterCustomerChange(ev) {
        this.state.customerId = ev.target.value;
        await this.loadDashboardData();
        this.renderCharts();
    }

    async onRefreshClick() {
        await this.loadDashboardData();
        this.renderCharts();
        this.notification.add(_t("Dashboard updated successfully."), {
            type: "info",
        });
    }

    async onGenerateDemoClick() {
        this.state.isLoading = true;
        try {
            await this.orm.call("sgt.customer.journey", "action_generate_demo_data", []);
            this.notification.add(_t("Demo customer journeys generated successfully!"), {
                type: "success",
            });
            await this.loadDashboardData();
            this.renderCharts();
        } catch (err) {
            console.error("Demo generation error:", err);
            this.notification.add(_t("Failed to generate demo journeys: ") + err.message, {
                type: "danger",
            });
        } finally {
            this.state.isLoading = false;
        }
    }

    openRecord(model, id) {
        if (!model || !id) return;
        this.action.doAction({
            type: "ir.actions.act_window",
            res_model: model,
            res_id: id,
            views: [[false, "form"]],
            target: "current",
        });
    }

    openCustomer(partnerId) {
        if (!partnerId) return;
        this.action.doAction({
            type: "ir.actions.act_window",
            res_model: "res.partner",
            res_id: partnerId,
            views: [[false, "form"]],
            target: "current",
        });
    }

    destroyCharts() {
        Object.values(this.charts).forEach((chart) => {
            if (chart && typeof chart.destroy === "function") {
                chart.destroy();
            }
        });
        this.charts = {};
    }

    renderCharts() {
        if (!window.Chart || !this.state.chartsData) {
            return;
        }
        this.destroyCharts();

        // 1. Stage Duration Chart
        if (this.chartDurationRef.el) {
            const ctx = this.chartDurationRef.el.getContext("2d");
            const dData = this.state.chartsData.chart2_duration || { labels: [], values: [] };
            this.charts.duration = new window.Chart(ctx, {
                type: "bar",
                data: {
                    labels: dData.labels,
                    datasets: [{
                        label: _t("Avg Days"),
                        data: dData.values,
                        backgroundColor: "#3b82f6",
                        borderRadius: 6,
                    }]
                },
                options: {
                    responsive: true,
                    maintainAspectRatio: false,
                    plugins: {
                        legend: { display: false },
                        tooltip: {
                            callbacks: {
                                label: (item) => `${item.raw} ${_t("days")}`
                            }
                        }
                    },
                    scales: {
                        y: {
                            beginAtZero: true,
                            title: { display: true, text: _t("Days") }
                        }
                    }
                }
            });
        }

        // 2. Repeat Purchases Distribution Chart
        if (this.chartRepeatRef.el) {
            const ctx = this.chartRepeatRef.el.getContext("2d");
            const rData = this.state.chartsData.chart4_repeat_purchase || { labels: [], values: [] };
            this.charts.repeat = new window.Chart(ctx, {
                type: "doughnut",
                data: {
                    labels: rData.labels,
                    datasets: [{
                        data: rData.values,
                        backgroundColor: ["#94a3b8", "#38bdf8", "#818cf8", "#34d399"],
                        borderWidth: 2,
                        borderColor: "#ffffff"
                    }]
                },
                options: {
                    responsive: true,
                    maintainAspectRatio: false,
                    plugins: {
                        legend: { position: "right" }
                    }
                }
            });
        }

        // 3. Salesperson Duration Chart
        if (this.chartSalespersonRef.el) {
            const ctx = this.chartSalespersonRef.el.getContext("2d");
            const sData = this.state.chartsData.chart5_salesperson_duration || { labels: [], values: [] };
            this.charts.salesperson = new window.Chart(ctx, {
                type: "bar",
                data: {
                    labels: sData.labels,
                    datasets: [{
                        label: _t("Avg Days to Complete Cycle"),
                        data: sData.values,
                        backgroundColor: "#10b981",
                        borderRadius: 6,
                    }]
                },
                options: {
                    indexAxis: "y",
                    responsive: true,
                    maintainAspectRatio: false,
                    plugins: {
                        legend: { display: false }
                    },
                    scales: {
                        x: {
                            beginAtZero: true,
                            title: { display: true, text: _t("Days") }
                        }
                    }
                }
            });
        }
    }
}

registry.category("actions").add("customer_journey_dashboard", CustomerJourneyDashboard);
registry.category("actions").add("action_sgt_customer_journey_dashboard", CustomerJourneyDashboard);

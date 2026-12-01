/** @odoo-module **/

import { Component, onWillStart, onMounted, onWillUnmount, useRef, useState } from "@odoo/owl";
import { registry } from "@web/core/registry";
import { useService } from "@web/core/utils/hooks";
import { _t } from "@web/core/l10n/translation";
import { loadBundle } from "@web/core/assets";

export class PipelineAgingDashboard extends Component {
    static template = "sgt_pipeline_aging.PipelineAgingDashboard";

    setup() {
        this.orm = useService("orm");
        this.action = useService("action");
        this.notification = useService("notification");

        this.chartStageRef = useRef("chartStage");
        this.chartBracketRef = useRef("chartBracket");
        this.chartSalespersonRef = useRef("chartSalesperson");

        this.charts = {};

        this.state = useState({
            isLoading: true,
            stageId: "",
            salespersonId: "",
            teamId: "",
            kpi: {},
            chartsData: {},
            overdue_table: [],
            filter_options: {
                stages: [],
                salespeople: [],
                teams: [],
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
        const filters = {};
        if (this.state.stageId) {
            filters.stage_id = parseInt(this.state.stageId, 10);
        }
        if (this.state.salespersonId) {
            filters.salesperson_id = parseInt(this.state.salespersonId, 10);
        }
        if (this.state.teamId) {
            filters.team_id = parseInt(this.state.teamId, 10);
        }
        return filters;
    }

    async loadDashboardData() {
        this.state.isLoading = true;
        try {
            const data = await this.orm.call(
                "sgt.pipeline.aging.report",
                "get_dashboard_data",
                [this.buildFilters()]
            );

            this.state.kpi = data.kpi || {};
            this.state.chartsData = data.charts || {};
            this.state.overdue_table = data.overdue_table || [];
            this.state.filter_options = data.filter_options || this.state.filter_options;
        } catch (error) {
            console.error("Failed to load pipeline aging dashboard data:", error);
            this.notification.add(_t("Error loading Pipeline Aging metrics: ") + error.message, {
                type: "danger",
            });
        } finally {
            this.state.isLoading = false;
        }
    }

    async onFilterStageChange(ev) {
        this.state.stageId = ev.target.value;
        await this.loadDashboardData();
        this.renderCharts();
    }

    async onFilterSalespersonChange(ev) {
        this.state.salespersonId = ev.target.value;
        await this.loadDashboardData();
        this.renderCharts();
    }

    async onFilterTeamChange(ev) {
        this.state.teamId = ev.target.value;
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
            await this.orm.call("sgt.pipeline.aging.report", "action_generate_demo_data", []);
            this.notification.add(_t("Demo pipeline aging deals generated successfully!"), {
                type: "success",
            });
            await this.loadDashboardData();
            this.renderCharts();
        } catch (err) {
            console.error("Demo generation error:", err);
            this.notification.add(_t("Failed to generate demo pipeline: ") + err.message, {
                type: "danger",
            });
        } finally {
            this.state.isLoading = false;
        }
    }

    async onRunEscalationCron() {
        this.state.isLoading = true;
        try {
            await this.orm.call("crm.lead", "cron_check_pipeline_aging", []);
            this.notification.add(_t("Daily aging check completed. Escalations dispatched!"), {
                type: "success",
            });
            await this.loadDashboardData();
            this.renderCharts();
        } catch (err) {
            this.notification.add(_t("Cron execution error: ") + err.message, {
                type: "danger",
            });
        } finally {
            this.state.isLoading = false;
        }
    }

    async sendEscalationAlert(dealId) {
        if (!dealId) return;
        try {
            await this.orm.call("crm.lead", "action_send_manual_overdue_alert", [[dealId]]);
            this.notification.add(_t("Escalation alert sent successfully!"), {
                type: "success",
            });
            await this.loadDashboardData();
            this.renderCharts();
        } catch (err) {
            this.notification.add(_t("Failed to send alert: ") + err.message, {
                type: "danger",
            });
        }
    }

    openDeal(leadId) {
        if (!leadId) return;
        this.action.doAction({
            type: "ir.actions.act_window",
            res_model: "crm.lead",
            res_id: leadId,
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

        // 1. Stage Aging & Overdue Count Chart
        if (this.chartStageRef.el) {
            const ctx = this.chartStageRef.el.getContext("2d");
            const sData = this.state.chartsData.stage_aging || { labels: [], avg_age: [], overdue: [] };
            this.charts.stage = new window.Chart(ctx, {
                type: "bar",
                data: {
                    labels: sData.labels,
                    datasets: [
                        {
                            label: _t("Avg Days in Stage"),
                            data: sData.avg_age,
                            backgroundColor: "#3b82f6",
                            borderRadius: 6,
                        },
                        {
                            label: _t("Overdue Deals Count"),
                            data: sData.overdue,
                            backgroundColor: "#ef4444",
                            borderRadius: 6,
                        }
                    ]
                },
                options: {
                    responsive: true,
                    maintainAspectRatio: false,
                    scales: {
                        y: {
                            beginAtZero: true,
                        }
                    }
                }
            });
        }

        // 2. Aging Bracket Distribution Chart
        if (this.chartBracketRef.el) {
            const ctx = this.chartBracketRef.el.getContext("2d");
            const bData = this.state.chartsData.brackets || { labels: [], values: [] };
            this.charts.bracket = new window.Chart(ctx, {
                type: "doughnut",
                data: {
                    labels: bData.labels,
                    datasets: [{
                        data: bData.values,
                        backgroundColor: ["#10b981", "#38bdf8", "#f59e0b", "#ef4444"],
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

        // 3. Salesperson Overdue Chart
        if (this.chartSalespersonRef.el) {
            const ctx = this.chartSalespersonRef.el.getContext("2d");
            const spData = this.state.chartsData.salespeople || { labels: [], overdue: [], avg_age: [] };
            this.charts.salesperson = new window.Chart(ctx, {
                type: "bar",
                data: {
                    labels: spData.labels,
                    datasets: [{
                        label: _t("Overdue Deals Count"),
                        data: spData.overdue,
                        backgroundColor: "#f43f5e",
                        borderRadius: 6,
                    }]
                },
                options: {
                    indexAxis: "y",
                    responsive: true,
                    maintainAspectRatio: false,
                    scales: {
                        x: {
                            beginAtZero: true,
                            ticks: { precision: 0 }
                        }
                    }
                }
            });
        }
    }
}

registry.category("actions").add("pipeline_aging_dashboard", PipelineAgingDashboard);
registry.category("actions").add("action_sgt_pipeline_aging_dashboard", PipelineAgingDashboard);

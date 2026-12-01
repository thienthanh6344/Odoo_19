/** @odoo-module **/
import { Component, onMounted, onWillStart, onWillUnmount, useRef, useState } from "@odoo/owl";
import { registry } from "@web/core/registry";
import { useService } from "@web/core/utils/hooks";
import { loadBundle } from "@web/core/assets";

export class LeadScoringDashboard extends Component {
    static template = "sgt_lead_scoring.LeadScoringDashboard";

    setup() {
        this.orm = useService("orm");
        this.actionService = useService("action");
        this.notification = useService("notification");

        this.distChartRef = useRef("distributionChart");
        this.levelChartRef = useRef("levelDoughnutChart");
        this.sourceChartRef = useRef("sourceBarChart");
        this.countryChartRef = useRef("countryBarChart");
        this.industryChartRef = useRef("industryBarChart");

        this.charts = {};

        this.state = useState({
            loading: true,
            filters: {
                date_filter: "all",
                score_level: "all",
                salesperson_id: "all",
                source_id: "all",
            },
            data: {
                kpi: {
                    total_leads: 0,
                    hot_count: 0,
                    hot_pct: 0,
                    warm_count: 0,
                    warm_pct: 0,
                    cold_count: 0,
                    cold_pct: 0,
                    avg_score: 0,
                    max_score: 0,
                },
                distribution: { labels: [], counts: [] },
                levels: { labels: [], counts: [], colors: [] },
                by_source: { labels: [], avg_scores: [], counts: [] },
                by_country: { labels: [], avg_scores: [], counts: [] },
                by_industry: { labels: [], avg_scores: [], counts: [] },
                filters: {
                    salespeople: [],
                    sources: [],
                },
            },
        });

        onWillStart(async () => {
            try {
                await loadBundle("web.chartjs_lib");
            } catch (err) {
                console.warn("[LeadScoringDashboard] Chart.js bundle load error:", err);
            }
            await this.loadData();
        });

        onMounted(() => {
            this.renderAllCharts();
        });

        onWillUnmount(() => {
            this.destroyAllCharts();
        });
    }

    async loadData() {
        try {
            this.state.loading = true;
            const res = await this.orm.call("crm.lead", "get_lead_scoring_dashboard_data", [], {
                filters: this.state.filters,
            });
            this.state.data = res;
        } catch (err) {
            console.error("[LeadScoringDashboard] Failed to load data:", err);
            this.notification.add("Failed to load Lead Scoring metrics", { type: "danger" });
        } finally {
            this.state.loading = false;
        }
    }

    async onFilterChange() {
        await this.loadData();
        this.renderAllCharts();
    }

    destroyAllCharts() {
        Object.keys(this.charts).forEach((k) => {
            if (this.charts[k]) {
                try {
                    this.charts[k].destroy();
                } catch (e) {
                    console.debug(e);
                }
                this.charts[k] = null;
            }
        });
    }

    renderAllCharts() {
        if (!window.Chart || this.state.loading) {
            return;
        }
        this.destroyAllCharts();

        // 1. Distribution Chart (Bar)
        if (this.distChartRef.el) {
            const ctx = this.distChartRef.el.getContext("2d");
            this.charts.dist = new window.Chart(ctx, {
                type: "bar",
                data: {
                    labels: this.state.data.distribution.labels,
                    datasets: [{
                        label: "Number of Leads",
                        data: this.state.data.distribution.counts,
                        backgroundColor: "#3b82f6",
                        borderRadius: 6,
                    }],
                },
                options: {
                    responsive: true,
                    maintainAspectRatio: false,
                    plugins: { legend: { display: false } },
                    scales: {
                        y: { beginAtZero: true, ticks: { precision: 0 } },
                    },
                },
            });
        }

        // 2. Level Doughnut Chart
        if (this.levelChartRef.el) {
            const ctx = this.levelChartRef.el.getContext("2d");
            this.charts.level = new window.Chart(ctx, {
                type: "doughnut",
                data: {
                    labels: this.state.data.levels.labels,
                    datasets: [{
                        data: this.state.data.levels.counts,
                        backgroundColor: this.state.data.levels.colors,
                    }],
                },
                options: {
                    responsive: true,
                    maintainAspectRatio: false,
                    plugins: {
                        legend: { position: "bottom" },
                    },
                },
            });
        }

        // 3. Source Chart (Horizontal Bar)
        if (this.sourceChartRef.el) {
            const ctx = this.sourceChartRef.el.getContext("2d");
            this.charts.source = new window.Chart(ctx, {
                type: "bar",
                data: {
                    labels: this.state.data.by_source.labels,
                    datasets: [{
                        label: "Average Score (pts)",
                        data: this.state.data.by_source.avg_scores,
                        backgroundColor: "#f59e0b",
                        borderRadius: 4,
                    }],
                },
                options: {
                    indexAxis: "y",
                    responsive: true,
                    maintainAspectRatio: false,
                    plugins: { legend: { display: false } },
                    scales: { x: { beginAtZero: true } },
                },
            });
        }

        // 4. Country Chart (Horizontal Bar)
        if (this.countryChartRef.el) {
            const ctx = this.countryChartRef.el.getContext("2d");
            this.charts.country = new window.Chart(ctx, {
                type: "bar",
                data: {
                    labels: this.state.data.by_country.labels,
                    datasets: [{
                        label: "Average Score (pts)",
                        data: this.state.data.by_country.avg_scores,
                        backgroundColor: "#06b6d4",
                        borderRadius: 4,
                    }],
                },
                options: {
                    indexAxis: "y",
                    responsive: true,
                    maintainAspectRatio: false,
                    plugins: { legend: { display: false } },
                    scales: { x: { beginAtZero: true } },
                },
            });
        }

        // 5. Industry Chart (Vertical Bar)
        if (this.industryChartRef.el) {
            const ctx = this.industryChartRef.el.getContext("2d");
            this.charts.industry = new window.Chart(ctx, {
                type: "bar",
                data: {
                    labels: this.state.data.by_industry.labels,
                    datasets: [{
                        label: "Average Score (pts)",
                        data: this.state.data.by_industry.avg_scores,
                        backgroundColor: "#10b981",
                        borderRadius: 4,
                    }],
                },
                options: {
                    responsive: true,
                    maintainAspectRatio: false,
                    plugins: { legend: { display: false } },
                    scales: { y: { beginAtZero: true } },
                },
            });
        }
    }

    openRecalculateWizard() {
        this.actionService.doAction("sgt_lead_scoring.action_sgt_lead_recalculate_wizard");
    }

    openExportWizard() {
        this.actionService.doAction("sgt_lead_scoring.action_sgt_lead_score_export_wizard");
    }

    openScoringRules() {
        this.actionService.doAction("sgt_lead_scoring.action_sgt_lead_scoring_rules");
    }

    openLeadsView() {
        this.actionService.doAction("sgt_lead_scoring.action_sgt_lead_scoring_leads");
    }
}

registry.category("actions").add("sgt_lead_scoring_dashboard", LeadScoringDashboard);

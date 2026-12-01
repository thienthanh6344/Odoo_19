/** @odoo-module **/
import { Component, onMounted, onWillStart, onWillUnmount, useRef, useState, nextTick } from "@odoo/owl";
import { registry } from "@web/core/registry";
import { useService } from "@web/core/utils/hooks";
import { loadBundle } from "@web/core/assets";

export class LeadSourceDashboard extends Component {
    static template = "sgt_lead_source_tracking.LeadSourceDashboard";

    setup() {
        this.orm = useService("orm");
        this.notification = useService("notification");
        this.actionService = useService("action");

        // Canvas references for Chart.js
        this.chart1Ref = useRef("chart1Ref");
        this.chart2Ref = useRef("chart2Ref");
        this.chart3Ref = useRef("chart3Ref");
        this.chart4Ref = useRef("chart4Ref");
        this.chart5Ref = useRef("chart5Ref");
        this.chart6Ref = useRef("chart6Ref");

        this.chartInstances = {};

        this.state = useState({
            loading: true,
            activeTab: "charts",
            activePreset: "all_time",
            filters: {
                date_from: "",
                date_to: "",
                source_id: "all",
                campaign_id: "all",
                user_id: "all",
                team_id: "all",
                order_by: "performance_score",
            },
            filter_options: {
                sources: [],
                campaigns: [],
                salespeople: [],
                teams: [],
            },
            kpi: {
                total_leads: 0,
                won_deals: 0,
                conversion_rate: 0.0,
                total_revenue: 0.0,
                total_cost: 0.0,
                total_budget: 0.0,
                cac: 0.0,
                roi: 0.0,
                performance_score: 0.0,
                performance_rating: "average",
                performance_rating_label: "Average",
                currency_symbol: "₫",
                currency_position: "after",
            },
            charts: {
                chart1_leads_by_source: { labels: [], data: [], colors: [] },
                chart2_won_by_source: { labels: [], data: [], colors: [] },
                chart3_revenue_by_source: { labels: [], data: [], colors: [] },
                chart4_conversion_by_source: { labels: [], data: [], colors: [] },
                chart5_cost_vs_revenue: { labels: [], costs: [], revenues: [] },
                chart6_roi_by_campaign: { labels: [], rois: [], colors: [] },
            },
            ranking: [],
            comparison: {
                period_current: "",
                period_previous: "",
                leads: { current: 0, previous: 0, change_pct: 0.0, trend: "flat" },
                won: { current: 0, previous: 0, change_pct: 0.0, trend: "flat" },
                revenue: { current: 0, previous: 0, change_pct: 0.0, trend: "flat" },
                conversion_rate: { current: 0.0, previous: 0.0, change_pct: 0.0, trend: "flat" },
                cost: { current: 0.0, previous: 0.0, change_pct: 0.0, trend: "flat" },
                cac: { current: 0.0, previous: 0.0, change_pct: 0.0, trend: "flat" },
                roi: { current: 0.0, previous: 0.0, change_pct: 0.0, trend: "flat" },
                score: { current: 0.0, previous: 0.0, change_pct: 0.0, trend: "flat" },
            },
            funnel: [],
            recommendations: [],
            alerts: [],
            campaigns_table: [],
            sources_table: [],
            drilldown: [],
            expandedDrilldowns: {},
        });

        onWillStart(async () => {
            try {
                await loadBundle("web.chartjs_lib");
            } catch (err) {
                console.warn("[LeadSourceDashboard] Chart.js bundle load error:", err);
            }
            await this.loadData();
        });

        onMounted(() => {
            if (this.state.activeTab === "charts") {
                this.renderAllCharts();
            }
        });

        onWillUnmount(() => {
            this.destroyAllCharts();
        });
    }

    async loadData() {
        this.state.loading = true;
        try {
            const data = await this.orm.call("sgt.lead.source", "get_dashboard_data", [this.state.filters]);
            if (data) {
                this.state.kpi = data.kpi || this.state.kpi;
                this.state.charts = data.charts || this.state.charts;
                this.state.ranking = data.ranking || [];
                this.state.comparison = data.comparison || this.state.comparison;
                this.state.funnel = data.funnel || [];
                this.state.recommendations = data.recommendations || [];
                this.state.alerts = data.alerts || [];
                this.state.campaigns_table = data.campaigns_table || [];
                this.state.sources_table = data.sources_table || [];
                this.state.drilldown = data.drilldown || [];
                if (this.state.drilldown && this.state.drilldown.length > 0) {
                    for (const d of this.state.drilldown) {
                        if (this.state.expandedDrilldowns[d.name] === undefined) {
                            this.state.expandedDrilldowns[d.name] = true;
                        }
                    }
                }
                if (data.filter_options) {
                    this.state.filter_options = data.filter_options;
                }
            }
        } catch (error) {
            console.error("[LeadSourceDashboard] Failed to load data:", error);
            this.notification.add("Failed to load Lead Source Dashboard data.", { type: "danger" });
        } finally {
            this.state.loading = false;
        }
    }

    async setTab(tabName) {
        this.state.activeTab = tabName;
        if (tabName === "charts") {
            await nextTick();
            this.renderAllCharts();
        }
    }

    async onFilterChange() {
        await this.loadData();
        if (this.state.activeTab === "charts") {
            this.renderAllCharts();
        }
    }

    async onRefresh() {
        await this.loadData();
        if (this.state.activeTab === "charts") {
            this.renderAllCharts();
        }
        this.notification.add("Lead source metrics refreshed successfully.", { type: "success" });
    }

    async onResetFilters() {
        this.state.activePreset = "all_time";
        this.state.filters = {
            date_from: "",
            date_to: "",
            source_id: "all",
            campaign_id: "all",
            user_id: "all",
            team_id: "all",
            order_by: "performance_score",
        };
        await this.loadData();
        if (this.state.activeTab === "charts") {
            this.renderAllCharts();
        }
    }

    async setPreset(preset) {
        this.state.activePreset = preset;
        const now = new Date();
        const year = now.getFullYear();
        const month = now.getMonth();

        const formatDate = (d) => {
            const y = d.getFullYear();
            const m = String(d.getMonth() + 1).padStart(2, "0");
            const day = String(d.getDate()).padStart(2, "0");
            return `${y}-${m}-${day}`;
        };

        if (preset === "this_month") {
            const firstDay = new Date(year, month, 1);
            const lastDay = new Date(year, month + 1, 0);
            this.state.filters.date_from = formatDate(firstDay);
            this.state.filters.date_to = formatDate(lastDay);
        } else if (preset === "last_month") {
            const firstDay = new Date(year, month - 1, 1);
            const lastDay = new Date(year, month, 0);
            this.state.filters.date_from = formatDate(firstDay);
            this.state.filters.date_to = formatDate(lastDay);
        } else if (preset === "this_quarter") {
            const quarter = Math.floor(month / 3);
            const firstDay = new Date(year, quarter * 3, 1);
            const lastDay = new Date(year, (quarter + 1) * 3, 0);
            this.state.filters.date_from = formatDate(firstDay);
            this.state.filters.date_to = formatDate(lastDay);
        } else if (preset === "this_year") {
            this.state.filters.date_from = `${year}-01-01`;
            this.state.filters.date_to = `${year}-12-31`;
        } else if (preset === "all_time") {
            this.state.filters.date_from = "";
            this.state.filters.date_to = "";
        }

        await this.onFilterChange();
    }

    async onExportCSV() {
        try {
            const result = await this.orm.call("sgt.lead.source", "action_export_csv_data", [this.state.filters]);
            if (result && result.content) {
                const csvData = atob(result.content);
                const blob = new Blob([new Uint8Array([...csvData].map((c) => c.charCodeAt(0)))], {
                    type: "text/csv;charset=utf-8;",
                });
                const link = document.createElement("a");
                const url = URL.createObjectURL(blob);
                link.setAttribute("href", url);
                link.setAttribute("download", result.filename || "lead_source_performance.csv");
                document.body.appendChild(link);
                link.click();
                document.body.removeChild(link);
                this.notification.add("CSV Export downloaded successfully.", { type: "success" });
            }
        } catch (error) {
            console.error("Export error:", error);
            this.notification.add("Failed to export CSV report.", { type: "danger" });
        }
    }

    async onGenerateDemoData() {
        try {
            await this.orm.call("sgt.lead.source", "action_generate_demo_data", []);
            await this.loadData();
            if (this.state.activeTab === "charts") {
                this.renderAllCharts();
            }
            this.notification.add("Demo data loaded across Facebook, Website, Event, TikTok with Campaign Goals & Alerts!", {
                type: "success",
            });
        } catch (error) {
            console.error("[LeadSourceDashboard] Demo data error:", error);
            this.notification.add("Failed to generate demo data.", { type: "danger" });
        }
    }

    onOpenLead(leadId) {
        this.actionService.doAction({
            type: "ir.actions.act_window",
            res_model: "crm.lead",
            res_id: leadId,
            views: [[false, "form"]],
            target: "current",
        });
    }

    onOpenAlert(alertId) {
        this.actionService.doAction({
            type: "ir.actions.act_window",
            res_model: "sgt.lead.source.alert",
            res_id: alertId,
            views: [[false, "form"]],
            target: "current",
        });
    }

    toggleDrilldown(srcName) {
        this.state.expandedDrilldowns[srcName] = !this.state.expandedDrilldowns[srcName];
    }

    onOpenCampaign(campId) {
        if (!campId) return;
        this.actionService.doAction({
            type: "ir.actions.act_window",
            res_model: "utm.campaign",
            res_id: campId,
            views: [[false, "form"]],
            target: "current",
        });
    }

    onOpenSourceLeads(sourceName) {
        const domain = [["active", "=", true]];
        if (sourceName) {
            domain.push(["lead_source_id.name", "=", sourceName]);
        }
        this.actionService.doAction({
            type: "ir.actions.act_window",
            name: `Leads: ${sourceName || "All Sources"}`,
            res_model: "crm.lead",
            domain: domain,
            views: [[false, "list"], [false, "form"]],
            target: "current",
        });
    }

    onOpenFunnelStage(stageKey) {
        const domain = [["active", "=", true]];
        let title = "Total Leads";
        if (stageKey === "qualified") {
            title = "Qualified Leads";
            domain.push("|", ["probability", ">=", 20.0], ["stage_id.sequence", ">", 1]);
        } else if (stageKey === "opportunity") {
            title = "Opportunity Stage Deals";
            domain.push("|", ["probability", ">=", 50.0], ["stage_id.sequence", ">", 2]);
        } else if (stageKey === "won") {
            title = "Won Closed Deals";
            domain.push("|", ["stage_id.is_won", "=", true], ["probability", "=", 100.0]);
        }
        this.actionService.doAction({
            type: "ir.actions.act_window",
            name: title,
            res_model: "crm.lead",
            domain: domain,
            views: [[false, "list"], [false, "form"]],
            target: "current",
        });
    }

    async onResolveAlert(alertId) {
        try {
            await this.orm.call("sgt.lead.source.alert", "action_resolve", [[alertId]]);
            this.notification.add("Alert resolved successfully.", { type: "success" });
            await this.loadData();
        } catch (err) {
            console.error("Resolve error:", err);
            this.notification.add("Could not resolve alert.", { type: "danger" });
        }
    }

    formatNumber(val) {
        return Number(val || 0).toLocaleString();
    }

    formatCurrency(val) {
        const num = Number(val || 0);
        return `${num.toLocaleString("vi-VN")} ${this.state.kpi.currency_symbol || "₫"}`;
    }

    destroyAllCharts() {
        for (const [key, instance] of Object.entries(this.chartInstances)) {
            if (instance && typeof instance.destroy === "function") {
                instance.destroy();
            }
        }
        this.chartInstances = {};
    }

    renderAllCharts() {
        if (typeof Chart === "undefined") {
            console.warn("[LeadSourceDashboard] Chart.js is not loaded yet.");
            return;
        }

        this.destroyAllCharts();

        // Chart 1: Leads by Source
        if (this.chart1Ref.el) {
            const c1Data = this.state.charts.chart1_leads_by_source;
            this.chartInstances.chart1 = new Chart(this.chart1Ref.el, {
                type: "bar",
                data: {
                    labels: c1Data.labels,
                    datasets: [
                        {
                            label: "Total Leads",
                            data: c1Data.data,
                            backgroundColor: c1Data.colors,
                            borderRadius: 6,
                        },
                    ],
                },
                options: {
                    responsive: true,
                    maintainAspectRatio: false,
                    plugins: { legend: { display: false } },
                    scales: { y: { beginAtZero: true, grid: { color: "#f1f5f9" } } },
                },
            });
        }

        // Chart 2: Won Deals by Source
        if (this.chart2Ref.el) {
            const c2Data = this.state.charts.chart2_won_by_source;
            this.chartInstances.chart2 = new Chart(this.chart2Ref.el, {
                type: "bar",
                data: {
                    labels: c2Data.labels,
                    datasets: [
                        {
                            label: "Won Deals",
                            data: c2Data.data,
                            backgroundColor: "#10b981",
                            borderRadius: 6,
                        },
                    ],
                },
                options: {
                    responsive: true,
                    maintainAspectRatio: false,
                    plugins: { legend: { display: false } },
                    scales: { y: { beginAtZero: true, grid: { color: "#f1f5f9" } } },
                },
            });
        }

        // Chart 3: Revenue by Source
        if (this.chart3Ref.el) {
            const c3Data = this.state.charts.chart3_revenue_by_source;
            this.chartInstances.chart3 = new Chart(this.chart3Ref.el, {
                type: "bar",
                data: {
                    labels: c3Data.labels,
                    datasets: [
                        {
                            label: "Revenue",
                            data: c3Data.data,
                            backgroundColor: "#059669",
                            borderRadius: 6,
                        },
                    ],
                },
                options: {
                    responsive: true,
                    maintainAspectRatio: false,
                    plugins: {
                        legend: { display: false },
                        tooltip: {
                            callbacks: {
                                label: (ctx) => `${ctx.dataset.label}: ${this.formatCurrency(ctx.raw)}`,
                            },
                        },
                    },
                    scales: { y: { beginAtZero: true, grid: { color: "#f1f5f9" } } },
                },
            });
        }

        // Chart 4: Conversion Rate by Source
        if (this.chart4Ref.el) {
            const c4Data = this.state.charts.chart4_conversion_by_source;
            this.chartInstances.chart4 = new Chart(this.chart4Ref.el, {
                type: "line",
                data: {
                    labels: c4Data.labels,
                    datasets: [
                        {
                            label: "Conversion Rate (%)",
                            data: c4Data.data,
                            borderColor: "#0284c7",
                            backgroundColor: "rgba(2, 132, 199, 0.1)",
                            fill: true,
                            tension: 0.3,
                            pointRadius: 5,
                            pointBackgroundColor: "#0284c7",
                        },
                    ],
                },
                options: {
                    responsive: true,
                    maintainAspectRatio: false,
                    plugins: { legend: { display: false } },
                    scales: {
                        y: {
                            beginAtZero: true,
                            ticks: { callback: (val) => `${val}%` },
                            grid: { color: "#f1f5f9" },
                        },
                    },
                },
            });
        }

        // Chart 5: Cost vs Revenue
        if (this.chart5Ref.el) {
            const c5Data = this.state.charts.chart5_cost_vs_revenue;
            this.chartInstances.chart5 = new Chart(this.chart5Ref.el, {
                type: "bar",
                data: {
                    labels: c5Data.labels,
                    datasets: [
                        {
                            label: "Campaign Cost",
                            data: c5Data.costs,
                            backgroundColor: "#f59e0b",
                            borderRadius: 6,
                        },
                        {
                            label: "Revenue",
                            data: c5Data.revenues,
                            backgroundColor: "#10b981",
                            borderRadius: 6,
                        },
                    ],
                },
                options: {
                    responsive: true,
                    maintainAspectRatio: false,
                    plugins: { legend: { position: "top" } },
                    scales: { y: { beginAtZero: true, grid: { color: "#f1f5f9" } } },
                },
            });
        }

        // Chart 6: ROI by Campaign
        if (this.chart6Ref.el) {
            const c6Data = this.state.charts.chart6_roi_by_campaign;
            this.chartInstances.chart6 = new Chart(this.chart6Ref.el, {
                type: "bar",
                data: {
                    labels: c6Data.labels,
                    datasets: [
                        {
                            label: "ROI (%)",
                            data: c6Data.rois,
                            backgroundColor: c6Data.colors,
                            borderRadius: 6,
                        },
                    ],
                },
                options: {
                    responsive: true,
                    maintainAspectRatio: false,
                    plugins: {
                        legend: { display: false },
                        tooltip: {
                            callbacks: {
                                label: (ctx) => `ROI: ${ctx.raw}%`,
                            },
                        },
                    },
                    scales: {
                        y: {
                            ticks: { callback: (val) => `${val}%` },
                            grid: { color: "#f1f5f9" },
                        },
                    },
                },
            });
        }
    }
}

registry.category("actions").add("sgt_lead_source_dashboard", LeadSourceDashboard);
registry.category("actions").add("action_sgt_lead_source_dashboard", LeadSourceDashboard);

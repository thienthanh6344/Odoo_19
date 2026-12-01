/** @odoo-module **/

import { Component, onWillStart, onMounted, onWillUnmount, useRef, useState } from "@odoo/owl";
import { registry } from "@web/core/registry";
import { useService } from "@web/core/utils/hooks";
import { _t } from "@web/core/l10n/translation";
import { loadBundle } from "@web/core/assets";

export class LostDealDashboard extends Component {
    static template = "sgt_lost_deal_analysis.LostDealDashboard";

    setup() {
        this.orm = useService("orm");
        this.action = useService("action");
        this.notification = useService("notification");

        this.chartReasonRef = useRef("chartReason");
        this.chartCompetitorRef = useRef("chartCompetitor");
        this.chartSalespersonRef = useRef("chartSalesperson");
        this.chartCategoryRef = useRef("chartCategory");

        this.charts = {};

        this.state = useState({
            isLoading: true,
            salespersonId: "",
            lostReasonId: "",
            competitorId: "",
            lostCategory: "",
            sourceId: "",
            kpi: {},
            chartsData: {},
            keyword_cloud: [],
            recommendations: [],
            top_lost_table: [],
            filter_options: {
                reasons: [],
                competitors: [],
                salespeople: [],
                sources: [],
                categories: [],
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
        if (this.state.salespersonId) {
            filters.salesperson_id = parseInt(this.state.salespersonId, 10);
        }
        if (this.state.lostReasonId) {
            filters.lost_reason_id = parseInt(this.state.lostReasonId, 10);
        }
        if (this.state.competitorId) {
            filters.competitor_id = parseInt(this.state.competitorId, 10);
        }
        if (this.state.lostCategory) {
            filters.lost_category = this.state.lostCategory;
        }
        if (this.state.sourceId) {
            filters.source_id = parseInt(this.state.sourceId, 10);
        }
        return filters;
    }

    async loadDashboardData() {
        this.state.isLoading = true;
        try {
            const data = await this.orm.call(
                "sgt.lost.deal.report",
                "get_dashboard_data",
                [this.buildFilters()]
            );

            this.state.kpi = data.kpi || {};
            this.state.chartsData = data.charts || {};
            this.state.keyword_cloud = data.keyword_cloud || [];
            this.state.recommendations = data.recommendations || [];
            this.state.top_lost_table = data.top_lost_table || [];
            this.state.filter_options = data.filter_options || this.state.filter_options;
        } catch (error) {
            console.error("Failed to load lost deal dashboard data:", error);
            this.notification.add(_t("Lỗi tải số liệu phân tích: ") + error.message, {
                type: "danger",
            });
        } finally {
            this.state.isLoading = false;
        }
    }

    async onFilterChange() {
        await this.loadDashboardData();
        this.renderCharts();
    }

    async onRefreshClick() {
        await this.loadDashboardData();
        this.renderCharts();
        this.notification.add(_t("Đã làm mới dữ liệu phân tích."), {
            type: "info",
        });
    }

    async onGenerateDemoClick() {
        this.state.isLoading = true;
        try {
            await this.orm.call("sgt.lost.deal.report", "action_generate_demo_data", []);
            this.notification.add(_t("Đã tạo dữ liệu benchmark đối thủ và Deal Lost thành công!"), {
                type: "success",
            });
            await this.loadDashboardData();
            this.renderCharts();
        } catch (err) {
            console.error("Demo generation error:", err);
            this.notification.add(_t("Lỗi tạo dữ liệu mẫu: ") + err.message, {
                type: "danger",
            });
        } finally {
            this.state.isLoading = false;
        }
    }

    openDeal(dealId) {
        if (!dealId) return;
        this.action.doAction({
            type: "ir.actions.act_window",
            res_model: "crm.lead",
            res_id: dealId,
            views: [[false, "form"]],
            target: "current",
            context: { active_test: false },
        });
    }

    openReportView() {
        this.action.doAction("sgt_lost_deal_analysis.action_sgt_lost_deal_report");
    }

    openCompetitors() {
        this.action.doAction("sgt_lost_deal_analysis.action_crm_competitor");
    }

    destroyCharts() {
        Object.keys(this.charts).forEach((k) => {
            if (this.charts[k]) {
                this.charts[k].destroy();
                delete this.charts[k];
            }
        });
    }

    renderCharts() {
        if (!window.Chart) {
            console.warn("Chart.js not loaded in window.");
            return;
        }
        this.destroyCharts();

        // 1. Chart Lost by Reason (Doughnut)
        if (this.chartReasonRef.el) {
            const ctx = this.chartReasonRef.el.getContext("2d");
            const rData = this.state.chartsData.reasons || { labels: [], counts: [] };
            this.charts.reasons = new window.Chart(ctx, {
                type: "doughnut",
                data: {
                    labels: rData.labels,
                    datasets: [{
                        data: rData.counts,
                        backgroundColor: [
                            "#ef4444", "#f97316", "#f59e0b", "#3b82f6", "#8b5cf6", "#64748b"
                        ],
                        borderWidth: 2,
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

        // 2. Chart Lost Revenue by Competitor (Horizontal Bar)
        if (this.chartCompetitorRef.el) {
            const ctx = this.chartCompetitorRef.el.getContext("2d");
            const cData = this.state.chartsData.competitors || { labels: [], revenues: [] };
            this.charts.competitors = new window.Chart(ctx, {
                type: "bar",
                data: {
                    labels: cData.labels,
                    datasets: [{
                        label: _t("Doanh thu thất thoát (₫)"),
                        data: cData.revenues,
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
                            ticks: {
                                callback: function(value) {
                                    return (value / 1000000).toLocaleString() + "M";
                                }
                            }
                        }
                    }
                }
            });
        }

        // 3. Chart Lost by Salesperson (Bar)
        if (this.chartSalespersonRef.el) {
            const ctx = this.chartSalespersonRef.el.getContext("2d");
            const spData = this.state.chartsData.salespeople || { labels: [], counts: [], revenues: [] };
            this.charts.salespeople = new window.Chart(ctx, {
                type: "bar",
                data: {
                    labels: spData.labels,
                    datasets: [
                        {
                            label: _t("Số Deal Thất Bại"),
                            data: spData.counts,
                            backgroundColor: "#f59e0b",
                            borderRadius: 6,
                            yAxisID: "y",
                        },
                        {
                            label: _t("Doanh thu mất (M ₫)"),
                            data: spData.revenues.map(v => Math.round(v / 1000000)),
                            backgroundColor: "#6366f1",
                            borderRadius: 6,
                            yAxisID: "y1",
                        }
                    ]
                },
                options: {
                    responsive: true,
                    maintainAspectRatio: false,
                    scales: {
                        y: {
                            type: 'linear',
                            display: true,
                            position: 'left',
                            beginAtZero: true,
                            ticks: { precision: 0 }
                        },
                        y1: {
                            type: 'linear',
                            display: true,
                            position: 'right',
                            beginAtZero: true,
                            grid: { drawOnChartArea: false },
                        }
                    }
                }
            });
        }

        // 4. Chart AI Root-Cause Distribution (Polar/Doughnut)
        if (this.chartCategoryRef.el) {
            const ctx = this.chartCategoryRef.el.getContext("2d");
            const catData = this.state.chartsData.ai_categories || { labels: [], values: [] };
            this.charts.categories = new window.Chart(ctx, {
                type: "polarArea",
                data: {
                    labels: catData.labels,
                    datasets: [{
                        data: catData.values,
                        backgroundColor: [
                            "rgba(239, 68, 68, 0.7)",
                            "rgba(59, 130, 246, 0.7)",
                            "rgba(245, 158, 11, 0.7)",
                            "rgba(107, 114, 128, 0.7)",
                            "rgba(16, 185, 129, 0.7)",
                            "rgba(139, 92, 246, 0.7)",
                            "rgba(203, 213, 225, 0.7)",
                        ]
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
    }
}

registry.category("actions").add("lost_deal_dashboard", LostDealDashboard);
registry.category("actions").add("action_sgt_lost_deal_dashboard", LostDealDashboard);

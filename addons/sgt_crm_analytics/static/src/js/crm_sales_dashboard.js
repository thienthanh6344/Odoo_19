/** @odoo-module **/
import { Component, onMounted, onWillStart, onWillUnmount, useRef, useState } from "@odoo/owl";
import { registry } from "@web/core/registry";
import { useService } from "@web/core/utils/hooks";
import { loadBundle } from "@web/core/assets";

export class CrmSalesDashboard extends Component {
    static template = "sgt_crm_analytics.CrmSalesDashboard";

    setup() {
        this.orm = useService("orm");
        this.notification = useService("notification");
        this.actionService = useService("action");

        // Canvas references for Chart.js
        this.dailyChartRef = useRef("dailyChart");
        this.stageChartRef = useRef("stageChart");
        this.salespersonChartRef = useRef("salespersonChart");
        this.eventChartRef = useRef("eventChart");
        this.sourceChartRef = useRef("sourceChart");
        this.countryChartRef = useRef("countryChart");

        // Chart.js instances storage for cleanup
        this.chartInstances = {};

        // Reactive State
        this.state = useState({
            loading: true,
            error: null,
            warning: null,
            is_empty: false,

            filters: {
                date_from: "",
                date_to: "",
                salesperson_id: "all",
                event: "all",
                country_id: "all",
                source_id: "all",
            },

            filterOptions: {
                salespersons: [],
                events: [],
                countries: [],
                sources: [],
                stages: [],
            },

            kpis: {
                total_leads: 0,
                total_deals: 0,
                won: 0,
                lost: 0,
                conversion_rate: 0,
                revenue: 0,
                revenue_formatted: "0 ₫",
                revenue_full: "0 ₫",
                avg_deal_value: 0,
                avg_deal_value_formatted: "0 ₫",
                avg_deal_value_full: "0 ₫",
            },

            dailyData: [],
            stageData: [],
            salespersonData: [],
            eventData: [],
            sourceData: [],
            countryData: [],
            summaryData: [],

            pagination: {
                currentPage: 1,
                pageSize: 10,
            },
        });

        onWillStart(async () => {
            await loadBundle("web.chartjs_lib");
        });

        onMounted(async () => {
            await this.loadInitialData();
        });

        onWillUnmount(() => {
            this.destroyAllCharts();
        });
    }

    destroyAllCharts() {
        Object.keys(this.chartInstances).forEach((key) => {
            if (this.chartInstances[key]) {
                try {
                    this.chartInstances[key].destroy();
                } catch (e) {
                    console.error("Error destroying chart:", e);
                }
                this.chartInstances[key] = null;
            }
        });
    }

    async loadInitialData() {
        this.state.loading = true;
        this.state.error = null;
        try {
            // 1. Fetch filter options and defaults
            const opts = await this.orm.call("crm.analytics.dashboard", "get_filter_options", []);
            this.state.filterOptions = {
                salespersons: opts.salespersons || [],
                events: opts.events || [],
                countries: opts.countries || [],
                sources: opts.sources || [],
                stages: opts.stages || [],
            };

            this.state.filters.date_from = opts.default_date_from || "";
            this.state.filters.date_to = opts.default_date_to || "";

            // 2. Load dashboard data with default filters
            await this.loadDashboardData();
        } catch (err) {
            console.error("Error loading initial CRM data:", err);
            this.state.error = "Không thể tải dữ liệu CRM. Vui lòng thử lại.";
            this.state.loading = false;
        }
    }

    async loadDashboardData() {
        this.state.loading = true;
        this.state.error = null;

        // Date Validation
        if (this.state.filters.date_from && this.state.filters.date_to) {
            if (this.state.filters.date_from > this.state.filters.date_to) {
                this.state.warning = "Ngày bắt đầu không được lớn hơn ngày kết thúc.";
                this.state.loading = false;
                return;
            }
        }
        this.state.warning = null;

        try {
            const data = await this.orm.call(
                "crm.analytics.dashboard",
                "get_dashboard_data",
                [],
                { filters: { ...this.state.filters } }
            );

            if (data.error || data.warning) {
                this.state.warning = data.error || data.warning;
                this.state.loading = false;
                return;
            }

            this.state.kpis = data.kpis || this.state.kpis;
            this.state.dailyData = data.daily || [];
            this.state.stageData = data.stages || [];
            this.state.salespersonData = data.salespersons || [];
            this.state.eventData = data.events || [];
            this.state.sourceData = data.sources || [];
            this.state.countryData = data.countries || [];
            this.state.summaryData = data.summary || [];
            this.state.is_empty = Boolean(data.is_empty);
            this.state.pagination.currentPage = 1;

            this.state.loading = false;

            // Render charts once DOM elements are rendered
            setTimeout(() => {
                this.renderAllCharts();
            }, 50);
        } catch (err) {
            console.error("Error fetching dashboard data:", err);
            this.state.error = "Không thể tải dữ liệu CRM. Vui lòng thử lại.";
            this.state.loading = false;
        }
    }

    // FILTER EVENTS
    onFilterChange(field, ev) {
        this.state.filters[field] = ev.target.value;
    }

    async applyFilters() {
        await this.loadDashboardData();
    }

    async resetFilters() {
        this.state.filters.salesperson_id = "all";
        this.state.filters.event = "all";
        this.state.filters.country_id = "all";
        this.state.filters.source_id = "all";

        const today = new Date();
        const year = today.getFullYear();
        const month = String(today.getMonth() + 1).padStart(2, "0");
        const day = String(today.getDate()).padStart(2, "0");
        this.state.filters.date_from = `${year}-${month}-01`;
        this.state.filters.date_to = `${year}-${month}-${day}`;

        await this.loadDashboardData();
    }

    // EXPORT HANDLERS
    exportCSV() {
        const p = new URLSearchParams({
            date_from: this.state.filters.date_from || "",
            date_to: this.state.filters.date_to || "",
            salesperson_id: this.state.filters.salesperson_id || "all",
            event: this.state.filters.event || "all",
            country_id: this.state.filters.country_id || "all",
            source_id: this.state.filters.source_id || "all",
        });
        window.open(`/crm_analytics/export_csv?${p.toString()}`, "_blank");
    }

    exportPDF() {
        const p = new URLSearchParams({
            date_from: this.state.filters.date_from || "",
            date_to: this.state.filters.date_to || "",
            salesperson_id: this.state.filters.salesperson_id || "all",
            event: this.state.filters.event || "all",
            country_id: this.state.filters.country_id || "all",
            source_id: this.state.filters.source_id || "all",
        });
        window.open(`/crm_analytics/export_pdf?${p.toString()}`, "_blank");
    }

    // PAGINATION
    get paginatedSummary() {
        const start = (this.state.pagination.currentPage - 1) * this.state.pagination.pageSize;
        return this.state.summaryData.slice(start, start + this.state.pagination.pageSize);
    }

    get totalPages() {
        return Math.ceil(this.state.summaryData.length / this.state.pagination.pageSize) || 1;
    }

    nextPage() {
        if (this.state.pagination.currentPage < this.totalPages) {
            this.state.pagination.currentPage++;
        }
    }

    prevPage() {
        if (this.state.pagination.currentPage > 1) {
            this.state.pagination.currentPage--;
        }
    }

    // CHART RENDERING (Chart.js v4)
    async renderAllCharts() {
        if (typeof window.Chart === "undefined") {
            try {
                await loadBundle("web.chartjs_lib");
            } catch (e) {
                console.warn("Could not load web.chartjs_lib bundle:", e);
            }
        }

        if (typeof window.Chart === "undefined") {
            console.warn("Chart.js not loaded in window.Chart");
            return;
        }

        this.destroyAllCharts();

        if (this.state.is_empty) {
            return;
        }

        this.renderDailyChart();
        this.renderStageChart();
        this.renderSalespersonChart();
        this.renderEventChart();
        this.renderSourceChart();
        this.renderCountryChart();
    }

    renderDailyChart() {
        const el = this.dailyChartRef.el;
        if (!el || !this.state.dailyData.length) return;

        const labels = this.state.dailyData.map((d) => d.date_formatted || d.date);
        const leads = this.state.dailyData.map((d) => d.leads);
        const deals = this.state.dailyData.map((d) => d.deals);
        const won = this.state.dailyData.map((d) => d.won);

        this.chartInstances.daily = new window.Chart(el, {
            type: "line",
            data: {
                labels: labels,
                datasets: [
                    {
                        label: "Leads",
                        data: leads,
                        borderColor: "#C91D25",
                        backgroundColor: "rgba(201, 29, 37, 0.08)",
                        tension: 0.3,
                        fill: true,
                    },
                    {
                        label: "Deals",
                        data: deals,
                        borderColor: "#64748B",
                        backgroundColor: "rgba(100, 116, 139, 0.08)",
                        tension: 0.3,
                        fill: true,
                    },
                    {
                        label: "Won",
                        data: won,
                        borderColor: "#16A34A",
                        backgroundColor: "rgba(22, 163, 74, 0.12)",
                        tension: 0.3,
                        fill: true,
                    },
                ],
            },
            options: {
                responsive: true,
                maintainAspectRatio: false,
                plugins: {
                    legend: { position: "top" },
                    tooltip: { mode: "index", intersect: false },
                },
                scales: {
                    y: { beginAtZero: true, ticks: { precision: 0 } },
                },
            },
        });
    }

    renderStageChart() {
        const el = this.stageChartRef.el;
        if (!el || !this.state.stageData.length) return;

        const labels = this.state.stageData.map((s) => s.name);
        const counts = this.state.stageData.map((s) => s.count);

        const colors = [
            "#38bdf8",
            "#818cf8",
            "#c084fc",
            "#22c55e",
            "#ef4444",
            "#f59e0b",
            "#64748b",
        ];

        this.chartInstances.stage = new window.Chart(el, {
            type: "doughnut",
            data: {
                labels: labels,
                datasets: [
                    {
                        data: counts,
                        backgroundColor: colors.slice(0, labels.length),
                        borderWidth: 2,
                    },
                ],
            },
            options: {
                responsive: true,
                maintainAspectRatio: false,
                plugins: {
                    legend: { position: "right" },
                },
            },
        });
    }

    renderSalespersonChart() {
        const el = this.salespersonChartRef.el;
        if (!el || !this.state.salespersonData.length) return;

        const topSales = this.state.salespersonData.slice(0, 6);
        const labels = topSales.map((s) => s.name);
        const leads = topSales.map((s) => s.leads);
        const deals = topSales.map((s) => s.deals);
        const won = topSales.map((s) => s.won);

        this.chartInstances.salesperson = new window.Chart(el, {
            type: "bar",
            data: {
                labels: labels,
                datasets: [
                    { label: "Leads", data: leads, backgroundColor: "#C91D25" },
                    { label: "Deals", data: deals, backgroundColor: "#64748B" },
                    { label: "Won", data: won, backgroundColor: "#16A34A" },
                ],
            },
            options: {
                responsive: true,
                maintainAspectRatio: false,
                plugins: { legend: { position: "top" } },
                scales: { y: { beginAtZero: true, ticks: { precision: 0 } } },
            },
        });
    }

    renderEventChart() {
        const el = this.eventChartRef.el;
        if (!el || !this.state.eventData.length) return;

        const topEvents = this.state.eventData.slice(0, 6);
        const labels = topEvents.map((e) => e.name);
        const deals = topEvents.map((e) => e.deals);
        const won = topEvents.map((e) => e.won);

        this.chartInstances.event = new window.Chart(el, {
            type: "bar",
            data: {
                labels: labels,
                datasets: [
                    { label: "Deals", data: deals, backgroundColor: "#A9141B" },
                    { label: "Won", data: won, backgroundColor: "#16A34A" },
                ],
            },
            options: {
                indexAxis: "y",
                responsive: true,
                maintainAspectRatio: false,
                plugins: { legend: { position: "top" } },
                scales: { x: { beginAtZero: true, ticks: { precision: 0 } } },
            },
        });
    }

    renderSourceChart() {
        const el = this.sourceChartRef.el;
        if (!el || !this.state.sourceData.length) return;

        const topSources = this.state.sourceData.slice(0, 7);
        const labels = topSources.map((s) => s.name);
        const leads = topSources.map((s) => s.leads);

        const colors = [
            "#1877F2", // Facebook
            "#FF7A59", // HubSpot
            "#06B6D4", // Website
            "#000000", // TikTok
            "#EA4335", // Google
            "#0A66C2", // LinkedIn
            "#64748B", // Other
        ];

        this.chartInstances.source = new window.Chart(el, {
            type: "doughnut",
            data: {
                labels: labels,
                datasets: [
                    {
                        data: leads,
                        backgroundColor: colors.slice(0, labels.length),
                        borderWidth: 2,
                    },
                ],
            },
            options: {
                responsive: true,
                maintainAspectRatio: false,
                plugins: { legend: { position: "bottom" } },
            },
        });
    }

    renderCountryChart() {
        const el = this.countryChartRef.el;
        if (!el || !this.state.countryData.length) return;

        const topCountries = this.state.countryData.slice(0, 6);
        const labels = topCountries.map((c) => c.name);
        const deals = topCountries.map((c) => c.deals);
        const leads = topCountries.map((c) => c.leads);

        this.chartInstances.country = new window.Chart(el, {
            type: "bar",
            data: {
                labels: labels,
                datasets: [
                    { label: "Leads", data: leads, backgroundColor: "#C91D25" },
                    { label: "Deals", data: deals, backgroundColor: "#475569" },
                ],
            },
            options: {
                responsive: true,
                maintainAspectRatio: false,
                plugins: { legend: { position: "top" } },
                scales: { y: { beginAtZero: true, ticks: { precision: 0 } } },
            },
        });
    }
}

// Register OWL Client Action into Odoo 19 actions registry
registry.category("actions").add("crm_sales_dashboard", CrmSalesDashboard);

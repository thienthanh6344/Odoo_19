/** @odoo-module **/

import { Component, useState, onWillStart } from "@odoo/owl";
import { registry } from "@web/core/registry";
import { useService } from "@web/core/utils/hooks";
import { rpc } from "@web/core/network/rpc";

export class SaigonTradeMainDashboard extends Component {
    static template = "sgt_theme_saigontrade.SaigonTradeMainDashboard";
    static props = ["*"];

    setup() {
        this.actionService = useService("action");

        this.state = useState({
            loading: true,
            userName: "Business Manager",
            companyName: "SÀI GÒN TRADE",
            kpis: {
                total_leads: 0,
                total_contacts: 0,
                total_deals: 0,
                won_deals: 0,
                total_revenue: 0,
                conversion_rate: 0,
            },
            recentDeals: [],
            recentCvs: [],
        });

        onWillStart(async () => {
            await this.fetchData();
        });
    }

    async fetchData() {
        this.state.loading = true;
        try {
            const data = await rpc("/saigontrade/dashboard_data", {});
            if (data) {
                this.state.userName = data.user_name || "Manager";
                this.state.companyName = data.company_name || "SÀI GÒN TRADE";
                this.state.kpis = data.kpis || this.state.kpis;
                this.state.recentDeals = data.recent_deals || [];
                this.state.recentCvs = data.recent_cvs || [];
            }
        } catch (e) {
            console.warn("Failed to fetch dashboard data from server:", e);
        } finally {
            this.state.loading = false;
        }
    }

    formatMoney(val) {
        if (!val) return "0 ₫";
        return new Intl.NumberFormat("vi-VN", { style: "currency", currency: "VND", maximumFractionDigits: 0 }).format(val);
    }

    async openAction(act) {
        await this.actionService.doAction(act);
    }
}

// Register as an action component
registry.category("actions").add("saigontrade_main_dashboard", SaigonTradeMainDashboard);

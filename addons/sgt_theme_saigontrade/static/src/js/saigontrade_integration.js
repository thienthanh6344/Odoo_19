/** @odoo-module **/

import { Component, useState, onWillStart } from "@odoo/owl";
import { registry } from "@web/core/registry";
import { useService } from "@web/core/utils/hooks";
import { rpc } from "@web/core/network/rpc";

export class SaigonTradeIntegrationHub extends Component {
    static template = "sgt_theme_saigontrade.SaigonTradeIntegrationHub";
    static props = ["*"];

    setup() {
        this.actionService = useService("action");

        this.state = useState({
            loading: true,
            hubspot: {
                connected: false,
                contacts_count: 0,
                last_log: null,
            },
            gsheet: {
                connected: true,
                pending: 0,
                failed: 0,
                done: 0,
                queue: [],
            },
            odoo2: {
                connected: false,
                url: "http://127.0.0.1:8071",
            },
            social: {
                facebook_leads: 0,
                tiktok_leads: 0,
            },
        });

        onWillStart(async () => {
            await this.fetchData();
        });
    }

    async fetchData() {
        this.state.loading = true;
        try {
            const data = await rpc("/saigontrade/integration_data", {});
            if (data) {
                this.state.hubspot = data.hubspot || this.state.hubspot;
                this.state.gsheet = data.gsheet || this.state.gsheet;
                this.state.odoo2 = data.odoo2 || this.state.odoo2;
                this.state.social = data.social || this.state.social;
            }
        } catch (e) {
            console.warn("Failed to fetch integration data:", e);
        } finally {
            this.state.loading = false;
        }
    }

    async openAction(act, context = {}) {
        await this.actionService.doAction(act, {
            additionalContext: context,
        });
    }
}

registry.category("actions").add("saigontrade_integration_hub", SaigonTradeIntegrationHub);

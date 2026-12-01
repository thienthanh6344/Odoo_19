/** @odoo-module **/
import { Component } from "@odoo/owl";

export class KpiCard extends Component {
    static template = "sgt_hr_attendance_dashboard.KpiCard";
    static props = {
        card: { type: Object },
        onClick: { type: Function, optional: true },
    };

    onCardClick() {
        if (this.props.onClick) {
            this.props.onClick(this.props.card);
        }
    }
}

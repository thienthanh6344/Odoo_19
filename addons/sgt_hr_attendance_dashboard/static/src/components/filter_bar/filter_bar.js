/** @odoo-module **/
import { Component } from "@odoo/owl";

export class FilterBar extends Component {
    static template = "sgt_hr_attendance_dashboard.FilterBar";
    static props = {
        filters: { type: Object },
        filterOptions: { type: Object },
        autoRefreshInterval: { type: Number },
        onFilterChange: { type: Function },
        onPeriodChange: { type: Function },
        onApply: { type: Function },
        onReset: { type: Function },
        onAutoRefreshChange: { type: Function },
        onLoadDemo: { type: Function },
        onClearDemo: { type: Function },
    };

    onPeriodClick(period) {
        this.props.onPeriodChange(period);
    }

    onInputChange(field, ev) {
        this.props.onFilterChange(field, ev.target.value);
    }

    onAutoRefreshSelect(ev) {
        this.props.onAutoRefreshChange(parseInt(ev.target.value, 10));
    }
}

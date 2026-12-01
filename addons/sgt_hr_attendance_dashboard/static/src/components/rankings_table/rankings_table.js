/** @odoo-module **/
import { Component } from "@odoo/owl";

export class RankingsTable extends Component {
    static template = "sgt_hr_attendance_dashboard.RankingsTable";
    static props = {
        lateRanking: { type: Array },
        absenceRanking: { type: Array },
        onEmployeeClick: { type: Function },
        onViewAllLate: { type: Function },
    };

    onEmpClick(empId) {
        if (this.props.onEmployeeClick) {
            this.props.onEmployeeClick(empId);
        }
    }
}

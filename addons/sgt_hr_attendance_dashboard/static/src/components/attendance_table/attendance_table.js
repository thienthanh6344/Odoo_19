/** @odoo-module **/
import { Component, useState } from "@odoo/owl";

export class AttendanceTable extends Component {
    static template = "sgt_hr_attendance_dashboard.AttendanceTable";
    static props = {
        records: { type: Array },
        onEmployeeClick: { type: Function },
        onAttendanceClick: { type: Function, optional: true },
    };

    setup() {
        this.state = useState({
            searchQuery: "",
            statusFilter: "all",
            sortBy: "check_in",
            sortAsc: false,
            currentPage: 1,
            pageSize: 10,
        });
    }

    get filteredRecords() {
        let list = this.props.records || [];

        // Search query filter
        const q = this.state.searchQuery.trim().toLowerCase();
        if (q) {
            list = list.filter(
                (r) =>
                    (r.employee_name && r.employee_name.toLowerCase().includes(q)) ||
                    (r.department_name && r.department_name.toLowerCase().includes(q))
            );
        }

        // Status pill filter
        if (this.state.statusFilter !== "all") {
            list = list.filter((r) => r.status === this.state.statusFilter);
        }

        // Sorting
        list = [...list].sort((a, b) => {
            let valA = a[this.state.sortBy] || "";
            let valB = b[this.state.sortBy] || "";
            if (valA < valB) return this.state.sortAsc ? -1 : 1;
            if (valA > valB) return this.state.sortAsc ? 1 : -1;
            return 0;
        });

        return list;
    }

    get totalPages() {
        return Math.max(1, Math.ceil(this.filteredRecords.length / this.state.pageSize));
    }

    get paginatedRecords() {
        const start = (this.state.currentPage - 1) * this.state.pageSize;
        return this.filteredRecords.slice(start, start + this.state.pageSize);
    }

    onSearchInput(ev) {
        this.state.searchQuery = ev.target.value;
        this.state.currentPage = 1;
    }

    setStatusFilter(status) {
        this.state.statusFilter = status;
        this.state.currentPage = 1;
    }

    toggleSort(field) {
        if (this.state.sortBy === field) {
            this.state.sortAsc = !this.state.sortAsc;
        } else {
            this.state.sortBy = field;
            this.state.sortAsc = true;
        }
    }

    prevPage() {
        if (this.state.currentPage > 1) {
            this.state.currentPage--;
        }
    }

    nextPage() {
        if (this.state.currentPage < this.totalPages) {
            this.state.currentPage++;
        }
    }

    onEmpClick(empId) {
        if (this.props.onEmployeeClick) {
            this.props.onEmployeeClick(empId);
        }
    }

    onAttClick(attId) {
        if (attId && this.props.onAttendanceClick) {
            this.props.onAttendanceClick(attId);
        }
    }
}

/** @odoo-module **/
import { Component, onMounted, onWillUnmount, useRef, useEffect } from "@odoo/owl";

export class DepartmentChart extends Component {
    static template = "sgt_hr_attendance_dashboard.DepartmentChart";
    static props = {
        data: { type: Array },
        onDepartmentClick: { type: Function, optional: true },
    };

    setup() {
        this.canvasRef = useRef("canvas");
        this.chartInstance = null;

        useEffect(() => {
            this.renderChart();
        }, () => [this.props.data]);

        onWillUnmount(() => {
            this.destroyChart();
        });
    }

    destroyChart() {
        if (this.chartInstance) {
            try {
                this.chartInstance.destroy();
            } catch (e) {
                console.error("Error destroying DepartmentChart:", e);
            }
            this.chartInstance = null;
        }
    }

    renderChart() {
        this.destroyChart();
        const canvas = this.canvasRef.el;
        if (!canvas || !window.Chart || !this.props.data || !this.props.data.length) {
            return;
        }

        const labels = this.props.data.map((d) => d.department_name);
        const rates = this.props.data.map((d) => d.attendance_rate);

        // Color coding: >= 90% green, 75-89% amber, < 75% red
        const colors = rates.map((r) => {
            if (r >= 90) return "#16A34A";
            if (r >= 75) return "#F59E0B";
            return "#DC2626";
        });

        this.chartInstance = new window.Chart(canvas, {
            type: "bar",
            data: {
                labels: labels,
                datasets: [
                    {
                        label: "Attendance Rate (%)",
                        data: rates,
                        backgroundColor: colors,
                        borderRadius: 6,
                        maxBarThickness: 45,
                    },
                ],
            },
            options: {
                responsive: true,
                maintainAspectRatio: false,
                onClick: (event, elements) => {
                    if (elements && elements.length > 0 && this.props.onDepartmentClick) {
                        const index = elements[0].index;
                        const dept = this.props.data[index];
                        if (dept) {
                            this.props.onDepartmentClick(dept.department_id);
                        }
                    }
                },
                plugins: {
                    legend: { display: false },
                    tooltip: {
                        callbacks: {
                            label: (context) => ` Attendance Rate: ${context.raw}%`,
                            afterLabel: (context) => {
                                const dept = this.props.data[context.dataIndex];
                                return ` Employees: ${dept.total_employees} | Present: ${dept.present_count}`;
                            },
                        },
                    },
                },
                scales: {
                    y: {
                        beginAtZero: true,
                        max: 100,
                        ticks: {
                            callback: (val) => `${val}%`,
                            font: { size: 11 },
                        },
                        grid: { color: "#F1F5F9" },
                    },
                    x: {
                        ticks: { font: { size: 11, weight: 600 } },
                        grid: { display: false },
                    },
                },
            },
        });
    }
}

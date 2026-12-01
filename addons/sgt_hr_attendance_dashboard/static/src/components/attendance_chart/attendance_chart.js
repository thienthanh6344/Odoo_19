/** @odoo-module **/
import { Component, onMounted, onWillUnmount, useRef, useEffect } from "@odoo/owl";

export class AttendanceChart extends Component {
    static template = "sgt_hr_attendance_dashboard.AttendanceChart";
    static props = {
        data: { type: Array },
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
                console.error("Error destroying AttendanceChart:", e);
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

        const labels = this.props.data.map((d) => `${d.date_label} (${d.day_name})`);
        const present = this.props.data.map((d) => d.present);
        const absent = this.props.data.map((d) => d.absent);
        const late = this.props.data.map((d) => d.late);
        const onLeave = this.props.data.map((d) => d.on_leave);

        this.chartInstance = new window.Chart(canvas, {
            type: "line",
            data: {
                labels: labels,
                datasets: [
                    {
                        label: "Present",
                        data: present,
                        borderColor: "#16A34A",
                        backgroundColor: "rgba(22, 163, 74, 0.12)",
                        tension: 0.3,
                        fill: true,
                        pointRadius: 4,
                    },
                    {
                        label: "Late Arrival",
                        data: late,
                        borderColor: "#F59E0B",
                        backgroundColor: "rgba(245, 158, 11, 0.12)",
                        tension: 0.3,
                        fill: true,
                        pointRadius: 4,
                    },
                    {
                        label: "On Leave",
                        data: onLeave,
                        borderColor: "#8B5CF6",
                        backgroundColor: "rgba(139, 92, 246, 0.12)",
                        tension: 0.3,
                        fill: true,
                        pointRadius: 4,
                    },
                    {
                        label: "Absent",
                        data: absent,
                        borderColor: "#DC2626",
                        backgroundColor: "rgba(220, 38, 38, 0.12)",
                        tension: 0.3,
                        fill: true,
                        pointRadius: 4,
                    },
                ],
            },
            options: {
                responsive: true,
                maintainAspectRatio: false,
                interaction: {
                    mode: "index",
                    intersect: false,
                },
                plugins: {
                    legend: {
                        position: "top",
                        labels: {
                            usePointStyle: true,
                            boxWidth: 8,
                            font: { size: 12, weight: 600 },
                        },
                    },
                    tooltip: {
                        padding: 10,
                        boxPadding: 4,
                    },
                },
                scales: {
                    y: {
                        beginAtZero: true,
                        ticks: { precision: 0, font: { size: 11 } },
                        grid: { color: "#F1F5F9" },
                    },
                    x: {
                        ticks: { font: { size: 11 } },
                        grid: { display: false },
                    },
                },
            },
        });
    }
}

/** @odoo-module **/
import { Component, onMounted, onWillUnmount, useRef, useEffect } from "@odoo/owl";

export class StatusDonutChart extends Component {
    static template = "sgt_hr_attendance_dashboard.StatusDonutChart";
    static props = {
        data: { type: Object },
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
                console.error("Error destroying StatusDonutChart:", e);
            }
            this.chartInstance = null;
        }
    }

    renderChart() {
        this.destroyChart();
        const canvas = this.canvasRef.el;
        if (!canvas || !window.Chart || !this.props.data || !this.props.data.counts) {
            return;
        }

        const counts = this.props.data.counts;
        const total = counts.reduce((acc, v) => acc + v, 0);
        if (total === 0) {
            return;
        }

        this.chartInstance = new window.Chart(canvas, {
            type: "doughnut",
            data: {
                labels: this.props.data.labels,
                datasets: [
                    {
                        data: counts,
                        backgroundColor: this.props.data.colors,
                        borderWidth: 2,
                        borderColor: "#FFFFFF",
                        hoverOffset: 4,
                    },
                ],
            },
            options: {
                responsive: true,
                maintainAspectRatio: true,
                plugins: {
                    legend: {
                        position: "right",
                        labels: {
                            usePointStyle: true,
                            boxWidth: 8,
                            padding: 10,
                            font: { size: 11, weight: 600 },
                        },
                    },
                    tooltip: {
                        callbacks: {
                            label: function (context) {
                                const val = context.raw || 0;
                                const pct = total > 0 ? Math.round((val / total) * 100) : 0;
                                return ` ${context.label}: ${val} (${pct}%)`;
                            },
                        },
                    },
                },
            },
        });
    }
}

# -*- coding: utf-8 -*-
import csv
import io
from datetime import datetime, date
import logging
from odoo import http, _
from odoo.http import request, content_disposition

_logger = logging.getLogger(__name__)


class CrmAnalyticsController(http.Controller):

    @http.route("/crm_analytics/export_csv", type="http", auth="user")
    def export_csv(self, **kwargs):
        """
        Export CRM Sales Dashboard data to CSV file matching active filters.
        UTF-8 with BOM for complete Microsoft Excel compatibility.
        """
        filters = {
            "date_from": kwargs.get("date_from") or "",
            "date_to": kwargs.get("date_to") or "",
            "salesperson_id": kwargs.get("salesperson_id") or "all",
            "event": kwargs.get("event") or "all",
            "country_id": kwargs.get("country_id") or "all",
            "source_id": kwargs.get("source_id") or "all",
        }

        # Fetch dashboard data
        data = request.env["crm.analytics.dashboard"].get_dashboard_data(filters)
        kpis = data.get("kpis", {})
        summary = data.get("summary", [])

        # Get filter label representations
        filter_options = request.env["crm.analytics.dashboard"].get_filter_options()
        salesperson_name = _("Tất cả")
        if filters["salesperson_id"] != "all":
            sp = next((s["name"] for s in filter_options["salespersons"] if str(s["id"]) == str(filters["salesperson_id"])), filters["salesperson_id"])
            salesperson_name = sp

        country_name = _("Tất cả")
        if filters["country_id"] != "all":
            c = next((c["name"] for c in filter_options["countries"] if str(c["id"]) == str(filters["country_id"])), filters["country_id"])
            country_name = c

        source_name = _("Tất cả")
        if filters["source_id"] != "all":
            s = next((s["name"] for s in filter_options["sources"] if str(s["id"]) == str(filters["source_id"])), filters["source_id"])
            source_name = s

        event_name = filters["event"] if filters["event"] != "all" else _("Tất cả")

        # Build CSV string with UTF-8 BOM
        output = io.StringIO()
        output.write("\ufeff")  # UTF-8 BOM for Excel
        writer = csv.writer(output, delimiter=",", quoting=csv.QUOTE_MINIMAL)

        # 1. Report Header
        writer.writerow(["BÁO CÁO PHÂN TÍCH CRM SALES - SAIGONTRADE"])
        writer.writerow(["Thời gian xuất báo cáo", datetime.now().strftime("%d/%m/%Y %H:%M:%S")])
        writer.writerow([])

        # 2. Applied Filters
        writer.writerow(["--- BỘ LỌC ÁP DỤNG ---"])
        writer.writerow(["Từ ngày (Date From)", filters["date_from"] or _("Toàn bộ")])
        writer.writerow(["Đến ngày (Date To)", filters["date_to"] or _("Toàn bộ")])
        writer.writerow(["Nhân viên (Salesperson)", salesperson_name])
        writer.writerow(["Sự kiện (Event)", event_name])
        writer.writerow(["Quốc gia (Country)", country_name])
        writer.writerow(["Nguồn (Source)", source_name])
        writer.writerow([])

        # 3. KPI Summary
        writer.writerow(["--- CHỈ SỐ KPI CHÍNH ---"])
        writer.writerow(["Chỉ số", "Giá trị", "Định dạng"])
        writer.writerow(["Total Leads (Tổng Leads)", kpis.get("total_leads", 0), kpis.get("total_leads", 0)])
        writer.writerow(["Total Deals (Tổng Deals)", kpis.get("total_deals", 0), kpis.get("total_deals", 0)])
        writer.writerow(["Won (Thành công)", kpis.get("won", 0), kpis.get("won", 0)])
        writer.writerow(["Lost (Thất bại)", kpis.get("lost", 0), kpis.get("lost", 0)])
        writer.writerow(["Conversion Rate (Tỷ lệ chuyển đổi)", f"{kpis.get('conversion_rate', 0)}%", f"{kpis.get('conversion_rate', 0)}%"])
        writer.writerow(["Revenue (Tổng doanh thu Won)", kpis.get("revenue", 0), kpis.get("revenue_formatted", "0 ₫")])
        writer.writerow(["Avg Deal Value (Giá trị Deal TB)", kpis.get("avg_deal_value", 0), kpis.get("avg_deal_value_formatted", "0 ₫")])
        writer.writerow([])

        # 4. Detailed Summary Table
        writer.writerow(["--- BẢNG CHI TIẾT CRM SALES SUMMARY ---"])
        headers = [
            "Ngày",
            "Nhân viên",
            "Sự kiện",
            "Quốc gia",
            "Nguồn",
            "Giai đoạn",
            "Leads",
            "Deals",
            "Won",
            "Lost",
            "Doanh thu (VNĐ)",
            "Doanh thu hiển thị",
        ]
        writer.writerow(headers)

        for row in summary:
            writer.writerow([
                row.get("date", ""),
                row.get("salesperson", ""),
                row.get("event", ""),
                row.get("country", ""),
                row.get("source", ""),
                row.get("stage", ""),
                row.get("leads", 0),
                row.get("deals", 0),
                row.get("won", 0),
                row.get("lost", 0),
                row.get("revenue", 0),
                row.get("revenue_formatted", "0 ₫"),
            ])

        csv_content = output.getvalue().encode("utf-8-sig")
        date_suffix = filters["date_to"] or date.today().strftime("%Y-%m-%d")
        filename = f"crm_sales_dashboard_{date_suffix}.csv"

        return request.make_response(
            csv_content,
            headers=[
                ("Content-Type", "text/csv; charset=utf-8"),
                ("Content-Disposition", content_disposition(filename)),
            ],
        )

    @http.route("/crm_analytics/export_pdf", type="http", auth="user")
    def export_pdf(self, **kwargs):
        """
        Export CRM Sales Dashboard report to PDF using Odoo QWeb & wkhtmltopdf.
        """
        filters = {
            "date_from": kwargs.get("date_from") or "",
            "date_to": kwargs.get("date_to") or "",
            "salesperson_id": kwargs.get("salesperson_id") or "all",
            "event": kwargs.get("event") or "all",
            "country_id": kwargs.get("country_id") or "all",
            "source_id": kwargs.get("source_id") or "all",
        }

        data = request.env["crm.analytics.dashboard"].get_dashboard_data(filters)
        filter_options = request.env["crm.analytics.dashboard"].get_filter_options()

        # Labels for filters
        salesperson_name = _("Tất cả")
        if filters["salesperson_id"] != "all":
            salesperson_name = next((s["name"] for s in filter_options["salespersons"] if str(s["id"]) == str(filters["salesperson_id"])), filters["salesperson_id"])

        country_name = _("Tất cả")
        if filters["country_id"] != "all":
            country_name = next((c["name"] for c in filter_options["countries"] if str(c["id"]) == str(filters["country_id"])), filters["country_id"])

        source_name = _("Tất cả")
        if filters["source_id"] != "all":
            source_name = next((s["name"] for s in filter_options["sources"] if str(s["id"]) == str(filters["source_id"])), filters["source_id"])

        event_name = filters["event"] if filters["event"] != "all" else _("Tất cả")

        render_context = {
            "filters": filters,
            "filter_labels": {
                "salesperson": salesperson_name,
                "country": country_name,
                "source": source_name,
                "event": event_name,
            },
            "kpis": data.get("kpis", {}),
            "stages": data.get("stages", []),
            "salespersons": data.get("salespersons", []),
            "events": data.get("events", []),
            "sources": data.get("sources", []),
            "countries": data.get("countries", []),
            "summary": data.get("summary", [])[:50],  # Top 50 summary rows for clean PDF layout
            "company": request.env.company,
            "today_str": datetime.now().strftime("%d/%m/%Y %H:%M"),
        }

        # Render QWeb template to PDF
        pdf_content, dummy = request.env["ir.actions.report"]._render_qweb_pdf(
            "sgt_crm_analytics.action_report_crm_sales_dashboard",
            res_ids=[],
            data=render_context,
        )

        date_suffix = filters["date_to"] or date.today().strftime("%Y-%m-%d")
        filename = f"crm_sales_dashboard_{date_suffix}.pdf"

        return request.make_response(
            pdf_content,
            headers=[
                ("Content-Type", "application/pdf"),
                ("Content-Disposition", content_disposition(filename)),
            ],
        )

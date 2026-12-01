# -*- coding: utf-8 -*-
import calendar
from datetime import date, datetime, time
from odoo import api, fields, models, _
from odoo.exceptions import ValidationError


class SgtSalesKpi(models.Model):
    _name = "sgt.sales.kpi"
    _description = "Salesperson Monthly Sales KPI"
    _order = "month desc, revenue_achievement desc, id desc"
    _rec_name = "display_name"

    _unique_salesperson_month = models.Constraint(
        "UNIQUE(salesperson_id, month)",
        "KPI for this salesperson and month already exists."
    )

    # 1. SALESPERSON & ORGANIZATION
    salesperson_id = fields.Many2one(
        "res.users",
        string="Salesperson",
        required=True,
        default=lambda self: self.env.user,
        index=True,
        ondelete="cascade",
    )
    salesperson = fields.Many2one(
        "res.users",
        string="Salesperson Alias",
        related="salesperson_id",
        store=False,
        readonly=True,
    )
    user_id = fields.Many2one(
        "res.users",
        string="Salesperson User",
        related="salesperson_id",
        store=True,
        index=True,
        readonly=True,
    )
    company_id = fields.Many2one(
        "res.company",
        string="Company",
        default=lambda self: self.env.company,
        required=True,
    )
    currency_id = fields.Many2one(
        "res.currency",
        string="Currency",
        related="company_id.currency_id",
        readonly=True,
    )

    # 2. MONTH DEFINITION
    month = fields.Date(
        string="Month",
        required=True,
        default=lambda self: fields.Date.context_today(self).replace(day=1),
        index=True,
        help="First day of the KPI month (e.g. 2026-10-01)",
    )
    month_display = fields.Char(
        string="Month Display",
        compute="_compute_month_display",
        store=True,
        index=True,
    )
    display_name = fields.Char(
        string="Name",
        compute="_compute_display_name",
        store=True,
    )

    # 3. REVENUE TARGET & ACTUALS
    target_revenue = fields.Monetary(
        string="Target Revenue",
        currency_field="currency_id",
        default=0.0,
        required=True,
        help="Monthly revenue target assigned to the salesperson.",
    )
    actual_revenue = fields.Monetary(
        string="Actual Revenue",
        currency_field="currency_id",
        compute="_compute_kpi_metrics",
        store=True,
        readonly=True,
        help="Total revenue confirmed from valid Sales Orders in this month.",
    )
    revenue_achievement = fields.Float(
        string="Revenue Achievement (%)",
        compute="_compute_kpi_metrics",
        store=True,
        digits=(16, 2),
        readonly=True,
        help="(Actual Revenue / Target Revenue) * 100",
    )
    forecast_revenue = fields.Monetary(
        string="Forecast Revenue",
        currency_field="currency_id",
        compute="_compute_kpi_metrics",
        store=True,
        readonly=True,
        help="Projected month-end revenue calculated from current pace and total days in month.",
    )
    forecast_achievement = fields.Float(
        string="Forecast Achievement (%)",
        compute="_compute_kpi_metrics",
        store=True,
        digits=(16, 2),
        readonly=True,
        help="(Forecast Revenue / Target Revenue) * 100",
    )

    # 4. DEALS & CONVERSION
    target_deals = fields.Integer(
        string="Target Deals",
        default=0,
        help="Target number of won deals assigned for this month.",
    )
    won_deals = fields.Integer(
        string="Won Deals",
        compute="_compute_kpi_metrics",
        store=True,
        readonly=True,
        help="Count of CRM Opportunities marked as Won in this month.",
    )
    total_opportunities = fields.Integer(
        string="Total Opportunities",
        compute="_compute_kpi_metrics",
        store=True,
        readonly=True,
        help="Total CRM Opportunities active or closed in this month.",
    )
    conversion_rate = fields.Float(
        string="Conversion Rate (%)",
        compute="_compute_kpi_metrics",
        store=True,
        digits=(16, 2),
        readonly=True,
        help="(Won Deals / Total Opportunities) * 100",
    )
    deal_achievement = fields.Float(
        string="Deal Achievement (%)",
        compute="_compute_kpi_metrics",
        store=True,
        digits=(16, 2),
        readonly=True,
        help="(Won Deals / Target Deals) * 100",
    )

    # 5. STATUS & RANKING
    kpi_status = fields.Selection(
        [
            ("draft", "Draft"),
            ("on_track", "On Track"),
            ("achieved", "Achieved"),
            ("warning", "Warning"),
            ("failed", "Failed"),
        ],
        string="Status",
        compute="_compute_kpi_metrics",
        store=True,
        index=True,
        default="draft",
        readonly=True,
    )
    ranking = fields.Integer(
        string="Ranking",
        compute="_compute_ranking",
        store=False,
        readonly=True,
        help="Performance ranking among sales representatives for this month.",
    )

    # -------------------------------------------------------------------------
    # CONSTRAINTS & NORMALIZATION
    # -------------------------------------------------------------------------
    @api.constrains("salesperson_id", "month")
    def _check_unique_salesperson_month(self):
        for record in self:
            if record.salesperson_id and record.month:
                duplicate = self.search([
                    ("id", "!=", record.id),
                    ("salesperson_id", "=", record.salesperson_id.id),
                    ("month", "=", record.month),
                ], limit=1)
                if duplicate:
                    raise ValidationError(_("KPI for this salesperson and month already exists."))

    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            if vals.get("month"):
                m_date = fields.Date.from_string(vals["month"])
                vals["month"] = m_date.replace(day=1)
            # ORM Pre-validation against duplicates
            sp_id = vals.get("salesperson_id")
            m_val = vals.get("month")
            if sp_id and m_val:
                existing = self.search([
                    ("salesperson_id", "=", sp_id),
                    ("month", "=", m_val),
                ], limit=1)
                if existing:
                    raise ValidationError(_("KPI for this salesperson and month already exists."))
        return super().create(vals_list)

    def write(self, vals):
        if "month" in vals and vals["month"]:
            m_date = fields.Date.from_string(vals["month"])
            vals["month"] = m_date.replace(day=1)
        if "salesperson_id" in vals or "month" in vals:
            for record in self:
                sp_id = vals.get("salesperson_id", record.salesperson_id.id)
                m_val = vals.get("month", record.month)
                duplicate = self.search([
                    ("id", "!=", record.id),
                    ("salesperson_id", "=", sp_id),
                    ("month", "=", m_val),
                ], limit=1)
                if duplicate:
                    raise ValidationError(_("KPI for this salesperson and month already exists."))
        return super().write(vals)

    # -------------------------------------------------------------------------
    # COMPUTED FIELDS
    # -------------------------------------------------------------------------
    @api.depends("month")
    def _compute_month_display(self):
        for record in self:
            if record.month:
                record.month_display = record.month.strftime("%B %Y")
            else:
                record.month_display = ""

    @api.depends("salesperson_id", "month")
    def _compute_display_name(self):
        for record in self:
            sp_name = record.salesperson_id.name or _("Unknown Salesperson")
            m_str = record.month.strftime("%B %Y") if record.month else _("No Month")
            record.display_name = f"{sp_name} - {m_str}"

    @api.depends("salesperson_id", "month", "target_revenue", "target_deals")
    def _compute_kpi_metrics(self):
        today = fields.Date.context_today(self)
        SaleOrder = self.env["sale.order"]
        CrmLead = self.env["crm.lead"]

        for record in self:
            if not record.salesperson_id or not record.month:
                record.actual_revenue = 0.0
                record.won_deals = 0
                record.total_opportunities = 0
                record.conversion_rate = 0.0
                record.revenue_achievement = 0.0
                record.deal_achievement = 0.0
                record.forecast_revenue = 0.0
                record.forecast_achievement = 0.0
                record.kpi_status = "draft"
                continue

            year = record.month.year
            month_num = record.month.month
            num_days = calendar.monthrange(year, month_num)[1]

            start_dt = datetime.combine(date(year, month_num, 1), time.min)
            end_dt = datetime.combine(date(year, month_num, num_days), time.max)

            # 1. ACTUAL REVENUE FROM SALE.ORDER
            # Confirmed orders: state == 'sale' (excluding draft, sent, cancel)
            orders = SaleOrder.search([
                ("user_id", "=", record.salesperson_id.id),
                ("state", "=", "sale"),
                ("date_order", ">=", start_dt),
                ("date_order", "<=", end_dt),
            ])
            actual_rev = sum(orders.mapped("amount_total"))
            record.actual_revenue = actual_rev

            # 2. WON DEALS FROM CRM.LEAD
            # Opportunity with stage_id.is_won = True
            won_domain = [
                ("user_id", "=", record.salesperson_id.id),
                ("stage_id.is_won", "=", True),
                "|",
                "&", ("date_closed", ">=", start_dt), ("date_closed", "<=", end_dt),
                "&", ("date_closed", "=", False), "&", ("create_date", ">=", start_dt), ("create_date", "<=", end_dt),
            ]
            won_leads = CrmLead.search(won_domain)
            won_count = len(won_leads)
            record.won_deals = won_count

            # 3. TOTAL OPPORTUNITIES & CONVERSION RATE
            all_leads_domain = [
                ("user_id", "=", record.salesperson_id.id),
                "|",
                "&", ("create_date", ">=", start_dt), ("create_date", "<=", end_dt),
                "&", ("date_closed", ">=", start_dt), ("date_closed", "<=", end_dt),
            ]
            all_leads = CrmLead.search(all_leads_domain)
            total_opps = max(len(all_leads), won_count)
            record.total_opportunities = total_opps

            if total_opps > 0:
                record.conversion_rate = round((won_count / total_opps) * 100.0, 2)
            else:
                record.conversion_rate = 0.0

            # 4. ACHIEVEMENTS
            if record.target_revenue > 0:
                record.revenue_achievement = round((actual_rev / record.target_revenue) * 100.0, 2)
            else:
                record.revenue_achievement = 0.0

            if record.target_deals > 0:
                record.deal_achievement = round((won_count / record.target_deals) * 100.0, 2)
            else:
                record.deal_achievement = 0.0

            # 5. FORECAST REVENUE & FORECAST ACHIEVEMENT
            is_current_month = (today.year == year and today.month == month_num)
            is_past_month = (year < today.year) or (year == today.year and month_num < today.month)

            if is_current_month:
                days_elapsed = min(max(today.day, 1), num_days)
                forecast_rev = round((actual_rev / days_elapsed) * num_days, 2)
            elif is_past_month:
                # Past month completed
                forecast_rev = actual_rev
            else:
                # Future month
                forecast_rev = 0.0

            record.forecast_revenue = forecast_rev
            if record.target_revenue > 0:
                record.forecast_achievement = round((forecast_rev / record.target_revenue) * 100.0, 2)
            else:
                record.forecast_achievement = 0.0

            # 6. KPI STATUS
            if record.target_revenue <= 0 and record.target_deals <= 0:
                record.kpi_status = "draft"
            elif record.revenue_achievement >= 100.0:
                record.kpi_status = "achieved"
            elif is_past_month:
                # Month ended without reaching target
                record.kpi_status = "failed"
            elif is_current_month:
                if record.forecast_achievement >= 100.0:
                    record.kpi_status = "on_track"
                else:
                    record.kpi_status = "warning"
            else:
                # Future month configured
                record.kpi_status = "draft"

    def _compute_ranking(self):
        for record in self:
            if not record.month or not record.id:
                record.ranking = 1
                continue
            month_records = self.search([
                ("month", "=", record.month)
            ])
            # In-memory cache-aware sort by revenue_achievement and actual_revenue
            sorted_records = month_records.sorted(
                key=lambda r: (r.revenue_achievement, r.actual_revenue, -r.id),
                reverse=True
            )
            ids_list = sorted_records.ids
            if record.id in ids_list:
                record.ranking = ids_list.index(record.id) + 1
            else:
                record.ranking = len(ids_list) + 1

    # -------------------------------------------------------------------------
    # ACTIONS
    # -------------------------------------------------------------------------
    def action_recalculate(self):
        """Action button to trigger immediate recalculation of metrics."""
        self._compute_kpi_metrics()
        return True

    # -------------------------------------------------------------------------
    # OWL DASHBOARD API
    # -------------------------------------------------------------------------
    @api.model
    def get_dashboard_data(self, filters=None):
        """Returns structured analytics and ranking data for OWL Sales KPI Dashboard."""
        filters = filters or {}
        selected_month = filters.get("month")
        selected_salesperson = filters.get("salesperson_id")

        today = fields.Date.context_today(self)
        if not selected_month:
            selected_month = today.replace(day=1).strftime("%Y-%m-%d")
        else:
            try:
                selected_month = fields.Date.from_string(selected_month).replace(day=1).strftime("%Y-%m-%d")
            except Exception:
                selected_month = today.replace(day=1).strftime("%Y-%m-%d")

        domain = [("month", "=", selected_month)]

        # Check permissions
        is_manager = self.env.user.has_group("sales_team.group_sale_manager") or self.env.is_admin()
        if not is_manager:
            domain.append(("salesperson_id", "=", self.env.user.id))
        elif selected_salesperson and selected_salesperson != "all":
            try:
                domain.append(("salesperson_id", "=", int(selected_salesperson)))
            except (ValueError, TypeError):
                pass

        kpis = self.search(domain, order="revenue_achievement desc, actual_revenue desc, id asc")

        # 1. Available Months for dropdown selector
        all_kpi_months = self.search([]).mapped("month")
        months_set = sorted(set(all_kpi_months), reverse=True)
        available_months = []
        for m_date in months_set:
            if m_date:
                m_date = m_date.replace(day=1)
                val_str = m_date.strftime("%Y-%m-%d")
                label_str = m_date.strftime("%B %Y")
                if not any(item["value"] == val_str for item in available_months):
                    available_months.append({"value": val_str, "label": label_str})

        if not any(item["value"] == selected_month for item in available_months):
            curr_date = fields.Date.from_string(selected_month)
            available_months.insert(0, {
                "value": selected_month,
                "label": curr_date.strftime("%B %Y"),
            })

        # 2. Available Salespeople for dropdown
        salespeople_domain = []
        if not is_manager:
            salespeople_domain.append(("id", "=", self.env.user.id))
        salespeople_records = self.env["res.users"].search(salespeople_domain, order="name asc")
        available_salespeople = [
            {"id": u.id, "name": u.name} for u in salespeople_records
        ]

        # 3. KPI Cards Aggregation
        total_target_revenue = sum(kpis.mapped("target_revenue"))
        total_actual_revenue = sum(kpis.mapped("actual_revenue"))
        total_forecast_revenue = sum(kpis.mapped("forecast_revenue"))
        total_target_deals = sum(kpis.mapped("target_deals"))
        total_won_deals = sum(kpis.mapped("won_deals"))
        total_opps = sum(kpis.mapped("total_opportunities"))

        overall_rev_achievement = (
            round((total_actual_revenue / total_target_revenue) * 100.0, 2)
            if total_target_revenue > 0 else 0.0
        )
        overall_conversion_rate = (
            round((total_won_deals / total_opps) * 100.0, 2)
            if total_opps > 0 else 0.0
        )

        # 4. Chart Data (Target vs Actual vs Forecast)
        chart_labels = []
        chart_targets = []
        chart_actuals = []
        chart_forecasts = []

        for k in kpis:
            chart_labels.append(k.salesperson_id.name or _("Unknown"))
            chart_targets.append(k.target_revenue)
            chart_actuals.append(k.actual_revenue)
            chart_forecasts.append(k.forecast_revenue)

        # 5. Sales Ranking & Performance Alerts
        ranking_list = []
        alerts = []

        for idx, k in enumerate(kpis):
            rank = idx + 1
            sp_name = k.salesperson_id.name or _("Salesperson")
            achievement = k.revenue_achievement

            ranking_list.append({
                "rank": rank,
                "salesperson_id": k.salesperson_id.id,
                "salesperson": sp_name,
                "target_revenue": k.target_revenue,
                "actual_revenue": k.actual_revenue,
                "forecast_revenue": k.forecast_revenue,
                "revenue_achievement": achievement,
                "target_deals": k.target_deals,
                "won_deals": k.won_deals,
                "conversion_rate": k.conversion_rate,
                "kpi_status": k.kpi_status,
            })

            # Alerts logic
            if k.kpi_status == "achieved":
                alerts.append({
                    "salesperson": sp_name,
                    "achievement": achievement,
                    "status": "achieved",
                    "badge_class": "success",
                    "icon": "🟢",
                    "message": f"🟢 {sp_name} – {achievement:.1f}% target (Achieved)",
                })
            elif k.kpi_status == "on_track":
                alerts.append({
                    "salesperson": sp_name,
                    "achievement": achievement,
                    "status": "on_track",
                    "badge_class": "info",
                    "icon": "🔵",
                    "message": f"🔵 {sp_name} – {achievement:.1f}% actual, forecast on track ({k.forecast_achievement:.1f}%)",
                })
            elif k.kpi_status == "warning":
                alerts.append({
                    "salesperson": sp_name,
                    "achievement": achievement,
                    "status": "warning",
                    "badge_class": "warning",
                    "icon": "⚠️",
                    "message": f"⚠️ {sp_name} – {achievement:.1f}% target (Warning)",
                })
            elif k.kpi_status == "failed":
                alerts.append({
                    "salesperson": sp_name,
                    "achievement": achievement,
                    "status": "failed",
                    "badge_class": "danger",
                    "icon": "🔴",
                    "message": f"🔴 {sp_name} – {achievement:.1f}% target (Failed)",
                })

        currency = self.env.company.currency_id
        currency_symbol = currency.symbol or "VND"
        currency_position = currency.position or "after"

        return {
            "selected_month": selected_month,
            "selected_salesperson": selected_salesperson or "all",
            "is_manager": is_manager,
            "currency_symbol": currency_symbol,
            "currency_position": currency_position,
            "available_months": available_months,
            "available_salespeople": available_salespeople,
            "summary": {
                "total_target_revenue": total_target_revenue,
                "total_actual_revenue": total_actual_revenue,
                "total_forecast_revenue": total_forecast_revenue,
                "overall_rev_achievement": overall_rev_achievement,
                "total_target_deals": total_target_deals,
                "total_won_deals": total_won_deals,
                "overall_conversion_rate": overall_conversion_rate,
                "salespeople_count": len(kpis),
            },
            "chart_data": {
                "labels": chart_labels,
                "targets": chart_targets,
                "actuals": chart_actuals,
                "forecasts": chart_forecasts,
            },
            "ranking": ranking_list,
            "alerts": alerts,
        }

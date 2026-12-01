# -*- coding: utf-8 -*-
import logging
from odoo import api, fields, models, _

_logger = logging.getLogger(__name__)


class CrmLead(models.Model):
    _inherit = "crm.lead"

    # Core Scoring Fields
    x_sgt_lead_score = fields.Float(
        string="Lead Score",
        default=0.0,
        digits=(6, 1),
        tracking=True,
        index=True,
        help="Overall calculated score based on active scoring rules.",
    )
    x_sgt_score_level = fields.Selection([
        ("cold", "Cold"),
        ("warm", "Warm"),
        ("hot", "Hot"),
    ], string="Score Level", default="cold", tracking=True, index=True)

    x_sgt_interest_level = fields.Selection([
        ("low", "Low"),
        ("medium", "Medium"),
        ("high", "High"),
        ("very_high", "Very High"),
    ], string="Interest Level", tracking=True)

    # Score Breakdown Components
    x_sgt_source_score = fields.Float(string="Source Score", default=0.0, digits=(6, 1))
    x_sgt_country_score = fields.Float(string="Country Score", default=0.0, digits=(6, 1))
    x_sgt_industry_score = fields.Float(string="Industry Score", default=0.0, digits=(6, 1))
    x_sgt_interest_score = fields.Float(string="Interest Score", default=0.0, digits=(6, 1))
    x_sgt_activity_score = fields.Float(string="Activity Score", default=0.0, digits=(6, 1))
    x_sgt_interaction_score = fields.Float(string="Interaction Score", default=0.0, digits=(6, 1))
    x_sgt_last_score_update = fields.Datetime(string="Last Score Update", readonly=True)

    # Industry helper & History
    x_sgt_industry_id = fields.Many2one("res.partner.industry", string="Industry Classification")
    x_sgt_score_history_ids = fields.One2many(
        "sgt.lead.score.history",
        "lead_id",
        string="Score History",
        readonly=True,
    )

    # Interaction & Activity Metrics for rule matching & ML dataset export
    x_sgt_activity_count = fields.Integer(
        string="Total Activities",
        compute="_compute_interaction_metrics",
        store=True,
    )
    x_sgt_message_count = fields.Integer(
        string="Total Messages",
        compute="_compute_interaction_metrics",
        store=True,
    )
    x_sgt_meeting_count = fields.Integer(
        string="Total Meetings",
        compute="_compute_interaction_metrics",
        store=True,
    )
    x_sgt_phone_call_count = fields.Integer(
        string="Total Phone Calls",
        compute="_compute_interaction_metrics",
        store=True,
    )

    @api.depends("activity_ids", "message_ids")
    def _compute_interaction_metrics(self):
        """Compute activities, meetings, phone calls, and customer messages."""
        for lead in self:
            # 1. Activities: open + done activities recorded in mail.message
            open_activities = len(lead.activity_ids)
            done_messages = lead.message_ids.filtered(lambda m: bool(m.mail_activity_type_id))
            lead.x_sgt_activity_count = open_activities + len(done_messages)

            # 2. Messages: communications (emails / comments)
            comm_messages = lead.message_ids.filtered(lambda m: m.message_type in ("comment", "email"))
            lead.x_sgt_message_count = len(comm_messages)

            # 3. Meetings: calendar events linked to this opportunity or meeting activity types
            meeting_events = 0
            if "calendar.event" in self.env:
                try:
                    meeting_events = self.env["calendar.event"].search_count([
                        ("opportunity_id", "=", lead.id)
                    ])
                except Exception:
                    meeting_events = 0

            meeting_activities = len(lead.activity_ids.filtered(
                lambda a: "meet" in (a.activity_type_id.name or "").lower()
            ))
            lead.x_sgt_meeting_count = meeting_events + meeting_activities

            # 4. Phone Calls: activities or messages relating to call/phone
            call_activities = len(lead.activity_ids.filtered(
                lambda a: "call" in (a.activity_type_id.name or "").lower() or "phone" in (a.activity_type_id.name or "").lower()
            ))
            call_messages = len(lead.message_ids.filtered(
                lambda m: "call" in (m.mail_activity_type_id.name or "").lower() or "phone" in (m.mail_activity_type_id.name or "").lower()
            ))
            lead.x_sgt_phone_call_count = call_activities + call_messages

    def _sgt_get_effective_industry(self):
        """Extract industry name from lead custom industry, partner industry, or x_fb_industry."""
        self.ensure_one()
        if self.x_sgt_industry_id:
            return self.x_sgt_industry_id.name or ""
        if self.partner_id and self.partner_id.industry_id:
            return self.partner_id.industry_id.name or ""
        if getattr(self, "x_fb_industry", None):
            return self.x_fb_industry or ""
        return ""

    def _sgt_get_effective_country(self):
        """Extract country name or code from lead country_id, partner country_id, or x_country."""
        self.ensure_one()
        if self.country_id:
            return self.country_id.name or ""
        if self.partner_id and self.partner_id.country_id:
            return self.partner_id.country_id.name or ""
        if getattr(self, "x_country", None):
            return self.x_country or ""
        return ""

    def _sgt_compute_lead_score(self, reason=None):
        """
        Execute Score Calculation Engine for leads:
        - Evaluates Source, Country, Industry, Interest, Activity, Interaction rules.
        - Calculates individual component scores and total score.
        - Classifies into HOT, WARM, COLD based on configurable thresholds.
        - Creates an entry in sgt.lead.score.history if score/level changes.
        """
        if not self:
            return

        Rule = self.env["sgt.lead.scoring.rule"]
        active_rules = Rule.search([("active", "=", True)], order="sequence, id")

        # Thresholds
        params = self.env["ir.config_parameter"].sudo()
        cold_max = int(params.get_param("sgt_lead_scoring.cold_max_score", 39))
        warm_max = int(params.get_param("sgt_lead_scoring.warm_max_score", 69))
        hot_min = int(params.get_param("sgt_lead_scoring.hot_min_score", 70))

        # Categorize rules for fast processing
        source_rules = active_rules.filtered(lambda r: r.rule_type == "source")
        country_rules = active_rules.filtered(lambda r: r.rule_type == "country")
        industry_rules = active_rules.filtered(lambda r: r.rule_type == "industry")
        interest_rules = active_rules.filtered(lambda r: r.rule_type == "interest")
        activity_rules = active_rules.filtered(lambda r: r.rule_type == "activity")
        interaction_rules = active_rules.filtered(lambda r: r.rule_type == "interaction")

        for lead in self:
            # 1. Source score: evaluate matching source rules
            source_name = lead.source_id.name if lead.source_id else ""
            src_score = 0.0
            for r in source_rules:
                if r.evaluate(source_name):
                    src_score += r.score

            # 2. Country score
            country_name = lead._sgt_get_effective_country()
            cnt_score = 0.0
            for r in country_rules:
                if r.evaluate(country_name):
                    cnt_score += r.score

            # 3. Industry score
            industry_name = lead._sgt_get_effective_industry()
            ind_score = 0.0
            for r in industry_rules:
                if r.evaluate(industry_name):
                    ind_score += r.score

            # 4. Interest score
            interest_val = lead.x_sgt_interest_level or ""
            int_score = 0.0
            for r in interest_rules:
                if r.evaluate(interest_val):
                    int_score += r.score

            # 5. Activity score (bracketed: take best matching tier or sum)
            lead._compute_interaction_metrics()
            act_count = lead.x_sgt_activity_count
            act_score = 0.0
            matched_act_scores = []
            for r in activity_rules:
                if r.evaluate(act_count):
                    matched_act_scores.append(r.score)
            if matched_act_scores:
                # If rules are tiered brackets (e.g., >=5, >=3, >=1), select highest score
                act_score = max(matched_act_scores)

            # 6. Interaction score: evaluate meeting, email response, phone call
            interact_score = 0.0
            for r in interaction_rules:
                r_val = (r.value or "").lower()
                matched = False
                if "meeting" in r_val:
                    if lead.x_sgt_meeting_count > 0:
                        matched = True
                elif "email" in r_val:
                    if lead.x_sgt_message_count > 0:
                        matched = True
                elif "phone" in r_val or "call" in r_val:
                    if lead.x_sgt_phone_call_count > 0:
                        matched = True
                else:
                    total_interactions = lead.x_sgt_message_count + lead.x_sgt_meeting_count + lead.x_sgt_phone_call_count
                    if r.evaluate(total_interactions):
                        matched = True

                if matched:
                    interact_score += r.score

            # Calculate Total Score
            total_score = max(0.0, round(src_score + cnt_score + ind_score + int_score + act_score + interact_score, 1))

            # Determine Score Level
            if total_score >= hot_min:
                level = "hot"
            elif total_score > cold_max:
                level = "warm"
            else:
                level = "cold"

            old_score = lead.x_sgt_lead_score or 0.0
            old_level = lead.x_sgt_score_level or "cold"
            is_initial = not lead.x_sgt_last_score_update

            # Create history if score/level changed or on first calculation
            if is_initial or abs(total_score - old_score) > 0.01 or old_level != level:
                if not reason:
                    parts = []
                    if src_score:
                        parts.append(f"Source(+{src_score:g})")
                    if cnt_score:
                        parts.append(f"Country(+{cnt_score:g})")
                    if ind_score:
                        parts.append(f"Industry(+{ind_score:g})")
                    if int_score:
                        parts.append(f"Interest(+{int_score:g})")
                    if act_score:
                        parts.append(f"Activity(+{act_score:g})")
                    if interact_score:
                        parts.append(f"Interaction(+{interact_score:g})")
                    breakdown_str = ", ".join(parts) if parts else "No rules matched (0 pts)"
                    hist_reason = f"Recalculated: {breakdown_str}"
                else:
                    hist_reason = reason

                self.env["sgt.lead.score.history"].create({
                    "lead_id": lead.id,
                    "old_score": old_score,
                    "new_score": total_score,
                    "old_level": old_level,
                    "new_level": level,
                    "change_reason": hist_reason,
                    "changed_at": fields.Datetime.now(),
                    "changed_by": self.env.uid,
                })

            lead.with_context(skip_sgt_scoring=True).write({
                "x_sgt_source_score": src_score,
                "x_sgt_country_score": cnt_score,
                "x_sgt_industry_score": ind_score,
                "x_sgt_interest_score": int_score,
                "x_sgt_activity_score": act_score,
                "x_sgt_interaction_score": interact_score,
                "x_sgt_lead_score": total_score,
                "x_sgt_score_level": level,
                "x_sgt_last_score_update": fields.Datetime.now(),
            })

    # ORM Triggers for Automatic Recalculation
    @api.model_create_multi
    def create(self, vals_list):
        leads = super().create(vals_list)
        if not self.env.context.get("skip_sgt_scoring"):
            for lead in leads:
                try:
                    lead._sgt_compute_lead_score(reason="Initial calculation on lead creation")
                except Exception as e:
                    _logger.warning("Error in SGT Lead scoring on create: %s", e)
        return leads

    def write(self, vals):
        scoring_triggers = {
            "source_id", "country_id", "x_country", "partner_id",
            "x_sgt_industry_id", "x_fb_industry", "x_sgt_interest_level"
        }
        res = super().write(vals)
        if not self.env.context.get("skip_sgt_scoring") and any(k in vals for k in scoring_triggers):
            changed_keys = [k for k in scoring_triggers if k in vals]
            for lead in self:
                try:
                    lead._sgt_compute_lead_score(reason=f"Updated field(s): {', '.join(changed_keys)}")
                except Exception as e:
                    _logger.warning("Error in SGT Lead scoring on write: %s", e)
        return res

    # Manual Recalculation Action
    def action_sgt_recalculate_score(self):
        """Action button on Lead form to manually recompute score."""
        self.ensure_one()
        self._sgt_compute_lead_score(reason="Manual recalculation by user")
        level_label = dict(self._fields["x_sgt_score_level"].selection).get(self.x_sgt_score_level, "Cold")
        return {
            "type": "ir.actions.client",
            "tag": "display_notification",
            "params": {
                "title": _("Score Recalculated"),
                "message": _("Lead score is now %s points (%s).") % (self.x_sgt_lead_score, level_label),
                "type": "success",
                "sticky": False,
            },
        }

    def action_sgt_compute_lead_score(self):
        """Public multi-record recompute method for RPC and server actions."""
        return self._sgt_compute_lead_score(reason="Batch recalculation")

    # Dashboard Data Provider RPC
    @api.model
    def get_lead_scoring_dashboard_data(self, filters=None):
        """
        RPC API for the OWL Lead Scoring Dashboard.
        Computes KPIs, distribution buckets, breakdowns by Source, Country, Industry,
        and provides dynamic filter options.
        """
        filters = filters or {}
        domain = [("type", "in", ["lead", "opportunity"])]

        # Apply filters
        if filters.get("salesperson_id") and filters["salesperson_id"] != "all":
            try:
                domain.append(("user_id", "=", int(filters["salesperson_id"])))
            except (ValueError, TypeError):
                pass

        if filters.get("score_level") and filters["score_level"] != "all":
            domain.append(("x_sgt_score_level", "=", filters["score_level"]))

        if filters.get("source_id") and filters["source_id"] != "all":
            try:
                domain.append(("source_id", "=", int(filters["source_id"])))
            except (ValueError, TypeError):
                pass

        if filters.get("date_filter"):
            df = filters["date_filter"]
            today = fields.Date.today()
            if df == "today":
                domain.append(("create_date", ">=", fields.Datetime.to_string(today)))
            elif df == "this_month":
                start_month = today.replace(day=1)
                domain.append(("create_date", ">=", fields.Datetime.to_string(start_month)))
            elif df == "this_year":
                start_year = today.replace(month=1, day=1)
                domain.append(("create_date", ">=", fields.Datetime.to_string(start_year)))

        leads = self.search(domain)
        total_leads = len(leads)

        # 1. KPI Aggregations
        hot_leads = leads.filtered(lambda l: l.x_sgt_score_level == "hot")
        warm_leads = leads.filtered(lambda l: l.x_sgt_score_level == "warm")
        cold_leads = leads.filtered(lambda l: l.x_sgt_score_level == "cold")

        hot_count = len(hot_leads)
        warm_count = len(warm_leads)
        cold_count = len(cold_leads)

        total_score_sum = sum(l.x_sgt_lead_score for l in leads)
        avg_score = round(total_score_sum / total_leads, 1) if total_leads > 0 else 0.0
        max_score = max((l.x_sgt_lead_score for l in leads), default=0.0)

        # 2. Score Distribution (Buckets: 0-19, 20-39, 40-59, 60-79, 80-100+)
        b_0_19 = len(leads.filtered(lambda l: l.x_sgt_lead_score < 20))
        b_20_39 = len(leads.filtered(lambda l: 20 <= l.x_sgt_lead_score < 40))
        b_40_59 = len(leads.filtered(lambda l: 40 <= l.x_sgt_lead_score < 60))
        b_60_79 = len(leads.filtered(lambda l: 60 <= l.x_sgt_lead_score < 80))
        b_80_plus = len(leads.filtered(lambda l: l.x_sgt_lead_score >= 80))

        # 3. Breakdown by Source
        source_data = {}
        for lead in leads:
            s_name = lead.source_id.name if lead.source_id else "Direct / Unspecified"
            if s_name not in source_data:
                source_data[s_name] = {"count": 0, "total_score": 0.0}
            source_data[s_name]["count"] += 1
            source_data[s_name]["total_score"] += lead.x_sgt_lead_score

        top_sources = sorted(
            [{"name": k, "count": v["count"], "avg_score": round(v["total_score"] / v["count"], 1)}
             for k, v in source_data.items()],
            key=lambda x: x["count"],
            reverse=True
        )[:6]

        # 4. Breakdown by Country
        country_data = {}
        for lead in leads:
            c_name = lead._sgt_get_effective_country() or "Unknown Country"
            if c_name not in country_data:
                country_data[c_name] = {"count": 0, "total_score": 0.0}
            country_data[c_name]["count"] += 1
            country_data[c_name]["total_score"] += lead.x_sgt_lead_score

        top_countries = sorted(
            [{"name": k, "count": v["count"], "avg_score": round(v["total_score"] / v["count"], 1)}
             for k, v in country_data.items()],
            key=lambda x: x["count"],
            reverse=True
        )[:6]

        # 5. Breakdown by Industry
        industry_data = {}
        for lead in leads:
            i_name = lead._sgt_get_effective_industry() or "Unassigned Industry"
            if i_name not in industry_data:
                industry_data[i_name] = {"count": 0, "total_score": 0.0}
            industry_data[i_name]["count"] += 1
            industry_data[i_name]["total_score"] += lead.x_sgt_lead_score

        top_industries = sorted(
            [{"name": k, "count": v["count"], "avg_score": round(v["total_score"] / v["count"], 1)}
             for k, v in industry_data.items()],
            key=lambda x: x["count"],
            reverse=True
        )[:6]

        # 6. Filter Options
        salespeople = self.env["res.users"].search_read(
            [("share", "=", False)],
            ["id", "name"],
            order="name",
        )
        sources = self.env["utm.source"].search_read([], ["id", "name"], order="name")

        return {
            "kpi": {
                "total_leads": total_leads,
                "hot_count": hot_count,
                "hot_pct": round(hot_count / total_leads * 100, 1) if total_leads else 0.0,
                "warm_count": warm_count,
                "warm_pct": round(warm_count / total_leads * 100, 1) if total_leads else 0.0,
                "cold_count": cold_count,
                "cold_pct": round(cold_count / total_leads * 100, 1) if total_leads else 0.0,
                "avg_score": avg_score,
                "max_score": max_score,
            },
            "distribution": {
                "labels": ["0–19", "20–39", "40–59", "60–79", "80+"],
                "counts": [b_0_19, b_20_39, b_40_59, b_60_79, b_80_plus],
            },
            "levels": {
                "labels": ["🔥 HOT (70+)", "⚡ WARM (40–69)", "❄️ COLD (0–39)"],
                "counts": [hot_count, warm_count, cold_count],
                "colors": ["#ef4444", "#f59e0b", "#3b82f6"],
            },
            "by_source": {
                "labels": [s["name"] for s in top_sources],
                "avg_scores": [s["avg_score"] for s in top_sources],
                "counts": [s["count"] for s in top_sources],
            },
            "by_country": {
                "labels": [c["name"] for c in top_countries],
                "avg_scores": [c["avg_score"] for c in top_countries],
                "counts": [c["count"] for c in top_countries],
            },
            "by_industry": {
                "labels": [i["name"] for i in top_industries],
                "avg_scores": [i["avg_score"] for i in top_industries],
                "counts": [i["count"] for i in top_industries],
            },
            "filters": {
                "salespeople": salespeople,
                "sources": sources,
            },
        }


class MailActivity(models.Model):
    _inherit = "mail.activity"

    def _sgt_safe_recompute_lead(self, reason):
        for act in self:
            if act.res_model == "crm.lead" and act.res_id:
                lead = self.env["crm.lead"].browse(act.res_id)
                if lead.exists():
                    try:
                        lead.with_context(skip_sgt_scoring=False)._sgt_compute_lead_score(reason=reason)
                    except Exception as e:
                        _logger.debug("SGT lead score activity hook notice: %s", e)

    @api.model_create_multi
    def create(self, vals_list):
        records = super().create(vals_list)
        records._sgt_safe_recompute_lead("Activity created / scheduled")
        return records

    def unlink(self):
        self._sgt_safe_recompute_lead("Activity cancelled / removed")
        return super().unlink()

    def action_done(self):
        res = super().action_done()
        self._sgt_safe_recompute_lead("Activity marked as done")
        return res

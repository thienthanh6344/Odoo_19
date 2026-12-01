# -*- coding: utf-8 -*-
from datetime import datetime, date
import logging
from odoo import api, fields, models, _
from odoo.tools.sql import SQL

_logger = logging.getLogger(__name__)


class CrmAnalyticsDashboard(models.AbstractModel):
    _name = "crm.analytics.dashboard"
    _description = "CRM Sales Analytics Dashboard Service"

    @api.model
    def get_filter_options(self):
        """
        Retrieve available filter options from real CRM data in Odoo.
        """
        Lead = self.env["crm.lead"].with_context(active_test=False)

        # 1. Salespersons (Internal Users who have leads or are salespersons)
        salesperson_ids = Lead.search([]).mapped("user_id").ids
        users = self.env["res.users"].browse(salesperson_ids).filtered(lambda u: not u.share)
        if not users:
            # Fallback to internal users in sales groups
            users = self.env["res.users"].search([("share", "=", False)], limit=20)
        salespersons = [{"id": u.id, "name": u.name} for u in sorted(users, key=lambda u: u.name or "")]

        # 2. Events (from sgt_event and x_event)
        self.env.cr.execute("""
            SELECT DISTINCT TRIM(sgt_event) 
            FROM crm_lead 
            WHERE sgt_event IS NOT NULL AND TRIM(sgt_event) != ''
            UNION
            SELECT DISTINCT TRIM(x_event) 
            FROM crm_lead 
            WHERE x_event IS NOT NULL AND TRIM(x_event) != ''
            ORDER BY 1 ASC
        """)
        events = [r[0] for r in self.env.cr.fetchall() if r[0]]

        # 3. Countries (Countries present in CRM leads)
        country_ids = Lead.search([]).mapped("country_id").ids
        countries_records = self.env["res.country"].browse(country_ids)
        if not countries_records:
            countries_records = self.env["res.country"].search([("code", "in", ["VN", "JP", "KR", "SG", "CN", "US"])])
        countries = [{"id": c.id, "name": c.name} for c in sorted(countries_records, key=lambda c: c.name or "")]

        # 4. Sources (utm.source)
        sources_records = self.env["utm.source"].search([])
        sources = [{"id": s.id, "name": s.name} for s in sorted(sources_records, key=lambda s: s.name or "")]

        # 5. Stages (crm.stage)
        stages_records = self.env["crm.stage"].search([], order="sequence asc, id asc")
        stages = [{"id": st.id, "name": st.name, "is_won": st.is_won} for st in stages_records]

        # 6. Current Date Context
        today = date.today()
        first_day_of_month = today.replace(day=1)

        return {
            "salespersons": salespersons,
            "events": events,
            "countries": countries,
            "sources": sources,
            "stages": stages,
            "default_date_from": first_day_of_month.strftime("%Y-%m-%d"),
            "default_date_to": today.strftime("%Y-%m-%d"),
        }

    @api.model
    def get_dashboard_data(self, filters=None):
        """
        Main calculation engine for CRM Sales Dashboard.
        Input: dict of filters {date_from, date_to, salesperson_id, event, country_id, source_id}
        Output: dict with kpis, daily, stages, salespersons, events, sources, countries, summary
        """
        filters = filters or {}
        date_from_str = filters.get("date_from") or ""
        date_to_str = filters.get("date_to") or ""
        salesperson_id = filters.get("salesperson_id")
        event = filters.get("event")
        country_id = filters.get("country_id")
        source_id = filters.get("source_id")

        # 1. Date Validation
        if date_from_str and date_to_str:
            try:
                d_from = datetime.strptime(date_from_str, "%Y-%m-%d").date()
                d_to = datetime.strptime(date_to_str, "%Y-%m-%d").date()
                if d_from > d_to:
                    return {
                        "error": _("Ngày bắt đầu không được lớn hơn ngày kết thúc."),
                        "warning": _("Ngày bắt đầu không được lớn hơn ngày kết thúc."),
                        "kpis": {
                            "total_leads": 0,
                            "total_deals": 0,
                            "won": 0,
                            "lost": 0,
                            "conversion_rate": 0.0,
                            "revenue": 0.0,
                            "revenue_formatted": "0 ₫",
                            "avg_deal_value": 0.0,
                            "avg_deal_value_formatted": "0 ₫",
                        },
                        "daily": [],
                        "stages": [],
                        "salespersons": [],
                        "events": [],
                        "sources": [],
                        "countries": [],
                        "summary": [],
                    }
            except ValueError:
                pass

        # 2. Build Search Domain respecting user access rights
        domain = []
        if date_from_str:
            domain.append(("create_date", ">=", f"{date_from_str} 00:00:00"))
        if date_to_str:
            domain.append(("create_date", "<=", f"{date_to_str} 23:59:59"))
        if salesperson_id and salesperson_id != "all":
            try:
                domain.append(("user_id", "=", int(salesperson_id)))
            except (ValueError, TypeError):
                pass
        if event and event != "all":
            # Match sgt_event or x_event
            domain.append("|")
            domain.append(("sgt_event", "=", event))
            domain.append(("x_event", "=", event))
        if country_id and country_id != "all":
            try:
                domain.append(("country_id", "=", int(country_id)))
            except (ValueError, TypeError):
                pass
        if source_id and source_id != "all":
            try:
                domain.append(("source_id", "=", int(source_id)))
            except (ValueError, TypeError):
                pass

        # Use active_test=False so lost/archived records are included
        Lead = self.env["crm.lead"].with_context(active_test=False)

        # 3. Base Query and Accessible Subquery
        query = Lead._search(domain)

        # 4. KPI Calculations
        # Total Leads: COUNT where type = 'lead'
        leads_domain = domain + [("type", "=", "lead")]
        total_leads = Lead.search_count(leads_domain)

        # Total Deals: COUNT where type = 'opportunity'
        deals_domain = domain + [("type", "=", "opportunity")]
        total_deals = Lead.search_count(deals_domain)

        # Won Deals: Deals marked won
        won_domain = deals_domain + [
            "|",
            ("won_status", "=", "won"),
            ("stage_id.is_won", "=", True),
        ]
        won_deals = Lead.search_count(won_domain)

        # Lost Deals: Deals marked lost
        lost_domain = deals_domain + [
            "|",
            ("won_status", "=", "lost"),
            "&",
            ("active", "=", False),
            ("probability", "=", 0),
        ]
        lost_deals = Lead.search_count(lost_domain)

        # Conversion Rate = Won / Total Leads * 100
        conversion_rate = round((won_deals / total_leads * 100), 1) if total_leads > 0 else 0.0

        # Revenue = Sum of expected_revenue on Won deals
        won_groups = Lead._read_group(won_domain, aggregates=["expected_revenue:sum"])
        revenue = won_groups[0][0] if won_groups and won_groups[0][0] else 0.0
        revenue = round(revenue, 2)

        # Avg Deal Value = Revenue / Won
        avg_deal_value = round((revenue / won_deals), 2) if won_deals > 0 else 0.0

        # Currency formatting helper
        currency = self.env.company.currency_id

        def format_vnd_short(val):
            if not val:
                return "0 ₫"
            if abs(val) >= 1_000_000_000:
                return f"{val / 1_000_000_000:.2f} tỷ"
            elif abs(val) >= 1_000_000:
                return f"{val / 1_000_000:.1f} triệu"
            return f"{val:,.0f} ₫"

        kpis = {
            "total_leads": total_leads,
            "total_deals": total_deals,
            "won": won_deals,
            "lost": lost_deals,
            "conversion_rate": conversion_rate,
            "revenue": revenue,
            "revenue_formatted": format_vnd_short(revenue),
            "revenue_full": f"{revenue:,.0f} ₫",
            "avg_deal_value": avg_deal_value,
            "avg_deal_value_formatted": format_vnd_short(avg_deal_value),
            "avg_deal_value_full": f"{avg_deal_value:,.0f} ₫",
        }

        # If no records exist in the filtered range
        if total_leads == 0 and total_deals == 0:
            return {
                "kpis": kpis,
                "daily": [],
                "stages": [],
                "salespersons": [],
                "events": [],
                "sources": [],
                "countries": [],
                "summary": [],
                "is_empty": True,
            }

        # 5. Daily Aggregation (CRM Performance Over Time)
        sql_daily = SQL("""
            SELECT 
                DATE(l.create_date) AS day_val,
                COUNT(CASE WHEN l.type = 'lead' THEN 1 END) AS leads,
                COUNT(CASE WHEN l.type = 'opportunity' THEN 1 END) AS deals,
                COUNT(CASE WHEN l.won_status = 'won' OR st.is_won = TRUE THEN 1 END) AS won,
                COALESCE(SUM(CASE WHEN l.won_status = 'won' OR st.is_won = TRUE THEN l.expected_revenue ELSE 0 END), 0) AS revenue
            FROM crm_lead l
            LEFT JOIN crm_stage st ON l.stage_id = st.id
            WHERE l.id IN (%s)
            GROUP BY DATE(l.create_date)
            ORDER BY day_val ASC
        """, query.subselect())
        self.env.cr.execute(sql_daily)
        daily_rows = self.env.cr.fetchall()

        daily_data = []
        for r in daily_rows:
            d_val = r[0]
            d_str = d_val.strftime("%Y-%m-%d") if isinstance(d_val, (date, datetime)) else str(d_val)
            d_fmt = d_val.strftime("%d/%m") if isinstance(d_val, (date, datetime)) else str(d_val)
            rev_val = float(r[4] or 0.0)
            daily_data.append({
                "date": d_str,
                "date_formatted": d_fmt,
                "leads": int(r[1] or 0),
                "deals": int(r[2] or 0),
                "won": int(r[3] or 0),
                "revenue": rev_val,
                "revenue_formatted": format_vnd_short(rev_val),
            })

        # 6. Deals by Stage
        sql_stage = SQL("""
            SELECT 
                COALESCE(st.id, 0) AS stage_id,
                COALESCE(st.name->>'vi_VN', st.name->>'en_US', st.name->>'fr_FR', 'Chưa phân loại') AS stage_name,
                st.sequence AS seq,
                COALESCE(st.is_won, FALSE) AS is_won,
                COUNT(l.id) AS count,
                COALESCE(SUM(l.expected_revenue), 0) AS revenue
            FROM crm_lead l
            LEFT JOIN crm_stage st ON l.stage_id = st.id
            WHERE l.id IN (%s) AND l.type = 'opportunity'
            GROUP BY st.id, st.name, st.sequence, st.is_won
            ORDER BY seq ASC NULLS LAST, count DESC
        """, query.subselect())
        self.env.cr.execute(sql_stage)
        stage_rows = self.env.cr.fetchall()

        stage_data = []
        for r in stage_rows:
            stage_rev = float(r[5] or 0.0)
            stage_data.append({
                "id": r[0],
                "name": r[1] or _("Chưa phân loại"),
                "sequence": r[2] or 999,
                "is_won": bool(r[3]),
                "count": int(r[4] or 0),
                "revenue": stage_rev,
                "revenue_formatted": format_vnd_short(stage_rev),
            })

        # 7. Sales Performance by Salesperson
        sql_user = SQL("""
            SELECT 
                COALESCE(ru.id, 0) AS user_id,
                COALESCE(u.name, 'Chưa gán') AS user_name,
                COUNT(CASE WHEN l.type = 'lead' THEN 1 END) AS leads,
                COUNT(CASE WHEN l.type = 'opportunity' THEN 1 END) AS deals,
                COUNT(CASE WHEN l.won_status = 'won' OR st.is_won = TRUE THEN 1 END) AS won,
                COALESCE(SUM(CASE WHEN l.won_status = 'won' OR st.is_won = TRUE THEN l.expected_revenue ELSE 0 END), 0) AS revenue
            FROM crm_lead l
            LEFT JOIN res_users ru ON l.user_id = ru.id
            LEFT JOIN res_partner u ON ru.partner_id = u.id
            LEFT JOIN crm_stage st ON l.stage_id = st.id
            WHERE l.id IN (%s)
            GROUP BY ru.id, u.name
            ORDER BY deals DESC, leads DESC
        """, query.subselect())
        self.env.cr.execute(sql_user)
        user_rows = self.env.cr.fetchall()

        salesperson_data = []
        for r in user_rows:
            u_rev = float(r[5] or 0.0)
            salesperson_data.append({
                "id": r[0],
                "name": r[1] or _("Chưa gán"),
                "leads": int(r[2] or 0),
                "deals": int(r[3] or 0),
                "won": int(r[4] or 0),
                "revenue": u_rev,
                "revenue_formatted": format_vnd_short(u_rev),
            })

        # 8. CRM by Event
        sql_event = SQL("""
            SELECT 
                COALESCE(NULLIF(TRIM(l.sgt_event), ''), NULLIF(TRIM(l.x_event), ''), 'Không có') AS event_name,
                COUNT(CASE WHEN l.type = 'lead' THEN 1 END) AS leads,
                COUNT(CASE WHEN l.type = 'opportunity' THEN 1 END) AS deals,
                COUNT(CASE WHEN l.won_status = 'won' OR st.is_won = TRUE THEN 1 END) AS won,
                COALESCE(SUM(CASE WHEN l.won_status = 'won' OR st.is_won = TRUE THEN l.expected_revenue ELSE 0 END), 0) AS revenue
            FROM crm_lead l
            LEFT JOIN crm_stage st ON l.stage_id = st.id
            WHERE l.id IN (%s)
            GROUP BY COALESCE(NULLIF(TRIM(l.sgt_event), ''), NULLIF(TRIM(l.x_event), ''), 'Không có')
            ORDER BY deals DESC, leads DESC
        """, query.subselect())
        self.env.cr.execute(sql_event)
        event_rows = self.env.cr.fetchall()

        event_data = []
        for r in event_rows:
            e_rev = float(r[4] or 0.0)
            event_data.append({
                "name": r[0],
                "leads": int(r[1] or 0),
                "deals": int(r[2] or 0),
                "won": int(r[3] or 0),
                "revenue": e_rev,
                "revenue_formatted": format_vnd_short(e_rev),
            })

        # 9. Leads by Source
        sql_source = SQL("""
            SELECT 
                COALESCE(s.id, 0) AS source_id,
                COALESCE(s.name, 'Trực tiếp / Không rõ') AS source_name,
                COUNT(CASE WHEN l.type = 'lead' THEN 1 END) AS leads,
                COUNT(CASE WHEN l.type = 'opportunity' THEN 1 END) AS deals,
                COUNT(CASE WHEN l.won_status = 'won' OR st.is_won = TRUE THEN 1 END) AS won,
                COALESCE(SUM(CASE WHEN l.won_status = 'won' OR st.is_won = TRUE THEN l.expected_revenue ELSE 0 END), 0) AS revenue
            FROM crm_lead l
            LEFT JOIN utm_source s ON l.source_id = s.id
            LEFT JOIN crm_stage st ON l.stage_id = st.id
            WHERE l.id IN (%s)
            GROUP BY s.id, s.name
            ORDER BY leads DESC, deals DESC
        """, query.subselect())
        self.env.cr.execute(sql_source)
        source_rows = self.env.cr.fetchall()

        source_data = []
        for r in source_rows:
            s_rev = float(r[5] or 0.0)
            source_data.append({
                "id": r[0],
                "name": r[1] or _("Trực tiếp"),
                "leads": int(r[2] or 0),
                "deals": int(r[3] or 0),
                "won": int(r[4] or 0),
                "revenue": s_rev,
                "revenue_formatted": format_vnd_short(s_rev),
            })

        # 10. Country Analysis
        sql_country = SQL("""
            SELECT 
                COALESCE(c.id, 0) AS country_id,
                COALESCE(c.name->>'vi_VN', c.name->>'en_US', NULLIF(l.x_country, ''), 'Chưa rõ') AS country_name,
                COUNT(CASE WHEN l.type = 'lead' THEN 1 END) AS leads,
                COUNT(CASE WHEN l.type = 'opportunity' THEN 1 END) AS deals,
                COUNT(CASE WHEN l.won_status = 'won' OR st.is_won = TRUE THEN 1 END) AS won,
                COALESCE(SUM(CASE WHEN l.won_status = 'won' OR st.is_won = TRUE THEN l.expected_revenue ELSE 0 END), 0) AS revenue
            FROM crm_lead l
            LEFT JOIN res_country c ON l.country_id = c.id
            LEFT JOIN crm_stage st ON l.stage_id = st.id
            WHERE l.id IN (%s)
            GROUP BY c.id, c.name, NULLIF(l.x_country, '')
            ORDER BY deals DESC, leads DESC
        """, query.subselect())
        self.env.cr.execute(sql_country)
        country_rows = self.env.cr.fetchall()

        country_data = []
        for r in country_rows:
            c_rev = float(r[5] or 0.0)
            country_data.append({
                "id": r[0],
                "name": r[1] or _("Chưa rõ"),
                "leads": int(r[2] or 0),
                "deals": int(r[3] or 0),
                "won": int(r[4] or 0),
                "revenue": c_rev,
                "revenue_formatted": format_vnd_short(c_rev),
            })

        # 11. CRM Sales Summary Table
        sql_summary = SQL("""
            SELECT 
                DATE(l.create_date) AS date,
                COALESCE(u.name, 'Chưa gán') AS salesperson,
                COALESCE(NULLIF(TRIM(l.sgt_event), ''), NULLIF(TRIM(l.x_event), ''), 'Không có') AS event,
                COALESCE(c.name->>'vi_VN', c.name->>'en_US', NULLIF(l.x_country, ''), 'Chưa rõ') AS country,
                COALESCE(s.name, 'Trực tiếp') AS source,
                COALESCE(st.name->>'vi_VN', st.name->>'en_US', 'Chưa phân loại') AS stage,
                COUNT(CASE WHEN l.type = 'lead' THEN 1 END) AS leads,
                COUNT(CASE WHEN l.type = 'opportunity' THEN 1 END) AS deals,
                COUNT(CASE WHEN l.won_status = 'won' OR st.is_won = TRUE THEN 1 END) AS won,
                COUNT(CASE WHEN l.won_status = 'lost' OR (l.active = FALSE AND l.probability = 0) THEN 1 END) AS lost,
                COALESCE(SUM(CASE WHEN l.won_status = 'won' OR st.is_won = TRUE THEN l.expected_revenue ELSE 0 END), 0) AS revenue
            FROM crm_lead l
            LEFT JOIN res_users ru ON l.user_id = ru.id
            LEFT JOIN res_partner u ON ru.partner_id = u.id
            LEFT JOIN res_country c ON l.country_id = c.id
            LEFT JOIN utm_source s ON l.source_id = s.id
            LEFT JOIN crm_stage st ON l.stage_id = st.id
            WHERE l.id IN (%s)
            GROUP BY DATE(l.create_date), u.name, 
                     COALESCE(NULLIF(TRIM(l.sgt_event), ''), NULLIF(TRIM(l.x_event), ''), 'Không có'), 
                     COALESCE(c.name->>'vi_VN', c.name->>'en_US', NULLIF(l.x_country, ''), 'Chưa rõ'), 
                     s.name, 
                     COALESCE(st.name->>'vi_VN', st.name->>'en_US', 'Chưa phân loại')
            ORDER BY date DESC, revenue DESC
        """, query.subselect())
        self.env.cr.execute(sql_summary)
        summary_rows = self.env.cr.fetchall()

        summary_data = []
        for r in summary_rows:
            d_val = r[0]
            d_str = d_val.strftime("%d/%m/%Y") if isinstance(d_val, (date, datetime)) else str(d_val)
            row_rev = float(r[10] or 0.0)
            summary_data.append({
                "date": d_str,
                "salesperson": r[1] or _("Chưa gán"),
                "event": r[2] or _("Không có"),
                "country": r[3] or _("Chưa rõ"),
                "source": r[4] or _("Trực tiếp"),
                "stage": r[5] or _("Chưa phân loại"),
                "leads": int(r[6] or 0),
                "deals": int(r[7] or 0),
                "won": int(r[8] or 0),
                "lost": int(r[9] or 0),
                "revenue": row_rev,
                "revenue_formatted": format_vnd_short(row_rev),
            })

        return {
            "kpis": kpis,
            "daily": daily_data,
            "stages": stage_data,
            "salespersons": salesperson_data,
            "events": event_data,
            "sources": source_data,
            "countries": country_data,
            "summary": summary_data,
            "is_empty": False,
        }

    @api.model
    def generate_demo_data(self):
        """
        Populate rich, realistic demo CRM leads and opportunities matching requirements:
        - Dates: 2026-10-01 to 2026-10-14 and late September 2026
        - Sources: Facebook, HubSpot, Website, TikTok, Google, LinkedIn
        - Events: ARGO, GEAREA, YINGBO, Vietnam Expo 2026, AI Summit 2026
        - Countries: Vietnam, Japan, South Korea, Singapore, China
        - Salespersons: Nguyễn Văn A, Trần Thị B, Lê Văn C, Administrator
        - Stages: New, Qualified, Proposition, Won, Lost
        """
        import random

        Lead = self.env["crm.lead"].with_context(
            active_test=False,
            no_hubspot_sync=True,
            no_hubspot_deal_sync=True,
            skip_deal_sync=True,
            tracking_disable=True,
            mail_create_nosubscribe=True,
        )
        existing = Lead.search_count([("name", "=like", "DEMO-%")])
        if existing >= 50:
            _logger.info("Demo CRM analytics data already exists (%s records), skipping.", existing)
            return

        _logger.info("Generating realistic CRM demo records for CRM Analytics Dashboard...")

        # 1. Ensure Salespersons exist
        sales_users = []
        user_names = [
            ("Nguyễn Văn A", "sales_a@saigontrade.vn"),
            ("Trần Thị B", "sales_b@saigontrade.vn"),
            ("Lê Văn C", "sales_c@saigontrade.vn"),
        ]
        admin_user = self.env["res.users"].search([("login", "=", "tranthien442005@gmail.com")], limit=1)
        if not admin_user:
            admin_user = self.env.ref("base.user_admin", raise_if_not_found=False)
        if admin_user:
            sales_users.append(admin_user)

        group_user = self.env.ref("base.group_user", raise_if_not_found=False)
        group_salesman = self.env.ref("sales_team.group_sale_salesman", raise_if_not_found=False)

        for name, login in user_names:
            u = self.env["res.users"].search([("login", "=", login)], limit=1)
            if not u:
                groups = []
                if group_user:
                    groups.append((4, group_user.id))
                if group_salesman:
                    groups.append((4, group_salesman.id))
                u = self.env["res.users"].create({
                    "name": name,
                    "login": login,
                    "email": login,
                    "group_ids": groups,
                })
            sales_users.append(u)

        # 2. Ensure UTM Sources exist
        source_names = ["Facebook", "HubSpot", "Website", "TikTok", "Google", "LinkedIn"]
        sources = []
        for sname in source_names:
            s = self.env["utm.source"].search([("name", "=ilike", sname)], limit=1)
            if not s:
                s = self.env["utm.source"].create({"name": sname})
            sources.append(s)

        # 3. Ensure Countries
        country_codes = ["VN", "JP", "KR", "SG", "CN"]
        countries = self.env["res.country"].search([("code", "in", country_codes)])
        if not countries:
            countries = self.env["res.country"].search([], limit=5)

        # 4. Events
        events = ["ARGO", "GEAREA", "YINGBO", "Vietnam Expo 2026", "AI Summit 2026"]

        # 5. Stages
        stages = self.env["crm.stage"].search([], order="sequence asc, id asc")
        stage_new = stages.filtered(lambda s: not s.is_won)[:1] or stages[:1]
        stage_qualified = stages.filtered(lambda s: not s.is_won and s.id != stage_new.id)[:1] or stage_new
        stage_prop = stages.filtered(lambda s: not s.is_won and s.id not in (stage_new.id, stage_qualified.id))[:1] or stage_qualified
        stage_won = stages.filtered(lambda s: s.is_won)[:1] or stages[-1:]

        # 6. Generate Records across dates 2026-10-01 to 2026-10-14
        rng = random.Random(42)
        created_count = 0

        # A. Create 80 Leads (type='lead')
        for i in range(1, 81):
            day = rng.randint(1, 14)
            hour = rng.randint(8, 17)
            minute = rng.randint(0, 59)
            dt = datetime(2026, 10, day, hour, minute)
            sp = rng.choice(sales_users)
            src = rng.choice(sources)
            cntry = rng.choice(countries)
            ev = rng.choice(events)

            lead = Lead.create({
                "name": f"DEMO-LEAD-{i:03d}: Khách hàng tiềm năng {src.name} #{i}",
                "type": "lead",
                "user_id": sp.id,
                "source_id": src.id,
                "country_id": cntry.id,
                "sgt_event": ev,
                "contact_name": f"Liên hệ DEMO {i}",
                "email_from": f"lead_{i}@example.com",
                "phone": f"090{rng.randint(1000000, 9999999)}",
                "stage_id": stage_new.id,
                "won_status": "pending",
                "probability": rng.choice([10, 20, 30, 40]),
                "expected_revenue": 0.0,
            })
            self.env.cr.execute("UPDATE crm_lead SET create_date = %s WHERE id = %s", (dt, lead.id))
            created_count += 1

        # B. Create 50 Deals (type='opportunity')
        deal_configs = []
        for _ in range(20):
            deal_configs.append("won")
        for _ in range(8):
            deal_configs.append("lost")
        for _ in range(22):
            deal_configs.append("open")
        rng.shuffle(deal_configs)

        for i, status in enumerate(deal_configs, start=1):
            day = rng.randint(1, 14)
            hour = rng.randint(8, 17)
            minute = rng.randint(0, 59)
            dt = datetime(2026, 10, day, hour, minute)
            sp = rng.choice(sales_users)
            src = rng.choice(sources)
            cntry = rng.choice(countries)
            ev = rng.choice(events)

            rev = rng.choice([
                35_000_000, 48_000_000, 65_000_000, 80_000_000, 
                120_000_000, 150_000_000, 220_000_000, 350_000_000
            ])

            vals = {
                "name": f"DEMO-DEAL-{i:03d}: Dự án {ev} - {cntry.name}",
                "type": "opportunity",
                "user_id": sp.id,
                "source_id": src.id,
                "country_id": cntry.id,
                "sgt_event": ev,
                "contact_name": f"Đối tác Cơ hội {i}",
                "expected_revenue": rev,
            }

            if status == "won":
                vals.update({
                    "stage_id": stage_won.id,
                    "won_status": "won",
                    "probability": 100.0,
                    "active": True,
                    "date_closed": dt,
                })
            elif status == "lost":
                vals.update({
                    "stage_id": stage_new.id,
                    "won_status": "lost",
                    "probability": 0.0,
                    "active": False,
                })
            else:
                st = rng.choice([stage_new, stage_qualified, stage_prop])
                vals.update({
                    "stage_id": st.id,
                    "won_status": "pending",
                    "probability": rng.choice([30.0, 50.0, 70.0]),
                    "active": True,
                })

            deal = Lead.create(vals)
            self.env.cr.execute("UPDATE crm_lead SET create_date = %s WHERE id = %s", (dt, deal.id))
            created_count += 1

        _logger.info("Successfully created %s demo CRM records.", created_count)


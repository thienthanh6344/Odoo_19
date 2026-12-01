# -*- coding: utf-8 -*-
from odoo import api, fields, models, tools


class SgtLeadSourceReport(models.Model):
    _name = "sgt.lead.source.report"
    _description = "Lead Source Analysis Report"
    _auto = False
    _order = "date desc, id desc"

    lead_id = fields.Many2one("crm.lead", string="Lead/Opportunity", readonly=True)
    source_id = fields.Many2one("sgt.lead.source", string="Lead Source", readonly=True)
    campaign_id = fields.Many2one("utm.campaign", string="Campaign", readonly=True)
    user_id = fields.Many2one("res.users", string="Salesperson", readonly=True)
    team_id = fields.Many2one("crm.team", string="Sales Team", readonly=True)
    date = fields.Date(string="Date", readonly=True)
    date_closed = fields.Date(string="Closed Date", readonly=True)

    lead_count = fields.Integer(string="Leads", readonly=True)
    won_count = fields.Integer(string="Won Deals", readonly=True)
    revenue = fields.Monetary(string="Revenue", currency_field="currency_id", readonly=True)
    campaign_cost = fields.Monetary(string="Campaign Cost", currency_field="currency_id", readonly=True)
    conversion_rate = fields.Float(string="Conversion Rate (%)", aggregator="avg", readonly=True)
    cac = fields.Monetary(string="CAC", currency_field="currency_id", aggregator="avg", readonly=True)
    roi = fields.Float(string="ROI (%)", aggregator="avg", readonly=True)
    currency_id = fields.Many2one("res.currency", string="Currency", readonly=True)

    def init(self):
        tools.drop_view_if_exists(self.env.cr, self._table)
        self.env.cr.execute(f"""
            CREATE or REPLACE VIEW {self._table} AS (
                SELECT
                    l.id AS id,
                    l.id AS lead_id,
                    COALESCE(l.lead_source_id, s_map.id) AS source_id,
                    l.campaign_id AS campaign_id,
                    l.user_id AS user_id,
                    l.team_id AS team_id,
                    l.create_date::date AS date,
                    l.date_closed::date AS date_closed,
                    1 AS lead_count,
                    CASE WHEN (l.won_status = 'won' OR cs.is_won = true OR l.probability >= 100.0) THEN 1 ELSE 0 END AS won_count,
                    CASE WHEN (l.won_status = 'won' OR cs.is_won = true OR l.probability >= 100.0) 
                         THEN COALESCE(so_rev.total_so, l.expected_revenue, 0) 
                         ELSE 0 
                    END AS revenue,
                    CASE 
                        WHEN l.campaign_id IS NOT NULL AND COALESCE(camp_cnt.total_leads, 0) > 0 
                        THEN (COALESCE(c.campaign_cost, 0) / camp_cnt.total_leads)
                        ELSE 0 
                    END AS campaign_cost,
                    CASE WHEN (l.won_status = 'won' OR cs.is_won = true OR l.probability >= 100.0) THEN 100.0 ELSE 0.0 END AS conversion_rate,
                    CASE 
                        WHEN (l.won_status = 'won' OR cs.is_won = true OR l.probability >= 100.0) AND COALESCE(camp_cnt.total_won, 0) > 0 
                        THEN (COALESCE(c.campaign_cost, 0) / camp_cnt.total_won)
                        ELSE 0 
                    END AS cac,
                    CASE 
                        WHEN COALESCE(c.campaign_cost, 0) > 0 
                        THEN ((COALESCE(camp_rev.total_rev, 0) - c.campaign_cost) / c.campaign_cost * 100.0)
                        ELSE 0 
                    END AS roi,
                    COALESCE(rc.currency_id, (SELECT id FROM res_currency WHERE active = true LIMIT 1)) AS currency_id
                FROM crm_lead l
                LEFT JOIN res_company rc ON l.company_id = rc.id
                LEFT JOIN crm_stage cs ON l.stage_id = cs.id
                LEFT JOIN utm_campaign c ON l.campaign_id = c.id
                LEFT JOIN utm_source us ON l.source_id = us.id
                LEFT JOIN sgt_lead_source s_map ON us.name = s_map.name
                LEFT JOIN (
                    SELECT opportunity_id, SUM(amount_total) AS total_so
                    FROM sale_order
                    WHERE state IN ('sale', 'done')
                    GROUP BY opportunity_id
                ) so_rev ON l.id = so_rev.opportunity_id
                LEFT JOIN (
                    SELECT campaign_id, COUNT(*) AS total_leads, 
                           SUM(CASE WHEN (l2.won_status = 'won' OR s2.is_won = true OR l2.probability >= 100.0) THEN 1 ELSE 0 END) AS total_won
                    FROM crm_lead l2
                    LEFT JOIN crm_stage s2 ON l2.stage_id = s2.id
                    WHERE l2.campaign_id IS NOT NULL AND l2.active = true
                    GROUP BY campaign_id
                ) camp_cnt ON l.campaign_id = camp_cnt.campaign_id
                LEFT JOIN (
                    SELECT l3.campaign_id, SUM(COALESCE(so_rev3.total_so, l3.expected_revenue, 0)) AS total_rev
                    FROM crm_lead l3
                    LEFT JOIN crm_stage s3 ON l3.stage_id = s3.id
                    LEFT JOIN (
                        SELECT opportunity_id, SUM(amount_total) AS total_so
                        FROM sale_order
                        WHERE state IN ('sale', 'done')
                        GROUP BY opportunity_id
                    ) so_rev3 ON l3.id = so_rev3.opportunity_id
                    WHERE l3.campaign_id IS NOT NULL AND l3.active = true AND (l3.won_status = 'won' OR s3.is_won = true OR l3.probability >= 100.0)
                    GROUP BY l3.campaign_id
                ) camp_rev ON l.campaign_id = camp_rev.campaign_id
                WHERE l.active = true
            )
        """)

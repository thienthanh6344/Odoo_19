# -*- coding: utf-8 -*-
from odoo import api, fields, models, _
from odoo.exceptions import ValidationError


class UtmCampaignInherit(models.Model):
    _inherit = 'utm.campaign'

    source_id = fields.Many2one('sgt.lead.source', string='Lead Source', index=True)
    utm_source_id = fields.Many2one('utm.source', string='UTM Source', index=True)
    event = fields.Char(string='Event', index=True, help="Associated event name, e.g. SGT Business Event, Vietnam Trade Expo")
    date_start = fields.Date(string='Start Date')
    date_end = fields.Date(string='End Date')
    description = fields.Text(string='Description')

    # ==============================================================
    # 1. BUDGET MANAGEMENT (Section 18)
    # ==============================================================
    budget = fields.Monetary(
        string='Budget',
        currency_field='currency_id',
        default=0.0,
        help="Allocated marketing budget for this campaign."
    )
    campaign_cost = fields.Monetary(
        string='Actual Cost',
        currency_field='currency_id',
        default=0.0,
        help="Actual marketing cost incurred. Counted once at campaign level, never multiplied per lead."
    )
    remaining_budget = fields.Monetary(
        string='Remaining Budget',
        currency_field='currency_id',
        compute='_compute_budget_metrics',
        store=True,
        help="Budget minus Actual Cost"
    )
    budget_usage = fields.Float(
        string='Budget Usage (%)',
        compute='_compute_budget_metrics',
        store=True,
        help="(Actual Cost / Budget) * 100"
    )
    budget_status = fields.Selection([
        ('under', 'Under Budget'),
        ('near', 'Near Limit (>=80%)'),
        ('over', 'Over Budget'),
        ('none', 'No Budget Set'),
    ], string='Budget Status', compute='_compute_budget_metrics', store=True)

    # ==============================================================
    # 2. CAMPAIGN GOALS & TARGETS (Section 17)
    # ==============================================================
    target_leads = fields.Integer(string='Target Leads', default=0)
    target_won = fields.Integer(string='Target Won Deals', default=0)
    target_revenue = fields.Monetary(string='Target Revenue', currency_field='currency_id', default=0.0)
    target_roi = fields.Float(string='Target ROI (%)', default=0.0)

    lead_achievement = fields.Float(string='Lead Achievement (%)', compute='_compute_campaign_metrics')
    won_achievement = fields.Float(string='Won Achievement (%)', compute='_compute_campaign_metrics')
    revenue_achievement = fields.Float(string='Revenue Achievement (%)', compute='_compute_campaign_metrics')
    roi_achievement = fields.Float(string='ROI Achievement (%)', compute='_compute_campaign_metrics')

    goal_ids = fields.One2many('sgt.campaign.goal', 'campaign_id', string='Period Goals')
    alert_ids = fields.One2many('sgt.lead.source.alert', 'campaign_id', string='Campaign Alerts')

    # ==============================================================
    # 3. COMPUTED ACTUAL PERFORMANCE METRICS
    # ==============================================================
    lead_count = fields.Integer(string='Total Leads', compute='_compute_campaign_metrics')
    won_count = fields.Integer(string='Won Deals', compute='_compute_campaign_metrics')
    total_revenue = fields.Monetary(
        string='Revenue',
        currency_field='currency_id',
        compute='_compute_campaign_metrics'
    )
    conversion_rate = fields.Float(
        string='Conversion Rate (%)',
        compute='_compute_campaign_metrics',
        help="Won Deals / Total Leads * 100"
    )
    cac = fields.Monetary(
        string='CAC',
        currency_field='currency_id',
        compute='_compute_campaign_metrics',
        help="Customer Acquisition Cost = Campaign Cost / Won Customers"
    )
    roi = fields.Float(
        string='ROI (%)',
        compute='_compute_campaign_metrics',
        help="Return On Investment = (Revenue - Campaign Cost) / Campaign Cost * 100"
    )

    @api.depends('budget', 'campaign_cost')
    def _compute_budget_metrics(self):
        for camp in self:
            camp.remaining_budget = camp.budget - camp.campaign_cost
            if camp.budget > 0:
                camp.budget_usage = round((camp.campaign_cost / camp.budget) * 100.0, 2)
                if camp.campaign_cost > camp.budget:
                    camp.budget_status = 'over'
                elif camp.budget_usage >= 80.0:
                    camp.budget_status = 'near'
                else:
                    camp.budget_status = 'under'
            else:
                camp.budget_usage = 0.0
                camp.budget_status = 'none'

    @api.onchange('source_id')
    def _onchange_source_id(self):
        if self.source_id:
            if not self.utm_source_id:
                self.utm_source_id = self.source_id.utm_source_id

    @api.onchange('utm_source_id')
    def _onchange_utm_source_id(self):
        if self.utm_source_id and not self.source_id:
            src = self.env['sgt.lead.source'].search([('name', '=ilike', self.utm_source_id.name)], limit=1)
            if src:
                self.source_id = src.id

    def _compute_campaign_metrics(self):
        Lead = self.env['crm.lead']
        for camp in self:
            leads = Lead.search([('campaign_id', '=', camp.id), ('active', '=', True)])
            camp.lead_count = len(leads)
            won_leads = leads.filtered(lambda l: bool(l.won_status == 'won' or (l.stage_id and l.stage_id.is_won) or (l.probability and l.probability >= 100.0)))
            camp.won_count = len(won_leads)
            camp.total_revenue = sum(won_leads.mapped('source_revenue'))

            # Conversion Rate = Won Deals / Total Leads * 100
            if camp.lead_count > 0:
                camp.conversion_rate = round((camp.won_count / camp.lead_count) * 100.0, 2)
            else:
                camp.conversion_rate = 0.0

            # CAC = Campaign Cost / Won Deals (ZeroDivisionError protected)
            if camp.won_count > 0:
                camp.cac = round(camp.campaign_cost / camp.won_count, 2)
            else:
                camp.cac = 0.0

            # ROI = (Revenue - Campaign Cost) / Campaign Cost * 100 (ZeroDivisionError protected)
            if camp.campaign_cost > 0:
                camp.roi = round(((camp.total_revenue - camp.campaign_cost) / camp.campaign_cost) * 100.0, 2)
            else:
                camp.roi = 0.0

            # Target Goal Achievements (Safe from ZeroDivisionError)
            camp.lead_achievement = round((camp.lead_count / camp.target_leads * 100.0), 2) if camp.target_leads > 0 else 0.0
            camp.won_achievement = round((camp.won_count / camp.target_won * 100.0), 2) if camp.target_won > 0 else 0.0
            camp.revenue_achievement = round((camp.total_revenue / camp.target_revenue * 100.0), 2) if camp.target_revenue > 0 else 0.0
            camp.roi_achievement = round((camp.roi / camp.target_roi * 100.0), 2) if camp.target_roi > 0 else 0.0

    def action_view_leads(self):
        self.ensure_one()
        return {
            'name': _('Leads: %s', self.name),
            'type': 'ir.actions.act_window',
            'res_model': 'crm.lead',
            'view_mode': 'list,kanban,form,pivot,graph',
            'domain': [('campaign_id', '=', self.id)],
            'context': {
                'default_campaign_id': self.id,
                'default_lead_source_id': self.source_id.id if self.source_id else False,
                'default_source_id': self.utm_source_id.id if self.utm_source_id else (self.source_id.utm_source_id.id if self.source_id and self.source_id.utm_source_id else False),
            }
        }

# -*- coding: utf-8 -*-
from odoo import models, fields, api, _


class SgtCampaignGoal(models.Model):
    _name = 'sgt.campaign.goal'
    _description = 'Campaign Target & Goal Achievement'
    _order = 'date_start desc, id desc'

    name = fields.Char(string='Goal Name', required=True)
    campaign_id = fields.Many2one('utm.campaign', string='Marketing Campaign', required=True, ondelete='cascade', index=True)
    currency_id = fields.Many2one('res.currency', string='Currency', default=lambda self: self.env.company.currency_id)
    period_type = fields.Selection([
        ('monthly', 'Monthly'),
        ('quarterly', 'Quarterly'),
        ('yearly', 'Yearly'),
        ('custom', 'Custom Timeline'),
    ], string='Period Type', default='monthly', required=True)

    date_start = fields.Date(string='Start Date', required=True)
    date_end = fields.Date(string='End Date', required=True)

    # Target Fields
    target_leads = fields.Integer(string='Target Leads', default=100)
    target_won = fields.Integer(string='Target Won Deals', default=15)
    target_revenue = fields.Monetary(string='Target Revenue', default=300000000.0, currency_field='currency_id')
    target_roi = fields.Float(string='Target ROI (%)', default=300.0)

    # Actual Computed Fields
    actual_leads = fields.Integer(string='Actual Leads', compute='_compute_achievements')
    actual_won = fields.Integer(string='Actual Won Deals', compute='_compute_achievements')
    actual_revenue = fields.Monetary(string='Actual Revenue', compute='_compute_achievements', currency_field='currency_id')
    actual_roi = fields.Float(string='Actual ROI (%)', compute='_compute_achievements')

    # Achievement %
    lead_achievement = fields.Float(string='Leads Achievement (%)', compute='_compute_achievements')
    won_achievement = fields.Float(string='Won Achievement (%)', compute='_compute_achievements')
    revenue_achievement = fields.Float(string='Revenue Achievement (%)', compute='_compute_achievements')
    roi_achievement = fields.Float(string='ROI Achievement (%)', compute='_compute_achievements')

    @api.depends('campaign_id', 'date_start', 'date_end', 'target_leads', 'target_won', 'target_revenue', 'target_roi')
    def _compute_achievements(self):
        Lead = self.env['crm.lead']
        for goal in self:
            domain = [('campaign_id', '=', goal.campaign_id.id), ('active', '=', True)]
            if goal.date_start:
                domain.append(('create_date', '>=', f"{goal.date_start} 00:00:00"))
            if goal.date_end:
                domain.append(('create_date', '<=', f"{goal.date_end} 23:59:59"))

            leads = Lead.search(domain)
            goal.actual_leads = len(leads)
            won_leads = leads.filtered(lambda l: bool(l.won_status == 'won' or (l.stage_id and l.stage_id.is_won) or (l.probability and l.probability >= 100.0)))
            goal.actual_won = len(won_leads)
            goal.actual_revenue = sum(won_leads.mapped('source_revenue'))

            # Actual ROI for this campaign in period
            cost = goal.campaign_id.campaign_cost or 0.0
            if cost > 0:
                goal.actual_roi = round(((goal.actual_revenue - cost) / cost) * 100.0, 2)
            else:
                goal.actual_roi = 0.0

            # Percentage Achievements (safe against division by zero)
            goal.lead_achievement = round((goal.actual_leads / goal.target_leads * 100.0), 2) if goal.target_leads > 0 else 0.0
            goal.won_achievement = round((goal.actual_won / goal.target_won * 100.0), 2) if goal.target_won > 0 else 0.0
            goal.revenue_achievement = round((goal.actual_revenue / goal.target_revenue * 100.0), 2) if goal.target_revenue > 0 else 0.0
            goal.roi_achievement = round((goal.actual_roi / goal.target_roi * 100.0), 2) if goal.target_roi > 0 else 0.0

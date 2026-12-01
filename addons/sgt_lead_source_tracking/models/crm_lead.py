# -*- coding: utf-8 -*-
from odoo import api, fields, models, _


class CrmLeadInherit(models.Model):
    _inherit = 'crm.lead'

    lead_source_id = fields.Many2one(
        'sgt.lead.source',
        string='Lead Source',
        index=True,
        help="Primary Lead Source for analytics and performance tracking"
    )
    source_name = fields.Char(
        string='Source Name',
        compute='_compute_source_name',
        store=True,
        index=True
    )
    is_won_deal = fields.Boolean(
        string='Is Won Deal',
        compute='_compute_is_won_deal',
        store=True,
        index=True,
        help="Technical flag: True if deal is marked as Won (won_status='won', stage_id.is_won=True or probability=100)."
    )
    source_revenue = fields.Monetary(
        string='Source Revenue',
        currency_field='company_currency',
        compute='_compute_source_revenue',
        store=True,
        index=True,
        help="Actual revenue from confirmed Sales Orders or expected deal value when won."
    )
    conversion_rate = fields.Float(
        string='Conversion Rate (%)',
        compute='_compute_conversion_rate',
        store=True,
        help="100% if deal is Won, 0% otherwise."
    )
    campaign_cost = fields.Monetary(
        string='Campaign Cost',
        related='campaign_id.campaign_cost',
        readonly=True,
        currency_field='company_currency',
        store=False,
        help="Cost defined on the associated Marketing Campaign."
    )
    campaign_event = fields.Char(
        string='Campaign Event',
        related='campaign_id.event',
        readonly=True,
        store=False
    )

    @api.depends('lead_source_id.name', 'source_id.name')
    def _compute_source_name(self):
        for lead in self:
            lead.source_name = lead.lead_source_id.name or lead.source_id.name or _('Direct / Unspecified')

    @api.depends('won_status', 'stage_id.is_won', 'probability')
    def _compute_is_won_deal(self):
        for lead in self:
            lead.is_won_deal = bool(
                lead.won_status == 'won' or
                (lead.stage_id and lead.stage_id.is_won) or
                (lead.probability is not None and lead.probability >= 100.0)
            )

    @api.depends('order_ids.state', 'order_ids.amount_total', 'expected_revenue', 'sale_amount_total', 'is_won_deal', 'won_status')
    def _compute_source_revenue(self):
        for lead in self:
            # Check confirmed sales orders first
            confirmed_orders = lead.order_ids.filtered(lambda so: so.state in ('sale', 'done'))
            if confirmed_orders:
                lead.source_revenue = sum(confirmed_orders.mapped('amount_total'))
            elif lead.sale_amount_total > 0:
                lead.source_revenue = lead.sale_amount_total
            else:
                lead.source_revenue = lead.expected_revenue or 0.0

    @api.depends('is_won_deal', 'won_status')
    def _compute_conversion_rate(self):
        for lead in self:
            lead.conversion_rate = 100.0 if (lead.is_won_deal or lead.won_status == 'won') else 0.0

    @api.onchange('lead_source_id')
    def _onchange_lead_source_id(self):
        if self.lead_source_id:
            utm = self.lead_source_id.utm_source_id
            if not utm:
                utm = self.env['utm.source'].search([('name', '=ilike', self.lead_source_id.name)], limit=1)
            if utm:
                self.source_id = utm.id

    @api.onchange('source_id')
    def _onchange_source_id(self):
        if self.source_id and not self.lead_source_id:
            src = self.env['sgt.lead.source'].search([('name', '=ilike', self.source_id.name)], limit=1)
            if src:
                self.lead_source_id = src.id

    @api.onchange('campaign_id')
    def _onchange_campaign_id(self):
        if self.campaign_id:
            if self.campaign_id.source_id and not self.lead_source_id:
                self.lead_source_id = self.campaign_id.source_id
            if self.campaign_id.utm_source_id and not self.source_id:
                self.source_id = self.campaign_id.utm_source_id
            if self.campaign_id.event and hasattr(self, 'sgt_event') and not self.sgt_event:
                self.sgt_event = self.campaign_id.event

    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            # Symmetrically synchronize lead_source_id and source_id
            if vals.get('lead_source_id') and not vals.get('source_id'):
                src = self.env['sgt.lead.source'].browse(vals['lead_source_id'])
                if src.exists():
                    utm = src.utm_source_id or self.env['utm.source'].search([('name', '=ilike', src.name)], limit=1)
                    if not utm and src.name:
                        utm = self.env['utm.source'].create({'name': src.name})
                        src.utm_source_id = utm.id
                    if utm:
                        vals['source_id'] = utm.id
            elif vals.get('source_id') and not vals.get('lead_source_id'):
                utm = self.env['utm.source'].browse(vals['source_id'])
                if utm.exists():
                    src = self.env['sgt.lead.source'].search([('name', '=ilike', utm.name)], limit=1)
                    if not src and utm.name:
                        src = self.env['sgt.lead.source'].create({'name': utm.name, 'utm_source_id': utm.id})
                    if src:
                        vals['lead_source_id'] = src.id

            # If campaign_id is provided, auto-set source if empty
            if vals.get('campaign_id'):
                camp = self.env['utm.campaign'].browse(vals['campaign_id'])
                if camp.exists():
                    if not vals.get('lead_source_id') and camp.source_id:
                        vals['lead_source_id'] = camp.source_id.id
                    if not vals.get('source_id') and camp.utm_source_id:
                        vals['source_id'] = camp.utm_source_id.id
                    if camp.event and hasattr(self, 'sgt_event') and not vals.get('sgt_event'):
                        vals['sgt_event'] = camp.event

        return super().create(vals_list)

    def write(self, vals):
        # Keep source sync on write
        if 'lead_source_id' in vals and vals['lead_source_id'] and 'source_id' not in vals:
            src = self.env['sgt.lead.source'].browse(vals['lead_source_id'])
            if src.exists() and src.utm_source_id:
                vals['source_id'] = src.utm_source_id.id
        elif 'source_id' in vals and vals['source_id'] and 'lead_source_id' not in vals:
            utm = self.env['utm.source'].browse(vals['source_id'])
            if utm.exists():
                src = self.env['sgt.lead.source'].search([('name', '=ilike', utm.name)], limit=1)
                if src:
                    vals['lead_source_id'] = src.id

        return super().write(vals)

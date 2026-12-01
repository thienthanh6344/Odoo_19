# -*- coding: utf-8 -*-
from odoo import models, fields, api, _


class CrmLead(models.Model):
    _inherit = 'crm.lead'

    commission_ids = fields.One2many(
        comodel_name='sgt.sales.commission',
        inverse_name='deal_id',
        string='Commissions',
    )
    commission_count = fields.Integer(
        string='Commission Count',
        compute='_compute_commission_count',
    )

    @api.depends('commission_ids')
    def _compute_commission_count(self):
        for lead in self:
            lead.commission_count = len(lead.commission_ids)

    def action_view_commissions(self):
        self.ensure_one()
        return {
            'name': _('Commissions'),
            'type': 'ir.actions.act_window',
            'res_model': 'sgt.sales.commission',
            'view_mode': 'list,form,pivot,graph',
            'domain': [('deal_id', '=', self.id)],
            'context': {
                'default_deal_id': self.id,
                'default_salesperson_id': self.user_id.id if self.user_id else False,
            },
        }

    def _generate_deal_won_commission(self):
        """
        Evaluate and generate draft commission record when CRM Deal is marked as Won.
        Guarantees idempotency via duplicate_key check.
        """
        for lead in self:
            if not lead.stage_id or not lead.stage_id.is_won:
                continue
            if not lead.user_id:
                continue
            if (lead.expected_revenue or 0.0) <= 0.0:
                continue

            date_ref = lead.date_closed or fields.Date.context_today(lead)
            company_id = lead.company_id.id if lead.company_id else self.env.company.id

            rule = self.env['sgt.sales.commission.rule'].match_rule(
                basis='deal_won',
                revenue=lead.expected_revenue,
                team_id=lead.team_id.id if lead.team_id else None,
                date_ref=date_ref,
                company_id=company_id,
            )
            if not rule:
                continue

            dup_key = f"deal_{lead.id}_rule_{rule.id}"
            existing = self.env['sgt.sales.commission'].search([('duplicate_key', '=', dup_key)], limit=1)
            if existing:
                continue

            currency = lead.company_id.currency_id or self.env.company.currency_id
            comm_val = currency.round(lead.expected_revenue * (rule.commission_rate / 100.0))

            self.env['sgt.sales.commission'].create({
                'salesperson_id': lead.user_id.id,
                'deal_id': lead.id,
                'team_id': lead.team_id.id if lead.team_id else False,
                'commission_rule_id': rule.id,
                'basis': 'deal_won',
                'source_reference': lead.name or _('Deal #%s') % lead.id,
                'date': date_ref,
                'company_id': company_id,
                'revenue_amount': lead.expected_revenue,
                'commission_rate': rule.commission_rate,
                'commission_value': comm_val,
                'state': 'draft',
                'duplicate_key': dup_key,
            })

    def action_set_won(self):
        res = super().action_set_won()
        self._generate_deal_won_commission()
        return res

    def write(self, vals):
        res = super().write(vals)
        if 'stage_id' in vals or 'probability' in vals:
            for lead in self:
                if lead.stage_id and lead.stage_id.is_won:
                    lead._generate_deal_won_commission()
        return res

    @api.model_create_multi
    def create(self, vals_list):
        leads = super().create(vals_list)
        for lead in leads:
            if lead.stage_id and lead.stage_id.is_won:
                lead._generate_deal_won_commission()
        return leads

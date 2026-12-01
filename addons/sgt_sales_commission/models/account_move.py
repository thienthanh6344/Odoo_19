# -*- coding: utf-8 -*-
from odoo import models, fields, api, _


class AccountMove(models.Model):
    _inherit = 'account.move'

    commission_ids = fields.One2many(
        comodel_name='sgt.sales.commission',
        inverse_name='invoice_id',
        string='Commissions',
    )
    commission_count = fields.Integer(
        string='Commission Count',
        compute='_compute_commission_count',
    )

    @api.depends('commission_ids')
    def _compute_commission_count(self):
        for move in self:
            move.commission_count = len(move.commission_ids)

    def action_view_commissions(self):
        self.ensure_one()
        salesperson = self.invoice_user_id or self.user_id
        return {
            'name': _('Commissions'),
            'type': 'ir.actions.act_window',
            'res_model': 'sgt.sales.commission',
            'view_mode': 'list,form,pivot,graph',
            'domain': [('invoice_id', '=', self.id)],
            'context': {
                'default_invoice_id': self.id,
                'default_salesperson_id': salesperson.id if salesperson else False,
            },
        }

    def _generate_paid_invoice_commission(self):
        """
        Evaluate and generate draft commission records when customer invoice is paid.
        Supports both line-level product rules and invoice-level rules.
        Guarantees idempotency via duplicate_key check.
        """
        for move in self:
            if move.move_type != 'out_invoice' or move.state != 'posted' or move.payment_state not in ('paid', 'in_payment'):
                continue

            salesperson = move.invoice_user_id or move.user_id
            if not salesperson:
                continue

            date_ref = move.invoice_date or fields.Date.context_today(move)
            company_id = move.company_id.id if move.company_id else self.env.company.id
            currency = move.currency_id or move.company_id.currency_id or self.env.company.currency_id
            team_id = move.team_id.id if move.team_id else (salesperson.sale_team_id.id if hasattr(salesperson, 'sale_team_id') and salesperson.sale_team_id else None)

            # 1. Product-specific line commission check
            handled_line_ids = set()
            for line in move.invoice_line_ids.filtered(lambda l: l.display_type == 'product' and l.product_id and (l.price_subtotal or 0.0) > 0):
                prod_rule = self.env['sgt.sales.commission.rule'].match_rule(
                    basis='paid_invoice',
                    revenue=line.price_subtotal,
                    product_id=line.product_id.id,
                    team_id=team_id,
                    date_ref=date_ref,
                    company_id=company_id,
                    require_product=True,
                )
                if prod_rule:
                    dup_key = f"inv_{move.id}_line_{line.id}_rule_{prod_rule.id}"
                    existing = self.env['sgt.sales.commission'].search([('duplicate_key', '=', dup_key)], limit=1)
                    if not existing:
                        comm_val = currency.round(line.price_subtotal * (prod_rule.commission_rate / 100.0))
                        self.env['sgt.sales.commission'].create({
                            'salesperson_id': salesperson.id,
                            'invoice_id': move.id,
                            'product_id': line.product_id.id,
                            'team_id': team_id,
                            'commission_rule_id': prod_rule.id,
                            'basis': 'paid_invoice',
                            'source_reference': f"{move.name or _('Invoice #%s') % move.id} - {line.product_id.display_name}",
                            'date': date_ref,
                            'company_id': company_id,
                            'revenue_amount': line.price_subtotal,
                            'commission_rate': prod_rule.commission_rate,
                            'commission_value': comm_val,
                            'state': 'draft',
                            'duplicate_key': dup_key,
                        })
                    handled_line_ids.add(line.id)

            # 2. General / Tier / Team commission on remaining untaxed revenue
            if handled_line_ids:
                unhandled_lines = move.invoice_line_ids.filtered(lambda l: l.id not in handled_line_ids and l.display_type == 'product')
                eval_amount = sum(unhandled_lines.mapped('price_subtotal'))
            else:
                eval_amount = move.amount_untaxed

            if eval_amount > 0:
                gen_rule = self.env['sgt.sales.commission.rule'].match_rule(
                    basis='paid_invoice',
                    revenue=eval_amount,
                    product_id=None,
                    team_id=team_id,
                    date_ref=date_ref,
                    company_id=company_id,
                )
                if gen_rule:
                    dup_key = f"inv_{move.id}_rule_{gen_rule.id}"
                    existing = self.env['sgt.sales.commission'].search([('duplicate_key', '=', dup_key)], limit=1)
                    if not existing:
                        comm_val = currency.round(eval_amount * (gen_rule.commission_rate / 100.0))
                        self.env['sgt.sales.commission'].create({
                            'salesperson_id': salesperson.id,
                            'invoice_id': move.id,
                            'team_id': team_id,
                            'commission_rule_id': gen_rule.id,
                            'basis': 'paid_invoice',
                            'source_reference': move.name or _('Invoice #%s') % move.id,
                            'date': date_ref,
                            'company_id': company_id,
                            'revenue_amount': eval_amount,
                            'commission_rate': gen_rule.commission_rate,
                            'commission_value': comm_val,
                            'state': 'draft',
                            'duplicate_key': dup_key,
                        })

    def _compute_payment_state(self):
        super()._compute_payment_state()
        for move in self:
            if move.move_type == 'out_invoice' and move.state == 'posted' and move.payment_state in ('paid', 'in_payment'):
                move._generate_paid_invoice_commission()

    def write(self, vals):
        res = super().write(vals)
        if 'payment_state' in vals or 'state' in vals:
            for move in self:
                if move.move_type == 'out_invoice' and move.state == 'posted' and move.payment_state in ('paid', 'in_payment'):
                    move._generate_paid_invoice_commission()
        return res

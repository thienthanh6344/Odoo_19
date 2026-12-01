# -*- coding: utf-8 -*-
from odoo import models, fields, api, _
from odoo.exceptions import UserError, ValidationError


class SgtSalesCommission(models.Model):
    _name = 'sgt.sales.commission'
    _description = 'SGT Sales Commission'
    _order = 'date desc, id desc'

    name = fields.Char(
        string='Reference',
        required=True,
        copy=False,
        readonly=True,
        default=lambda self: _('New'),
    )
    salesperson_id = fields.Many2one(
        comodel_name='res.users',
        string='Salesperson',
        required=True,
        index=True,
    )
    salesperson = fields.Many2one(
        comodel_name='res.users',
        string='Salesperson (Alias)',
        related='salesperson_id',
        readonly=False,
    )
    deal_id = fields.Many2one(
        comodel_name='crm.lead',
        string='CRM Opportunity / Deal',
        ondelete='set null',
        index=True,
    )
    sale_order_id = fields.Many2one(
        comodel_name='sale.order',
        string='Sales Order',
        ondelete='set null',
    )
    invoice_id = fields.Many2one(
        comodel_name='account.move',
        string='Invoice',
        ondelete='set null',
        index=True,
    )
    product_id = fields.Many2one(
        comodel_name='product.product',
        string='Product',
        ondelete='set null',
    )
    team_id = fields.Many2one(
        comodel_name='crm.team',
        string='Sales Team',
        ondelete='set null',
    )
    commission_rule_id = fields.Many2one(
        comodel_name='sgt.sales.commission.rule',
        string='Commission Rule',
        ondelete='set null',
    )
    basis = fields.Selection(
        selection=[
            ('deal_won', 'Deal Won (CRM)'),
            ('paid_invoice', 'Paid Invoice (Accounting)'),
        ],
        string='Basis',
        required=True,
        index=True,
    )
    source_reference = fields.Char(string='Source Reference')
    date = fields.Date(
        string='Commission Date',
        default=fields.Date.context_today,
        required=True,
        index=True,
    )
    company_id = fields.Many2one(
        comodel_name='res.company',
        string='Company',
        default=lambda self: self.env.company,
        required=True,
    )
    currency_id = fields.Many2one(
        comodel_name='res.currency',
        string='Currency',
        related='company_id.currency_id',
        readonly=True,
    )
    revenue_amount = fields.Monetary(
        string='Revenue Amount',
        currency_field='currency_id',
        required=True,
    )
    amount = fields.Monetary(
        string='Amount (Alias)',
        related='revenue_amount',
        readonly=False,
    )
    commission_rate = fields.Float(
        string='Commission Rate (%)',
        digits=(5, 2),
        required=True,
    )
    commission_value = fields.Monetary(
        string='Commission Value',
        currency_field='currency_id',
        compute='_compute_commission_value',
        store=True,
        readonly=False,
    )
    state = fields.Selection(
        selection=[
            ('draft', 'Draft'),
            ('approved', 'Approved'),
            ('paid', 'Paid'),
            ('cancelled', 'Cancelled'),
        ],
        string='Status',
        default='draft',
        required=True,
        index=True,
        copy=False,
    )
    approved_by = fields.Many2one(
        comodel_name='res.users',
        string='Approved By',
        readonly=True,
        copy=False,
    )
    approved_date = fields.Datetime(
        string='Approved Date',
        readonly=True,
        copy=False,
    )
    paid_date = fields.Datetime(
        string='Paid Date',
        readonly=True,
        copy=False,
    )
    duplicate_key = fields.Char(
        string='Duplicate Key',
        index=True,
        copy=False,
    )

    _unique_duplicate_key = models.Constraint(
        'UNIQUE(duplicate_key)',
        'A commission record with this unique key already exists.',
    )

    @api.depends('revenue_amount', 'commission_rate', 'currency_id')
    def _compute_commission_value(self):
        for rec in self:
            currency = rec.currency_id or rec.company_id.currency_id or self.env.company.currency_id
            raw_val = (rec.revenue_amount or 0.0) * ((rec.commission_rate or 0.0) / 100.0)
            rec.commission_value = currency.round(raw_val) if currency else round(raw_val, 2)

    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            if vals.get('name', _('New')) == _('New'):
                vals['name'] = self.env['ir.sequence'].next_by_code('sgt.sales.commission') or _('New')
            dup_key = vals.get('duplicate_key')
            if dup_key:
                existing = self.search([('duplicate_key', '=', dup_key)], limit=1)
                if existing:
                    raise ValidationError(_("Duplicate commission detected for key: %s") % dup_key)
        return super().create(vals_list)

    def action_approve(self):
        for rec in self:
            if rec.state != 'draft':
                raise UserError(_("Only Draft commissions can be approved."))
            rec.write({
                'state': 'approved',
                'approved_by': self.env.user.id,
                'approved_date': fields.Datetime.now(),
            })
        return True

    def action_paid(self):
        for rec in self:
            if rec.state != 'approved':
                raise UserError(_("Only Approved commissions can be marked as Paid."))
            rec.write({
                'state': 'paid',
                'paid_date': fields.Datetime.now(),
            })
        return True

    def action_draft(self):
        for rec in self:
            if rec.state not in ('approved', 'cancelled'):
                raise UserError(_("Only Approved or Cancelled commissions can be reset to Draft."))
            rec.write({
                'state': 'draft',
                'approved_by': False,
                'approved_date': False,
                'paid_date': False,
            })
        return True

    def action_cancel(self):
        for rec in self:
            if rec.state == 'paid':
                raise UserError(_("Paid commissions cannot be cancelled."))
            rec.write({'state': 'cancelled'})
        return True

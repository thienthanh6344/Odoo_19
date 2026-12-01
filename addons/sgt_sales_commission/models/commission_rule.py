# -*- coding: utf-8 -*-
from odoo import models, fields, api, _
from odoo.exceptions import ValidationError


class SgtSalesCommissionRule(models.Model):
    _name = 'sgt.sales.commission.rule'
    _description = 'SGT Sales Commission Rule'
    _order = 'sequence asc, id asc'

    name = fields.Char(string='Rule Name', required=True, translate=True)
    active = fields.Boolean(string='Active', default=True)
    basis = fields.Selection(
        selection=[
            ('all', 'All Bases (CRM & Invoices)'),
            ('deal_won', 'Deal Won (CRM)'),
            ('paid_invoice', 'Paid Invoice (Accounting)'),
        ],
        string='Basis',
        default='all',
        required=True,
        help='Event that triggers this commission rule.',
    )
    min_revenue = fields.Monetary(
        string='Min Revenue',
        currency_field='currency_id',
        default=0.0,
        help='Minimum revenue threshold for this tier (inclusive).',
    )
    max_revenue = fields.Monetary(
        string='Max Revenue',
        currency_field='currency_id',
        default=0.0,
        help='Maximum revenue threshold for this tier (inclusive). Set 0.0 for unbounded.',
    )
    commission_rate = fields.Float(
        string='Commission Rate (%)',
        digits=(5, 2),
        required=True,
        help='Percentage of revenue to grant as commission (e.g., 5.0 = 5%).',
    )
    product_id = fields.Many2one(
        comodel_name='product.product',
        string='Specific Product',
        ondelete='set null',
        help='Apply this rule only when this specific product is sold.',
    )
    team_id = fields.Many2one(
        comodel_name='crm.team',
        string='Sales Team',
        ondelete='set null',
        help='Apply this rule only to members of this sales team.',
    )
    sequence = fields.Integer(
        string='Sequence',
        default=10,
        help='Evaluation order. Lower numbers have higher priority within the same specificity level.',
    )
    date_from = fields.Date(string='Valid From')
    date_to = fields.Date(string='Valid To')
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

    @api.constrains('commission_rate')
    def _check_commission_rate(self):
        for rule in self:
            if rule.commission_rate < 0 or rule.commission_rate > 100:
                raise ValidationError(_("Commission rate must be between 0% and 100%."))

    @api.constrains('min_revenue', 'max_revenue')
    def _check_revenue_tier(self):
        for rule in self:
            if rule.min_revenue < 0:
                raise ValidationError(_("Minimum revenue cannot be negative."))
            if rule.max_revenue > 0 and rule.min_revenue > rule.max_revenue:
                raise ValidationError(_("Min Revenue (%s) cannot exceed Max Revenue (%s).") % (
                    rule.min_revenue, rule.max_revenue
                ))

    @api.constrains('date_from', 'date_to')
    def _check_dates(self):
        for rule in self:
            if rule.date_from and rule.date_to and rule.date_from > rule.date_to:
                raise ValidationError(_("Valid From date cannot be after Valid To date."))

    @api.model
    def match_rule(self, basis='all', revenue=0.0, product_id=None, team_id=None, date_ref=None, company_id=None, require_product=False):
        """
        Evaluate and return the best matching rule based on the rule priority engine:
        1. Product + Team + Revenue Tier (Score: 40)
        2. Product + Team (Score: 35)
        3. Product + Revenue Tier (Score: 30)
        4. Product alone (Score: 25)
        5. Team + Revenue Tier (Score: 20)
        6. Team alone (Score: 15)
        7. Revenue Tier (Score: 10)
        8. Default Rule (Score: 0)

        Within the same specificity score: lowest sequence wins, then higher min_revenue tier wins.
        """
        domain = [
            ('active', '=', True),
            ('basis', 'in', [basis, 'all']),
        ]
        if company_id:
            domain.append(('company_id', 'in', [company_id, False]))
        if date_ref:
            domain.extend([
                '|', ('date_from', '=', False), ('date_from', '<=', date_ref),
                '|', ('date_to', '=', False), ('date_to', '>=', date_ref),
            ])

        candidate_rules = self.search(domain, order='sequence asc, id asc')

        scored_candidates = []

        for rule in candidate_rules:
            # 1. Product check
            if require_product and not rule.product_id:
                continue

            if rule.product_id:
                if not product_id or rule.product_id.id != product_id:
                    continue
                has_prod = True
            else:
                has_prod = False

            # 2. Team check
            if rule.team_id:
                if not team_id or rule.team_id.id != team_id:
                    continue
                has_team = True
            else:
                has_team = False

            # 3. Revenue Tier check
            has_tier = (rule.min_revenue > 0 or rule.max_revenue > 0)
            if has_tier:
                if revenue < rule.min_revenue:
                    continue
                if rule.max_revenue > 0 and revenue > rule.max_revenue:
                    continue

            # 4. Specificity scoring
            if has_prod and has_team and has_tier:
                score = 40
            elif has_prod and has_team:
                score = 35
            elif has_prod and has_tier:
                score = 30
            elif has_prod:
                score = 25
            elif has_team and has_tier:
                score = 20
            elif has_team:
                score = 15
            elif has_tier:
                score = 10
            else:
                score = 0

            # Sort tuple: (-score, rule.sequence, -rule.min_revenue, rule.id)
            scored_candidates.append((score, rule.sequence, rule.min_revenue, rule))

        if not scored_candidates:
            return self.browse()

        # Sort: descending score, ascending sequence, descending min_revenue, ascending id
        scored_candidates.sort(key=lambda item: (-item[0], item[1], -item[2], item[3].id))
        return scored_candidates[0][3]

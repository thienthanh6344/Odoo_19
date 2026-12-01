# -*- coding: utf-8 -*-
import logging
from odoo import models, fields, api, _

_logger = logging.getLogger(__name__)


class AccountMove(models.Model):
    _inherit = 'account.move'

    journey_event_ids = fields.One2many(
        comodel_name='sgt.customer.journey',
        compute='_compute_journey_event_ids',
        string='Customer Journey Events',
    )

    def _compute_journey_event_ids(self):
        Journey = self.env['sgt.customer.journey']
        for move in self:
            events = Journey.search([
                ('record_model', '=', 'account.move'),
                ('record_id', '=', move.id),
            ])
            move.journey_event_ids = events

    def action_post(self):
        res = super().action_post()
        for move in self:
            try:
                move._record_invoice_created_event()
            except Exception as e:
                _logger.error("Error recording customer journey on invoice post (ID %s): %s", move.id, e)
        return res

    def _compute_payment_state(self):
        super()._compute_payment_state()
        for move in self:
            try:
                move._check_and_record_invoice_paid()
            except Exception as e:
                _logger.error("Error recording customer journey on invoice payment state compute (ID %s): %s", move.id, e)

    def write(self, vals):
        res = super().write(vals)
        if 'payment_state' in vals or 'state' in vals:
            for move in self:
                try:
                    move._check_and_record_invoice_paid()
                except Exception as e:
                    _logger.error("Error recording customer journey on invoice write (ID %s): %s", move.id, e)
        return res

    def _record_invoice_created_event(self):
        """Record Invoice Created event on customer timeline when invoice is posted."""
        self.ensure_one()
        if self.move_type != 'out_invoice' or not self.partner_id:
            return

        Journey = self.env['sgt.customer.journey'].sudo()
        salesperson = self.invoice_user_id or self.user_id

        # Extract UTM from invoice or associated sale order
        src_id = False
        camp_id = False
        if hasattr(self, 'source_id') and self.source_id:
            src_id = self.source_id.id
        if hasattr(self, 'campaign_id') and self.campaign_id:
            camp_id = self.campaign_id.id

        Journey.register_event({
            'customer_id': self.partner_id.id,
            'stage': 'invoice',
            'event_type': 'invoice_created',
            'record_model': 'account.move',
            'record_id': self.id,
            'record_name': self.name or _("Invoice #%s", self.id),
            'salesperson_id': salesperson.id if salesperson else False,
            'team_id': self.team_id.id if self.team_id else False,
            'source_id': src_id,
            'campaign_id': camp_id,
            'amount': self.amount_total or 0.0,
            'currency_id': self.currency_id.id if self.currency_id else False,
            'description': _("Customer Invoice issued: %s (Total: %s)", self.name, self.amount_total),
        })

    def _check_and_record_invoice_paid(self):
        """Record Invoice Paid event when customer settles the invoice."""
        self.ensure_one()
        if self.move_type != 'out_invoice' or self.state != 'posted' or self.payment_state not in ('paid', 'in_payment'):
            return
        if not self.partner_id:
            return

        Journey = self.env['sgt.customer.journey'].sudo()
        salesperson = self.invoice_user_id or self.user_id

        src_id = False
        camp_id = False
        if hasattr(self, 'source_id') and self.source_id:
            src_id = self.source_id.id
        if hasattr(self, 'campaign_id') and self.campaign_id:
            camp_id = self.campaign_id.id

        Journey.register_event({
            'customer_id': self.partner_id.id,
            'stage': 'invoice',
            'event_type': 'invoice_paid',
            'record_model': 'account.move',
            'record_id': self.id,
            'record_name': self.name or _("Invoice #%s", self.id),
            'salesperson_id': salesperson.id if salesperson else False,
            'team_id': self.team_id.id if self.team_id else False,
            'source_id': src_id,
            'campaign_id': camp_id,
            'amount': self.amount_total or 0.0,
            'currency_id': self.currency_id.id if self.currency_id else False,
            'description': _("Invoice %s paid in full (Amount: %s)", self.name, self.amount_total),
        })

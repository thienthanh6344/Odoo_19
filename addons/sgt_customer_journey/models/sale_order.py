# -*- coding: utf-8 -*-
import logging
from odoo import models, fields, api, _

_logger = logging.getLogger(__name__)


class SaleOrder(models.Model):
    _inherit = 'sale.order'

    journey_event_ids = fields.One2many(
        comodel_name='sgt.customer.journey',
        compute='_compute_journey_event_ids',
        string='Customer Journey Events',
    )

    def _compute_journey_event_ids(self):
        Journey = self.env['sgt.customer.journey']
        for order in self:
            events = Journey.search([
                ('record_model', '=', 'sale.order'),
                ('record_id', '=', order.id),
            ])
            order.journey_event_ids = events

    def action_confirm(self):
        res = super().action_confirm()
        for order in self:
            try:
                order._record_sale_journey_event()
            except Exception as e:
                _logger.error("Error recording customer journey on sale.order confirm (ID %s): %s", order.id, e)
        return res

    def _record_sale_journey_event(self):
        """Record Sale Confirmed or Repeat Purchase event on customer timeline."""
        self.ensure_one()
        partner = self.partner_id
        if not partner:
            return

        Journey = self.env['sgt.customer.journey'].sudo()

        # Count prior confirmed, non-cancelled orders for this customer (ignoring current)
        prior_orders = self.env['sale.order'].search([
            ('partner_id', '=', partner.id),
            ('state', 'in', ['sale', 'done']),
            ('id', '!=', self.id),
        ])
        purchase_idx = len(prior_orders) + 1

        is_repeat = purchase_idx >= 2
        stage = 'repeat_purchase' if is_repeat else 'sale'
        event_type = 'repeat_purchase' if is_repeat else 'confirmed'

        # Extract UTM campaign and source safely
        src_id = False
        camp_id = False
        if hasattr(self, 'source_id') and self.source_id:
            src_id = self.source_id.id
        elif hasattr(self, 'opportunity_id') and self.opportunity_id and self.opportunity_id.source_id:
            src_id = self.opportunity_id.source_id.id

        if hasattr(self, 'campaign_id') and self.campaign_id:
            camp_id = self.campaign_id.id
        elif hasattr(self, 'opportunity_id') and self.opportunity_id and self.opportunity_id.campaign_id:
            camp_id = self.opportunity_id.campaign_id.id

        if is_repeat:
            desc = _("Repeat Purchase #%d confirmed: %s (Amount: %s)", purchase_idx, self.name, self.amount_total)
        else:
            desc = _("Initial Sale confirmed: %s (Amount: %s)", self.name, self.amount_total)

        Journey.register_event({
            'customer_id': partner.id,
            'stage': stage,
            'event_type': event_type,
            'record_model': 'sale.order',
            'record_id': self.id,
            'record_name': self.name,
            'salesperson_id': self.user_id.id if self.user_id else False,
            'team_id': self.team_id.id if self.team_id else False,
            'source_id': src_id,
            'campaign_id': camp_id,
            'amount': self.amount_total or 0.0,
            'currency_id': self.currency_id.id if self.currency_id else False,
            'is_repeat_purchase': is_repeat,
            'purchase_number': purchase_idx,
            'description': desc,
        })

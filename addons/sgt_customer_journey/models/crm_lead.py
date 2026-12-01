# -*- coding: utf-8 -*-
import logging
from odoo import models, fields, api, _

_logger = logging.getLogger(__name__)


class CrmLead(models.Model):
    _inherit = 'crm.lead'

    journey_event_ids = fields.One2many(
        comodel_name='sgt.customer.journey',
        compute='_compute_journey_event_ids',
        string='Customer Journey Events',
    )
    journey_event_count = fields.Integer(
        string='Journey Events Count',
        compute='_compute_journey_event_ids',
    )

    def _compute_journey_event_ids(self):
        Journey = self.env['sgt.customer.journey']
        for lead in self:
            events = Journey.search([
                ('record_model', '=', 'crm.lead'),
                ('record_id', '=', lead.id),
            ])
            lead.journey_event_ids = events
            lead.journey_event_count = len(events)

    @api.model_create_multi
    def create(self, vals_list):
        leads = super().create(vals_list)
        for lead in leads:
            try:
                lead._record_journey_create_event()
            except Exception as e:
                _logger.error("Error recording customer journey on crm.lead create (ID %s): %s", lead.id, e)
        return leads

    def write(self, vals):
        # Cache old states for transition detection
        old_data = {
            lead.id: {
                'partner_id': lead.partner_id.id,
                'type': lead.type,
                'is_won': getattr(lead, 'is_won_deal', False) or (lead.stage_id.is_won if lead.stage_id else False) or (lead.probability >= 100 if lead.probability is not None else False),
                'active': lead.active,
            }
            for lead in self
        }

        res = super().write(vals)

        for lead in self:
            try:
                old = old_data.get(lead.id, {})
                lead._record_journey_write_events(vals, old)
            except Exception as e:
                _logger.error("Error recording customer journey on crm.lead write (ID %s): %s", lead.id, e)

        return res

    def action_set_won(self):
        res = super().action_set_won()
        for lead in self:
            try:
                lead._register_deal_won_event()
            except Exception as e:
                _logger.error("Error recording customer journey on action_set_won (ID %s): %s", lead.id, e)
        return res

    def action_set_lost(self, **kwargs):
        res = super().action_set_lost(**kwargs)
        for lead in self:
            try:
                lead._register_deal_lost_event()
            except Exception as e:
                _logger.error("Error recording customer journey on action_set_lost (ID %s): %s", lead.id, e)
        return res

    # -------------------------------------------------------------------------
    # JOURNEY EVENT HELPERS
    # -------------------------------------------------------------------------

    def _record_journey_create_event(self):
        """Create initial event when a lead or deal is created."""
        self.ensure_one()
        if not self.partner_id:
            return

        Journey = self.env['sgt.customer.journey'].sudo()

        if self.type == 'lead':
            Journey.register_event({
                'customer_id': self.partner_id.id,
                'stage': 'lead',
                'event_type': 'created',
                'record_model': 'crm.lead',
                'record_id': self.id,
                'record_name': self.name,
                'salesperson_id': self.user_id.id if self.user_id else False,
                'team_id': self.team_id.id if self.team_id else False,
                'source_id': self.source_id.id if self.source_id else False,
                'campaign_id': self.campaign_id.id if self.campaign_id else False,
                'amount': self.expected_revenue or 0.0,
                'description': _("Inbound Lead captured: %s", self.name),
            })
        elif self.type == 'opportunity':
            Journey.register_event({
                'customer_id': self.partner_id.id,
                'stage': 'deal',
                'event_type': 'created',
                'record_model': 'crm.lead',
                'record_id': self.id,
                'record_name': self.name,
                'salesperson_id': self.user_id.id if self.user_id else False,
                'team_id': self.team_id.id if self.team_id else False,
                'source_id': self.source_id.id if self.source_id else False,
                'campaign_id': self.campaign_id.id if self.campaign_id else False,
                'amount': self.expected_revenue or 0.0,
                'description': _("New Opportunity opened: %s", self.name),
            })

    def _record_journey_write_events(self, vals, old):
        """Detect stage and state transitions on write."""
        self.ensure_one()
        partner = self.partner_id
        if not partner:
            return

        Journey = self.env['sgt.customer.journey'].sudo()
        old_partner_id = old.get('partner_id')
        old_type = old.get('type')
        old_is_won = old.get('is_won')

        # 1. Contact Converted (Lead -> Contact)
        if not old_partner_id and partner:
            # Backfill any existing journey events for this lead
            unlinked_events = Journey.search([
                ('record_model', '=', 'crm.lead'),
                ('record_id', '=', self.id),
                ('customer_id', '=', False),
            ])
            if unlinked_events:
                unlinked_events.write({'customer_id': partner.id})

            Journey.register_event({
                'customer_id': partner.id,
                'stage': 'contact',
                'event_type': 'converted',
                'record_model': 'crm.lead',
                'record_id': self.id,
                'record_name': partner.name,
                'salesperson_id': self.user_id.id if self.user_id else False,
                'team_id': self.team_id.id if self.team_id else False,
                'source_id': self.source_id.id if self.source_id else False,
                'campaign_id': self.campaign_id.id if self.campaign_id else False,
                'description': _("Lead converted into Contact profile: %s", partner.name),
            })

        # 2. Deal Created (Contact -> Opportunity / Deal)
        if (old_type == 'lead' or 'type' in vals) and self.type == 'opportunity':
            Journey.register_event({
                'customer_id': partner.id,
                'stage': 'deal',
                'event_type': 'created',
                'record_model': 'crm.lead',
                'record_id': self.id,
                'record_name': self.name,
                'salesperson_id': self.user_id.id if self.user_id else False,
                'team_id': self.team_id.id if self.team_id else False,
                'source_id': self.source_id.id if self.source_id else False,
                'campaign_id': self.campaign_id.id if self.campaign_id else False,
                'amount': self.expected_revenue or 0.0,
                'description': _("Opportunity qualification started: %s", self.name),
            })

        # 3. Deal Won
        curr_is_won = bool(
            getattr(self, 'is_won_deal', False) or
            (self.stage_id.is_won if self.stage_id else False) or
            (self.probability is not None and self.probability >= 100.0)
        )
        if not old_is_won and curr_is_won:
            self._register_deal_won_event()

        # 4. Deal Lost
        if self.probability == 0.0 and (not self.active or vals.get('active') is False):
            self._register_deal_lost_event()

    def _register_deal_won_event(self):
        """Record Deal Won event."""
        self.ensure_one()
        if not self.partner_id:
            return
        Journey = self.env['sgt.customer.journey'].sudo()
        Journey.register_event({
            'customer_id': self.partner_id.id,
            'stage': 'deal',
            'event_type': 'won',
            'record_model': 'crm.lead',
            'record_id': self.id,
            'record_name': self.name,
            'salesperson_id': self.user_id.id if self.user_id else False,
            'team_id': self.team_id.id if self.team_id else False,
            'source_id': self.source_id.id if self.source_id else False,
            'campaign_id': self.campaign_id.id if self.campaign_id else False,
            'amount': self.expected_revenue or 0.0,
            'description': _("Deal won successfully! Value: %s", self.expected_revenue),
        })

    def _register_deal_lost_event(self):
        """Record Deal Lost event."""
        self.ensure_one()
        if not self.partner_id:
            return
        Journey = self.env['sgt.customer.journey'].sudo()
        lost_reason = getattr(self, 'lost_reason_id', None)
        reason_text = lost_reason.name if lost_reason else _("Closed / Lost")
        Journey.register_event({
            'customer_id': self.partner_id.id,
            'stage': 'deal',
            'event_type': 'lost',
            'record_model': 'crm.lead',
            'record_id': self.id,
            'record_name': self.name,
            'salesperson_id': self.user_id.id if self.user_id else False,
            'team_id': self.team_id.id if self.team_id else False,
            'source_id': self.source_id.id if self.source_id else False,
            'campaign_id': self.campaign_id.id if self.campaign_id else False,
            'amount': self.expected_revenue or 0.0,
            'description': _("Deal lost: %s", reason_text),
        })

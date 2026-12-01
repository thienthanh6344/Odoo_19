# -*- coding: utf-8 -*-
from odoo import models, fields, api, _

STAGE_SELECTION = [
    ('lead', 'Lead'),
    ('contact', 'Contact'),
    ('deal', 'Deal'),
    ('sale', 'Sale'),
    ('invoice', 'Invoice'),
    ('repeat_purchase', 'Repeat Purchase'),
]


class ResPartner(models.Model):
    _inherit = 'res.partner'

    journey_ids = fields.One2many(
        comodel_name='sgt.customer.journey',
        inverse_name='customer_id',
        string='Customer Journey Events',
    )
    journey_count = fields.Integer(
        string='Journey Events Count',
        compute='_compute_journey_metrics',
        store=True,
    )
    journey_stage = fields.Selection(
        selection=STAGE_SELECTION,
        string='Current Journey Stage',
        compute='_compute_journey_metrics',
        store=True,
        help="Latest recorded journey milestone stage for this customer.",
    )
    journey_first_contact = fields.Datetime(
        string='First Contact Date',
        compute='_compute_journey_metrics',
        store=True,
        help="Date of the earliest event recorded in the customer journey.",
    )
    journey_last_activity = fields.Datetime(
        string='Last Activity Date',
        compute='_compute_journey_metrics',
        store=True,
        help="Date of the latest event recorded in the customer journey.",
    )
    repeat_purchase_count = fields.Integer(
        string='Repeat Purchases',
        compute='_compute_journey_metrics',
        store=True,
        help="Number of repeat purchases completed beyond the first initial sale.",
    )
    journey_total_duration_days = fields.Float(
        string='Journey Duration (Days)',
        compute='_compute_journey_metrics',
        store=True,
        digits=(16, 2),
        help="Total days elapsed between first contact and latest customer interaction.",
    )
    journey_total_duration_display = fields.Char(
        string='Journey Duration Display',
        compute='_compute_journey_duration_display',
    )

    @api.depends('journey_ids', 'journey_ids.datetime', 'journey_ids.stage', 'journey_ids.is_repeat_purchase')
    def _compute_journey_metrics(self):
        for partner in self:
            events = partner.journey_ids.sorted(key=lambda r: (r.datetime or fields.Datetime.now(), r.id))
            if not events:
                partner.journey_count = 0
                partner.journey_stage = False
                partner.journey_first_contact = False
                partner.journey_last_activity = False
                partner.repeat_purchase_count = 0
                partner.journey_total_duration_days = 0.0
                continue

            partner.journey_count = len(events)
            first_event = events[0]
            last_event = events[-1]

            partner.journey_first_contact = first_event.datetime
            partner.journey_last_activity = last_event.datetime
            partner.journey_stage = last_event.stage

            # Repeat purchases
            repeats = events.filtered(lambda e: e.is_repeat_purchase or (e.purchase_number and e.purchase_number >= 2))
            partner.repeat_purchase_count = len(repeats)

            # Total duration in days
            if first_event.datetime and last_event.datetime:
                diff_sec = (last_event.datetime - first_event.datetime).total_seconds()
                partner.journey_total_duration_days = max(round(diff_sec / 86400.0, 2), 0.0)
            else:
                partner.journey_total_duration_days = 0.0

    @api.depends('journey_total_duration_days')
    def _compute_journey_duration_display(self):
        for partner in self:
            days = partner.journey_total_duration_days or 0.0
            if days <= 0.001:
                partner.journey_total_duration_display = _("New / 0 days")
            elif days < 1.0:
                hours = int(round(days * 24.0))
                partner.journey_total_duration_display = _("%d hours", max(hours, 1))
            else:
                full_days = int(days)
                rem_hours = int(round((days - full_days) * 24.0))
                if rem_hours > 0:
                    partner.journey_total_duration_display = _("%d days %d hrs", full_days, rem_hours)
                else:
                    partner.journey_total_duration_display = _("%d days", full_days)

    def action_view_journey(self):
        """Smart button action to open customer journey events for this partner."""
        self.ensure_one()
        return {
            'type': 'ir.actions.act_window',
            'name': _("Journey Timeline: %s", self.name),
            'res_model': 'sgt.customer.journey',
            'view_mode': 'list,kanban,form,pivot,graph',
            'domain': [('customer_id', '=', self.id)],
            'context': {
                'default_customer_id': self.id,
                'search_default_customer_id': self.id,
            },
            'target': 'current',
        }

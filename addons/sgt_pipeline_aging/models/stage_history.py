# -*- coding: utf-8 -*-
from odoo import models, fields, api, _


class SgtPipelineStageHistory(models.Model):
    _name = 'sgt.pipeline.stage.history'
    _description = 'Pipeline Stage History Log'
    _order = 'entered_date desc, id desc'

    lead_id = fields.Many2one(
        comodel_name='crm.lead',
        string='Opportunity / Lead',
        required=True,
        ondelete='cascade',
        index=True,
    )
    stage_id = fields.Many2one(
        comodel_name='crm.stage',
        string='Stage',
        required=True,
        index=True,
    )
    stage_name = fields.Char(
        related='stage_id.name',
        string='Stage Name',
        store=True,
    )
    user_id = fields.Many2one(
        comodel_name='res.users',
        string='Owner / Salesperson',
        index=True,
    )
    entered_date = fields.Datetime(
        string='Entered Date',
        required=True,
        default=fields.Datetime.now,
        index=True,
    )
    exit_date = fields.Datetime(
        string='Exit Date',
        index=True,
        help="Timestamp when the deal transitioned away from this stage. Null if currently in this stage."
    )
    duration_days = fields.Float(
        string='Days in Stage',
        compute='_compute_duration',
        store=True,
        digits=(16, 1),
        help="Total days spent in this stage (or elapsed days up to now if active)."
    )
    duration_display = fields.Char(
        string='Duration',
        compute='_compute_duration',
    )
    is_current_stage = fields.Boolean(
        string='Current Stage',
        compute='_compute_is_current',
        store=True,
        index=True,
    )
    max_days = fields.Integer(
        related='stage_id.max_days',
        string='Max Days (SLA)',
        readonly=True,
    )
    was_overdue = fields.Boolean(
        string='Exceeded SLA',
        compute='_compute_was_overdue',
        store=True,
    )

    @api.depends('entered_date', 'exit_date')
    def _compute_duration(self):
        now = fields.Datetime.now()
        for rec in self:
            if not rec.entered_date:
                rec.duration_days = 0.0
                rec.duration_display = _("0 days")
                continue

            end = rec.exit_date or now
            diff_sec = (end - rec.entered_date).total_seconds()
            days = max(round(diff_sec / 86400.0, 1), 0.0)
            rec.duration_days = days

            if days < 1.0:
                hours = int(round(days * 24.0))
                rec.duration_display = _("%d hrs", max(hours, 1))
            else:
                rec.duration_display = _("%d days", int(days))

    @api.depends('exit_date', 'lead_id.stage_id', 'stage_id')
    def _compute_is_current(self):
        for rec in self:
            rec.is_current_stage = bool(not rec.exit_date and rec.lead_id and rec.lead_id.stage_id == rec.stage_id)

    @api.depends('duration_days', 'max_days')
    def _compute_was_overdue(self):
        for rec in self:
            rec.was_overdue = bool(rec.max_days and rec.max_days > 0 and rec.duration_days > rec.max_days)

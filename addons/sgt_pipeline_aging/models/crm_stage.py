# -*- coding: utf-8 -*-
from odoo import models, fields, api, _


class CrmStage(models.Model):
    _inherit = 'crm.stage'

    max_days = fields.Integer(
        string='Max Allowed Days (SLA)',
        default=7,
        help="Maximum number of days an active deal should remain in this stage before being flagged as overdue/stagnant. Set to 0 to disable SLA tracking for this stage."
    )
    warning_days = fields.Integer(
        string='Warning Threshold Days',
        default=5,
        help="Number of days in this stage before deal is marked 'At Risk' (yellow warning). Should be less than Max Allowed Days."
    )
    manager_id = fields.Many2one(
        comodel_name='res.users',
        string='Stage Escalation Manager',
        help="Specific Sales Manager to notify and assign escalation activities when a deal stagnates in this stage. If empty, the team leader or user manager is used."
    )
    auto_activity = fields.Boolean(
        string='Auto Create Activity',
        default=True,
        help="Automatically schedule a high-priority follow-up activity for the sales manager when a deal exceeds the stage SLA threshold."
    )
    auto_email = fields.Boolean(
        string='Auto Send Warning Email',
        default=True,
        help="Send an automatic email alert to the Sales Manager and Deal Owner when a deal exceeds stage SLA."
    )
    deal_count = fields.Integer(
        string='Active Deals',
        compute='_compute_stage_deal_stats',
        help="Number of currently active open opportunities in this stage."
    )
    overdue_deal_count = fields.Integer(
        string='Overdue Deals',
        compute='_compute_stage_deal_stats',
        help="Number of currently active opportunities exceeding max allowed days."
    )
    avg_stage_days = fields.Float(
        string='Average Days',
        compute='_compute_stage_deal_stats',
        digits=(16, 1),
        help="Average days spent by active deals in this stage."
    )

    def _compute_stage_deal_stats(self):
        Lead = self.env['crm.lead']
        for stage in self:
            deals = Lead.search([
                ('stage_id', '=', stage.id),
                ('active', '=', True),
                ('probability', '<', 100),
            ])
            stage.deal_count = len(deals)
            if deals:
                overdue = deals.filtered(lambda d: getattr(d, 'is_overdue_stage', False))
                stage.overdue_deal_count = len(overdue)
                ages = [getattr(d, 'age_days', 0) for d in deals]
                stage.avg_stage_days = round(sum(ages) / len(ages), 1) if ages else 0.0
            else:
                stage.overdue_deal_count = 0
                stage.avg_stage_days = 0.0

    @api.onchange('max_days')
    def _onchange_max_days(self):
        if self.max_days and (not self.warning_days or self.warning_days >= self.max_days):
            self.warning_days = max(int(self.max_days * 0.7), 1)

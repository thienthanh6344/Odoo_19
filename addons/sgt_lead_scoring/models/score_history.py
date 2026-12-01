# -*- coding: utf-8 -*-
from odoo import api, fields, models, _


class SgtLeadScoreHistory(models.Model):
    _name = "sgt.lead.score.history"
    _description = "SGT Lead Score History"
    _order = "changed_at desc, id desc"

    lead_id = fields.Many2one("crm.lead", string="Lead / Opportunity", required=True, ondelete="cascade", index=True)
    old_score = fields.Float(string="Old Score", default=0.0, readonly=True)
    new_score = fields.Float(string="New Score", default=0.0, readonly=True)
    old_level = fields.Selection([
        ("cold", "Cold"),
        ("warm", "Warm"),
        ("hot", "Hot"),
    ], string="Old Level", readonly=True)
    new_level = fields.Selection([
        ("cold", "Cold"),
        ("warm", "Warm"),
        ("hot", "Hot"),
    ], string="New Level", readonly=True)
    change_amount = fields.Float(string="Change Amount", compute="_compute_change_amount", store=True)
    change_reason = fields.Text(string="Change Reason", readonly=True)
    changed_at = fields.Datetime(string="Changed At", default=fields.Datetime.now, readonly=True, index=True)
    changed_by = fields.Many2one("res.users", string="Changed By", default=lambda self: self.env.user, readonly=True)

    @api.depends("old_score", "new_score")
    def _compute_change_amount(self):
        for rec in self:
            rec.change_amount = round(rec.new_score - rec.old_score, 1)

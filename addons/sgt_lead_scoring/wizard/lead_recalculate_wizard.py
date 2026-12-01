# -*- coding: utf-8 -*-
import logging
from odoo import api, fields, models, _

_logger = logging.getLogger(__name__)


class SgtLeadRecalculateWizard(models.TransientModel):
    _name = "sgt.lead.recalculate.wizard"
    _description = "Recalculate All CRM Lead Scores"

    scope = fields.Selection([
        ("active", "Active Leads / Opportunities Only"),
        ("all", "All Leads (including Won/Lost)"),
    ], string="Scope", default="active", required=True)

    batch_size = fields.Integer(string="Batch Size", default=100, required=True)

    def action_recalculate(self):
        """Batch recompute lead scores safely."""
        domain = [("type", "in", ["lead", "opportunity"])]
        if self.scope == "active":
            domain.append(("active", "=", True))

        lead_ids = self.env["crm.lead"].search(domain).ids
        total = len(lead_ids)
        batch_sz = max(10, min(self.batch_size, 500))

        processed = 0
        for i in range(0, total, batch_sz):
            batch = self.env["crm.lead"].browse(lead_ids[i:i + batch_sz])
            batch._sgt_compute_lead_score(reason="Batch recalculation via Admin Wizard")
            processed += len(batch)

        return {
            "type": "ir.actions.client",
            "tag": "display_notification",
            "params": {
                "title": _("Recalculation Complete"),
                "message": _("Successfully recalculated lead scores for %d leads.") % processed,
                "type": "success",
                "sticky": False,
            },
        }

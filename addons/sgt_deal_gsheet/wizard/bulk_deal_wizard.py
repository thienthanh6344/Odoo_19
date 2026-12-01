# -*- coding: utf-8 -*-
import logging
from odoo import models

_logger = logging.getLogger(__name__)


class SgtBulkDealWizard(models.TransientModel):
    _inherit = "sgt.bulk.deal.wizard"

    def action_create_deals(self):
        """
        Extend bulk deal creation to automatically log created deals to Google Sheet.
        FAILURE ISOLATION GUARANTEE: Even if Google Sheet connection fails, deals are created safely!
        """
        res = super().action_create_deals()
        try:
            domain = res.get("domain") or []
            lead_ids = []
            for item in domain:
                if isinstance(item, (list, tuple)) and len(item) == 3 and item[0] == "id" and item[1] == "in":
                    lead_ids = item[2]
                    break
            if lead_ids:
                leads = self.env["crm.lead"].browse(lead_ids).exists()
                if leads:
                    _logger.info("Task 13: Enqueuing %d Deals created via Bulk Wizard for Google Sheet sync", len(leads))
                    self.env["sgt.deal.gsheet.queue"]._enqueue_leads(leads, sync_type="wizard")
        except Exception as e:
            _logger.exception("Task 13: Exception enqueuing deals from Bulk Wizard: %s", e)

        return res

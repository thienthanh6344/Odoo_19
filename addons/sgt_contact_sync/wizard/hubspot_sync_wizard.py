# -*- coding: utf-8 -*-
from odoo import _, fields, models


class SgtHubSpotSyncWizard(models.TransientModel):
    _name = "sgt.hubspot.sync.wizard"
    _description = "SGT HubSpot Contact Sync Wizard"

    sync_mode = fields.Selection(
        [
            ("incremental", "Incremental Sync (Only modified since last sync)"),
            ("full", "Full Sync (Fetch all contacts)"),
        ],
        string="Sync Mode",
        default="incremental",
        required=True,
    )
    token_override = fields.Char(
        string="HubSpot Access Token (Override)",
        help="Leave blank to use the configured token from system parameters / environment.",
    )
    result_message = fields.Text(string="Result", readonly=True)

    def action_run_sync(self):
        self.ensure_one()
        service = self.env["sgt.hubspot.sync.service"]
        force_full = (self.sync_mode == "full")
        stats = service.sync_contacts(
            force_full=force_full,
            token_override=self.token_override or None,
        )

        msg = stats.get("message", "Sync finished.")
        self.write({"result_message": msg})

        level = "success" if stats.get("success") and stats.get("errors", 0) == 0 else ("warning" if stats.get("created", 0) > 0 or stats.get("updated", 0) > 0 else "danger")

        return {
            "type": "ir.actions.client",
            "tag": "display_notification",
            "params": {
                "title": _("HubSpot Contact Sync"),
                "message": msg,
                "type": level,
                "sticky": False,
            },
        }

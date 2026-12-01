# -*- coding: utf-8 -*-
import logging
from odoo import _, api, fields, models

_logger = logging.getLogger(__name__)

SYNCABLE_CONTACT_FIELDS = {"name", "x_firstname", "x_lastname", "phone", "mobile", "email", "function", "website"}


class ResPartner(models.Model):
    _inherit = "res.partner"

    x_firstname = fields.Char(
        string="First Name",
        help="First name synchronized from HubSpot or external sources",
    )
    x_lastname = fields.Char(
        string="Last Name",
        help="Last name synchronized from HubSpot or external sources",
    )
    mobile = fields.Char(
        string="Mobile",
        help="Mobile phone number synchronized from HubSpot or external sources",
    )

    # Task 18 Bidirectional Sync Fields
    x_hubspot_sync_status = fields.Selection(
        [
            ("pending", "Pending"),
            ("success", "Synchronized"),
            ("failed", "Failed"),
            ("conflict", "Conflict Review"),
        ],
        string="HubSpot Sync Status",
        default="pending",
        copy=False,
    )
    x_hubspot_sync_date = fields.Datetime(
        string="HubSpot Sync Date",
        readonly=True,
        copy=False,
    )
    x_hubspot_sync_error = fields.Text(
        string="HubSpot Sync Error",
        readonly=True,
        copy=False,
    )
    x_hubspot_last_synced_hash = fields.Char(
        string="HubSpot Synced Hash",
        copy=False,
        readonly=True,
    )

    conflict_ids = fields.One2many(
        "sgt.hubspot.contact.conflict",
        "partner_id",
        string="HubSpot Conflicts",
    )
    conflict_count = fields.Integer(
        string="Pending Conflicts",
        compute="_compute_conflict_count",
    )

    def _compute_conflict_count(self):
        for partner in self:
            partner.conflict_count = len(partner.conflict_ids.filtered(lambda c: c.state == "pending"))

    def action_view_conflicts(self):
        """Open the conflict records associated with this partner."""
        self.ensure_one()
        return {
            "name": _("HubSpot Contact Conflicts"),
            "type": "ir.actions.act_window",
            "res_model": "sgt.hubspot.contact.conflict",
            "view_mode": "list,form",
            "domain": [("partner_id", "=", self.id)],
            "context": {"default_partner_id": self.id},
        }

    def action_sync_to_hubspot(self):
        """Manually trigger Outbound Contact sync to HubSpot."""
        self.ensure_one()
        res = self.env["sgt.hubspot.bidirectional.service"].outbound_sync_contact(self, force=True)
        if res.get("success"):
            cid = res.get("contact_id") or self.x_hubspot_contact_id
            return {
                "type": "ir.actions.client",
                "tag": "display_notification",
                "params": {
                    "title": _("HubSpot Contact Sync"),
                    "message": _("Contact synchronized successfully to HubSpot.\nHubSpot ID: %s") % cid,
                    "type": "success",
                    "sticky": False,
                },
            }
        else:
            return {
                "type": "ir.actions.client",
                "tag": "display_notification",
                "params": {
                    "title": _("HubSpot Contact Sync Failed"),
                    "message": res.get("error") or _("Synchronization to HubSpot failed."),
                    "type": "danger",
                    "sticky": True,
                },
            }

    def action_retry_hubspot_sync(self):
        """Retry synchronization for failed contact."""
        return self.action_sync_to_hubspot()

    @api.model_create_multi
    def create(self, vals_list):
        vals_list = [dict(v) for v in vals_list]
        for v in vals_list:
            if "x_hubspot_sync_status" not in v:
                v["x_hubspot_sync_status"] = "pending"
        partners = super().create(vals_list)

        # Anti-Loop & Auto-sync check
        if not self.env.context.get("no_hubspot_sync"):
            auto_sync = self.env["ir.config_parameter"].sudo().get_param("sgt_hubspot.auto_sync_contact", "True").lower() in ("true", "1", "yes")
            if auto_sync:
                for partner in partners:
                    try:
                        self.env["sgt.hubspot.bidirectional.service"].outbound_sync_contact(partner)
                    except Exception as e:
                        _logger.error("[HubSpot Contact Sync] Error during create for Partner #%d: %s", partner.id, e)
        return partners

    def write(self, vals):
        res = super().write(vals)

        # Anti-Loop & Auto-sync check
        if SYNCABLE_CONTACT_FIELDS.intersection(vals.keys()) and not self.env.context.get("no_hubspot_sync"):
            auto_sync = self.env["ir.config_parameter"].sudo().get_param("sgt_hubspot.auto_sync_contact", "True").lower() in ("true", "1", "yes")
            if auto_sync:
                for partner in self:
                    try:
                        self.env["sgt.hubspot.bidirectional.service"].outbound_sync_contact(partner)
                    except Exception as e:
                        _logger.error("[HubSpot Contact Sync] Error during write for Partner #%d: %s", partner.id, e)
        return res

# -*- coding: utf-8 -*-
"""HubSpot Contact Conflict Model for Task 18 Bidirectional Sync."""

import logging
from odoo import _, api, fields, models
from odoo.exceptions import UserError

_logger = logging.getLogger(__name__)


class SgtHubSpotContactConflict(models.Model):
    _name = "sgt.hubspot.contact.conflict"
    _description = "HubSpot Contact Data Conflict"
    _order = "conflict_date desc, id desc"

    name = fields.Char(
        string="Reference",
        required=True,
        copy=False,
        readonly=True,
        default=lambda self: self.env["ir.sequence"].next_by_code("sgt.hubspot.contact.conflict") or _("New Conflict"),
    )
    partner_id = fields.Many2one(
        "res.partner",
        string="Contact (Odoo)",
        required=True,
        ondelete="cascade",
        index=True,
    )
    hubspot_contact_id = fields.Char(
        string="HubSpot Contact ID",
        index=True,
    )
    field_name = fields.Char(
        string="Field Name",
        required=True,
        index=True,
    )
    field_label = fields.Char(
        string="Field Label",
    )
    odoo_value = fields.Text(
        string="Odoo Value",
    )
    hubspot_value = fields.Text(
        string="HubSpot Value",
    )
    odoo_write_date = fields.Datetime(
        string="Odoo Modified Date",
    )
    hubspot_write_date = fields.Datetime(
        string="HubSpot Modified Date",
    )
    conflict_date = fields.Datetime(
        string="Conflict Detected At",
        default=fields.Datetime.now,
        readonly=True,
    )
    strategy_used = fields.Selection(
        [
            ("last_updated_wins", "Last Updated Wins"),
            ("hubspot_master", "HubSpot Master"),
            ("odoo_master", "Odoo Master"),
            ("field_level", "Field-level Ownership"),
            ("manual", "Manual Review"),
        ],
        string="Strategy",
        default="manual",
    )
    state = fields.Selection(
        [
            ("pending", "Pending"),
            ("resolved_odoo", "Resolved (Odoo Wins)"),
            ("resolved_hubspot", "Resolved (HubSpot Wins)"),
            ("ignored", "Ignored"),
        ],
        string="Status",
        default="pending",
        index=True,
    )
    resolution_notes = fields.Text(
        string="Resolution Notes",
    )

    def action_resolve_odoo_wins(self):
        """Resolve conflict by declaring Odoo value as winner and pushing it to HubSpot."""
        for rec in self:
            if rec.state != "pending":
                continue
            _logger.info("[HubSpot Conflict] Resolving conflict #%d: Odoo wins for field '%s'", rec.id, rec.field_name)
            # Push Odoo partner to HubSpot
            self.env["sgt.hubspot.bidirectional.service"].outbound_sync_contact(rec.partner_id, force=True)
            rec.write({
                "state": "resolved_odoo",
                "resolution_notes": _("Manual resolution: Odoo value ('%s') applied to HubSpot.") % (rec.odoo_value or ""),
            })
            remaining = self.search_count([("partner_id", "=", rec.partner_id.id), ("state", "=", "pending"), ("id", "!=", rec.id)])
            if remaining == 0 and rec.partner_id.x_hubspot_sync_status == "conflict":
                rec.partner_id.with_context(no_hubspot_sync=True).write({"x_hubspot_sync_status": "success"})
        return {
            "type": "ir.actions.client",
            "tag": "display_notification",
            "params": {
                "title": _("Conflict Resolved"),
                "message": _("Odoo value applied and synchronized to HubSpot successfully."),
                "type": "success",
                "sticky": False,
            },
        }

    def action_resolve_hubspot_wins(self):
        """Resolve conflict by declaring HubSpot value as winner and applying it to Odoo."""
        for rec in self:
            if rec.state != "pending":
                continue
            _logger.info("[HubSpot Conflict] Resolving conflict #%d: HubSpot wins for field '%s'", rec.id, rec.field_name)
            # Update Odoo partner field safely with anti-loop context
            partner = rec.partner_id.with_context(no_hubspot_sync=True)
            update_val = rec.hubspot_value or False

            # Convert types if necessary
            if rec.field_name in partner._fields:
                field_obj = partner._fields[rec.field_name]
                if field_obj.type == "boolean":
                    update_val = bool(update_val and str(update_val).lower() in ("true", "1", "yes"))

            partner.write({rec.field_name: update_val})
            partner.x_hubspot_last_synced_hash = self.env["sgt.hubspot.bidirectional.service"]._compute_partner_hash(partner)

            rec.write({
                "state": "resolved_hubspot",
                "resolution_notes": _("Manual resolution: HubSpot value ('%s') applied to Odoo.") % (rec.hubspot_value or ""),
            })
            remaining = self.search_count([("partner_id", "=", partner.id), ("state", "=", "pending"), ("id", "!=", rec.id)])
            if remaining == 0 and partner.x_hubspot_sync_status == "conflict":
                partner.write({"x_hubspot_sync_status": "success"})
        return {
            "type": "ir.actions.client",
            "tag": "display_notification",
            "params": {
                "title": _("Conflict Resolved"),
                "message": _("HubSpot value applied to Odoo Contact successfully."),
                "type": "success",
                "sticky": False,
            },
        }

    def action_ignore(self):
        """Mark conflict as ignored without updating either system."""
        for rec in self:
            rec.write({
                "state": "ignored",
                "resolution_notes": _("Conflict dismissed by user."),
            })
            remaining = self.search_count([("partner_id", "=", rec.partner_id.id), ("state", "=", "pending"), ("id", "!=", rec.id)])
            if remaining == 0 and rec.partner_id.x_hubspot_sync_status == "conflict":
                rec.partner_id.with_context(no_hubspot_sync=True).write({"x_hubspot_sync_status": "success"})
        return {
            "type": "ir.actions.client",
            "tag": "display_notification",
            "params": {
                "title": _("Conflict Ignored"),
                "message": _("Conflict has been dismissed."),
                "type": "info",
                "sticky": False,
            },
        }

    def action_apply_odoo(self):
        """Alias for action_resolve_odoo_wins."""
        return self.action_resolve_odoo_wins()

    def action_apply_hubspot(self):
        """Alias for action_resolve_hubspot_wins."""
        return self.action_resolve_hubspot_wins()

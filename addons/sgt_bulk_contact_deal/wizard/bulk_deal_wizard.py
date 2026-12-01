from odoo import _, api, fields, models
from odoo.exceptions import UserError, ValidationError


class SgtBulkDealWizard(models.TransientModel):
    _name = "sgt.bulk.deal.wizard"
    _description = "Create Deals from selected Contacts"

    partner_ids = fields.Many2many("res.partner", string="Selected Contacts", required=True)
    deal_name = fields.Char(string="Deal Name", required=True)
    amount = fields.Monetary(string="Amount", required=True, currency_field="currency_id")
    currency_id = fields.Many2one(
        "res.currency",
        default=lambda self: self.env.company.currency_id,
        required=True,
        readonly=True,
    )
    notes = fields.Text(string="Notes")
    event = fields.Char(string="Event", required=True)
    event_location = fields.Char(string="Event Location", required=True)
    source_id = fields.Many2one(
        "utm.source",
        string="Source",
        required=True,
        default=lambda self: self.env.ref("sgt_bulk_contact_deal.source_bulk_contacts").id,
    )

    @api.model
    def action_open_from_contacts(self):
        selected_ids = self.env.context.get("active_ids") or []
        if not selected_ids:
            raise UserError(_("Select at least one Contact first."))
        partners = self.env["res.partner"].browse(selected_ids).exists()
        if len(partners) != len(set(selected_ids)):
            raise UserError(_("Some selected Contacts no longer exist. Refresh the list and try again."))
        return {
            "type": "ir.actions.act_window",
            "name": _("Create Deals from Contacts"),
            "res_model": self._name,
            "view_mode": "form",
            "views": [(self.env.ref("sgt_bulk_contact_deal.view_bulk_deal_wizard_form").id, "form")],
            "target": "new",
            "context": {"default_partner_ids": [(6, 0, partners.ids)]},
        }

    def action_create_deals(self):
        self.ensure_one()
        partners = self.partner_ids.exists()
        if not partners:
            raise UserError(_("Select at least one Contact first."))

        name = (self.deal_name or "").strip()
        event = (self.event or "").strip()
        location = (self.event_location or "").strip()
        if not name or not event or not location:
            raise ValidationError(_("Deal Name, Event and Event Location are required."))
        if self.amount < 0:
            raise ValidationError(_("Amount cannot be negative."))

        # Validate the entire batch before writing any Deals.
        duplicates = self.env["crm.lead"].sudo().search([
            ("type", "=", "opportunity"),
            ("partner_id", "in", partners.ids),
            ("sgt_event", "=", event),
        ])
        if duplicates:
            names = ", ".join(sorted(set(duplicates.mapped("partner_id.name"))))
            raise UserError(
                _("A Deal for this Event already exists for: %s. No Deals were created.") % names
            )

        leads = self.env["crm.lead"]
        for partner in partners:
            values = {
                "name": name,
                "type": "opportunity",
                "partner_id": partner.id,
                "expected_revenue": self.amount,
                "description": self.notes or False,
                "sgt_event": event,
                "sgt_event_location": location,
                "source_id": self.source_id.id,
            }
            # The existing database also displays its custom x_notes field.
            if "x_notes" in self.env["crm.lead"]._fields:
                values["x_notes"] = self.notes or False
            leads |= self.env["crm.lead"].create(values)

        return {
            "type": "ir.actions.act_window",
            "name": _("Deals just created"),
            "res_model": "crm.lead",
            "view_mode": "list,form",
            "domain": [("id", "in", leads.ids)],
            "context": {"default_type": "opportunity"},
            "target": "current",
        }

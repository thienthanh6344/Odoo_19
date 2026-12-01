import logging

from odoo import _, api, fields, models
from odoo.exceptions import UserError, ValidationError
from odoo.osv import expression


_logger = logging.getLogger(__name__)

# These field names were verified in the current Odoo database.  The module
# always checks the runtime model before using them, so it remains safe if one
# of the optional fields comes from an uninstalled custom addon.
_EVENT_FIELD_CANDIDATES = (
    ("x_event", "x_event_location"),
    ("sgt_event", "sgt_event_location"),
)
_TEXT_FIELD_TYPES = {"char", "text", "html"}


class SgtBulkDealCreateWizard(models.TransientModel):
    _name = "sgt.bulk.deal.create.wizard"
    _description = "Create CRM Deals from selected Contacts"

    partner_ids = fields.Many2many(
        "res.partner",
        string="Selected Contacts",
        required=True,
        readonly=True,
    )
    deal_name = fields.Char(string="Deal Name", required=True)
    amount = fields.Monetary(
        string="Expected Revenue",
        required=True,
        default=0.0,
        currency_field="currency_id",
    )
    currency_id = fields.Many2one(
        "res.currency",
        string="Currency",
        required=True,
        readonly=True,
        default=lambda self: self.env.company.currency_id,
    )
    notes = fields.Text(string="Notes")
    event = fields.Char(string="Event", required=True)
    event_location = fields.Char(string="Event Location")
    source_id = fields.Many2one("utm.source", string="Source")

    @api.model
    def action_open_from_contacts(self):
        """Open the wizard for precisely the Contacts selected in list view."""
        active_model = self.env.context.get("active_model")
        if active_model and active_model != "res.partner":
            raise UserError(_("This action is available only from Contacts."))

        active_ids = list(dict.fromkeys(self.env.context.get("active_ids") or []))
        if not active_ids:
            raise UserError(_("Select at least one Contact first."))

        partners = self.env["res.partner"].browse(active_ids).exists()
        if len(partners) != len(active_ids):
            raise UserError(
                _(
                    "One or more selected Contacts no longer exist. Refresh the "
                    "list and try again."
                )
            )

        _logger.info(
            "Bulk deal wizard opened for %s selected Contacts: %s",
            len(partners),
            partners.ids,
        )
        return {
            "type": "ir.actions.act_window",
            "name": _("Create Deals from Contacts"),
            "res_model": self._name,
            "view_mode": "form",
            "views": [
                (
                    self.env.ref(
                        "sgt_bulk_deal.view_sgt_bulk_deal_create_wizard_form"
                    ).id,
                    "form",
                )
            ],
            "target": "new",
            "context": dict(
                self.env.context,
                default_partner_ids=[(6, 0, partners.ids)],
            ),
        }

    def _supported_event_fields(self):
        """Return existing text Event and Event Location fields on crm.lead.

        The database can contain fields supplied by other custom modules.  No
        candidate is accessed until its presence and type have been checked.
        """
        lead_fields = self.env["crm.lead"]._fields
        event_fields = []
        location_fields = []
        for event_field_name, location_field_name in _EVENT_FIELD_CANDIDATES:
            event_field = lead_fields.get(event_field_name)
            if event_field and event_field.type in _TEXT_FIELD_TYPES:
                event_fields.append(event_field_name)

            location_field = lead_fields.get(location_field_name)
            if location_field and location_field.type in _TEXT_FIELD_TYPES:
                location_fields.append(location_field_name)

        return event_fields, location_fields

    def _duplicate_leads(self, partners, event_name, event_fields):
        """Find existing opportunities with the same Contact and Event."""
        event_domain = expression.OR(
            [[(field_name, "=", event_name)] for field_name in event_fields]
        )
        domain = expression.AND(
            [
                [
                    ("type", "=", "opportunity"),
                    ("partner_id", "in", partners.ids),
                ],
                event_domain,
            ]
        )
        return self.env["crm.lead"].sudo().search(domain)

    def _deal_values(self, partner, event_fields, location_fields):
        """Build values using only CRM fields available in this database."""
        lead_fields = self.env["crm.lead"]._fields
        partner_name = (partner.display_name or partner.name or str(partner.id)).strip()
        values = {
            "name": "%s - %s" % (self.deal_name.strip(), partner_name),
            "partner_id": partner.id,
            "type": "opportunity",
        }

        if "expected_revenue" in lead_fields:
            values["expected_revenue"] = self.amount
        if "description" in lead_fields:
            values["description"] = self.notes or False
        if self.source_id and "source_id" in lead_fields:
            values["source_id"] = self.source_id.id

        for field_name in event_fields:
            values[field_name] = self.event.strip()
        for field_name in location_fields:
            values[field_name] = (self.event_location or "").strip() or False

        return values

    def _created_deals_action(self, leads):
        return {
            "type": "ir.actions.act_window",
            "name": _("Deals just created"),
            "res_model": "crm.lead",
            "view_mode": "list,form",
            "domain": [("id", "in", leads.ids)],
            "context": {"default_type": "opportunity"},
            "target": "current",
        }

    def action_create_deals(self):
        self.ensure_one()
        partners = self.partner_ids.exists()
        if not partners:
            raise UserError(_("Select at least one Contact first."))

        deal_name = (self.deal_name or "").strip()
        event_name = (self.event or "").strip()
        if not deal_name or not event_name:
            raise ValidationError(_("Deal Name and Event are required."))
        if self.amount < 0:
            raise ValidationError(_("Expected Revenue cannot be negative."))

        event_fields, location_fields = self._supported_event_fields()
        if not event_fields:
            _logger.error(
                "Bulk deal creation stopped: no supported CRM Event field is "
                "available. Checked candidates: %s",
                [candidate[0] for candidate in _EVENT_FIELD_CANDIDATES],
            )
            raise UserError(
                _(
                    "No supported Event field is available on CRM Opportunities. "
                    "A Deal cannot be created safely because duplicate checking "
                    "uses Contact and Event."
                )
            )

        duplicates = self._duplicate_leads(partners, event_name, event_fields)
        duplicate_partner_ids = set(duplicates.mapped("partner_id").ids)
        skipped_partners = partners.filtered(lambda partner: partner.id in duplicate_partner_ids)
        partners_to_create = partners - skipped_partners

        for partner in skipped_partners:
            _logger.info(
                "Bulk deal skipped duplicate: Contact %s (ID %s), Event %r",
                partner.display_name,
                partner.id,
                event_name,
            )

        if not partners_to_create:
            raise UserError(
                _(
                    "No Deals were created. Every selected Contact already has an "
                    "Opportunity for Event '%s'."
                )
                % event_name
            )

        _logger.info(
            "Bulk deal creation requested for %s Contacts; %s duplicate Contacts "
            "will be skipped.",
            len(partners),
            len(skipped_partners),
        )

        leads = self.env["crm.lead"]
        for partner in partners_to_create:
            try:
                lead = self.env["crm.lead"].create(
                    self._deal_values(partner, event_fields, location_fields)
                )
            except (UserError, ValidationError) as error:
                _logger.exception(
                    "Bulk deal creation failed for Contact %s (ID %s)",
                    partner.display_name,
                    partner.id,
                )
                raise UserError(
                    _("Could not create a Deal for Contact '%s': %s")
                    % (partner.display_name, error)
                ) from error

            leads |= lead
            _logger.info(
                "Bulk deal created: Deal ID %s for Contact %s (ID %s)",
                lead.id,
                partner.display_name,
                partner.id,
            )

        message = _("Created %s Deal(s).") % len(leads)
        notification_type = "success"
        if skipped_partners:
            message += " " + _(
                "Skipped %s Contact(s) because an Opportunity already exists "
                "for Event '%s'."
            ) % (len(skipped_partners), event_name)
            notification_type = "warning"

        # Odoo's display_notification client action supports ``next``.  It
        # shows the result, then opens only the newly created opportunities.
        return {
            "type": "ir.actions.client",
            "tag": "display_notification",
            "params": {
                "title": _("Bulk deal creation"),
                "message": message,
                "type": notification_type,
                "sticky": bool(skipped_partners),
                "next": self._created_deals_action(leads),
            },
        }

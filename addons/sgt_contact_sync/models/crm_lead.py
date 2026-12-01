import json
import logging

from odoo import _, api, fields, models
from odoo.exceptions import AccessError, UserError, ValidationError


_logger = logging.getLogger(__name__)

CUSTOM_FIELD_MAP = {
    "x_firstname": "x_custome_fields_firstname",
    "x_lastname": "x_custome_fields_lastname",
    "x_mobilephone": "x_custome_fields_mobilephone",
    "x_jobtitle": "x_custome_fields_jobtitle",
    "x_website": "x_website",
    "x_salutation": "x_custome_fields_salutation",
    "x_country": "x_custome_fields_sgt_country",
    "x_getfly_id": "x_id",
    "x_notes": "x_custome_fields_notes",
    "x_product_category": "x_custome_fields_product_category",
    "x_product_details": "x_custome_fields_product_details",
    "x_fb_industry": "x_custome_fields_fb_industry",
    "x_url_zalo_group": "x_custome_fields_url_zalo_group",
    "x_url_whatsapp_group": "x_custome_fields_url_whatsapp_group",
    "x_url_fb_profile": "x_custome_fields_url_fb_profile",
    "x_type_contact": "x_custome_fields_type_contact",
    "BD": "x_expo",
    "x_event": "x_custome_fields_event",
    "x_event_location": "x_custome_fields_event_location",
    "x_email_report": "x_custome_fields_email_report",
}


class CrmLead(models.Model):
    _inherit = "crm.lead"

    mobile = fields.Char(copy=False)

    # 20 trường tùy chỉnh Task 7
    x_firstname = fields.Char("First Name")
    x_lastname = fields.Char("Last Name")
    x_mobilephone = fields.Char("Mobile Phone")
    x_jobtitle = fields.Char("Job Title")
    x_website = fields.Char("Website")
    x_salutation = fields.Char("Salutation")
    x_country = fields.Char("Country")
    x_getfly_id = fields.Char("Getfly ID")
    x_notes = fields.Text("Notes")
    x_product_category = fields.Char("Product Category")
    x_product_details = fields.Text("Product Details")
    x_fb_industry = fields.Char("FB Industry")
    x_url_zalo_group = fields.Char("Zalo Group URL")
    x_url_whatsapp_group = fields.Char("WhatsApp Group URL")
    x_url_fb_profile = fields.Char("FB Profile URL")
    x_type_contact = fields.Char("Type Contact")
    BD = fields.Char("BD")
    x_event = fields.Char("Event")
    x_event_location = fields.Char("Event Location")
    x_email_report = fields.Char("Email Report")

    # Task 17: HubSpot Deal Sync Fields
    x_hubspot_deal_id = fields.Char(
        string="HubSpot Deal ID",
        copy=False,
        index=True,
        help="HubSpot CRM Deal ID",
    )
    x_hubspot_sync_status = fields.Selection(
        [
            ("pending", "Pending"),
            ("success", "Success"),
            ("failed", "Failed"),
        ],
        string="HubSpot Sync Status",
        default="pending",
        copy=False,
        index=True,
        help="Status of synchronization with HubSpot CRM Deals",
    )
    x_hubspot_sync_date = fields.Datetime(
        string="HubSpot Sync Date",
        copy=False,
        readonly=True,
        help="Last successful synchronization timestamp with HubSpot",
    )
    x_hubspot_sync_error = fields.Text(
        string="HubSpot Sync Error",
        copy=False,
        readonly=True,
        help="Last synchronization error details",
    )
    sync_log_ids = fields.One2many(
        "sgt.contact.sync.log",
        "lead_id",
        string="Contact Sync Attempts",
    )
    remote_sync_state = fields.Selection(
        [
            ("not_synced", "Not synchronized"),
            ("success", "Synchronized"),
            ("error", "Needs retry"),
        ],
        default="not_synced",
        copy=False,
        readonly=True,
    )
    remote_sync_last_attempt = fields.Datetime(copy=False, readonly=True)
    remote_sync_last_error = fields.Text(copy=False, readonly=True)
    remote_partner_id = fields.Integer(copy=False, readonly=True)

    def _partner_values_from_lead(self):
        self.ensure_one()
        partner_name = (self.contact_name or self.name or "").strip()
        phone = (self.phone or self.x_mobilephone or self.mobile or "").strip()
        missing = []

        if not partner_name:
            missing.append(_("Contact Name or Lead Title"))
        if not phone:
            missing.append(_("Phone"))
        if missing:
            raise UserError(
                _("Cannot synchronize because these fields are missing: %s.")
                % ", ".join(missing)
            )

        if not self.phone and phone:
            self.sudo().write({"phone": phone})

        values = {"name": partner_name, "phone": phone}
        mobile = (self.mobile or "").strip()
        email = (self.email_from or "").strip()

        if mobile and "mobile" in self.env["res.partner"]._fields:
            values["mobile"] = mobile
        if email and "email" in self.env["res.partner"]._fields:
            values["email"] = email

        return values

    def _upsert_local_partner(self, partner_values):
        self.ensure_one()
        partners = self.env["res.partner"].with_context(active_test=False).search(
            [("phone", "=", partner_values["phone"])],
            limit=2,
        )

        if len(partners) > 1:
            raise UserError(
                _(
                    "Odoo 1 has more than one Contact with this phone number; "
                    "synchronization is ambiguous."
                )
            )

        if partners:
            partners.write(partner_values)
            return partners, False

        return self.env["res.partner"].create(partner_values), True

    @staticmethod
    def _notification(message, level="danger", sticky=True):
        return {
            "type": "ir.actions.client",
            "tag": "display_notification",
            "params": {
                "title": _("Odoo Contact Sync"),
                "message": message,
                "type": level,
                "sticky": sticky,
            },
        }

    def _record_failure(
        self,
        sync_log,
        message,
        local_partner=False,
        remote_config=False,
    ):
        self.ensure_one()
        now = fields.Datetime.now()

        self.sudo().write(
            {
                "remote_sync_state": "error",
                "remote_sync_last_attempt": now,
                "remote_sync_last_error": message,
            }
        )
        sync_log.sudo().write(
            {
                "status": "error",
                "error_message": message,
                "local_partner_id": local_partner.id if local_partner else False,
                "remote_config_id": remote_config.id if remote_config else False,
            }
        )
        return self._notification(message)

    def action_create_contact_odoo1_odoo2(self):
        self.ensure_one()

        try:
            partner_values = self._partner_values_from_lead()
        except (UserError, ValidationError) as error:
            return self._notification(str(error), "warning")

        # Các trường tùy chỉnh chỉ gửi tới Contact ở Odoo 2.
        remote_custom_values = {}
        supported_scalar_types = (
            "char",
            "text",
            "html",
            "integer",
            "float",
            "boolean",
            "date",
            "datetime",
            "selection",
        )
        relational_types = (
            "many2one",
            "many2many",
            "one2many",
            "reference",
            "properties",
        )

        for source_field, target_field in CUSTOM_FIELD_MAP.items():
            if source_field not in self._fields:
                _logger.warning(
                    "Contact sync: Odoo 1 Lead lacks optional field %s",
                    source_field,
                )
                continue

            field = self._fields[source_field]
            ftype = field.type

            if ftype in relational_types:
                _logger.warning(
                    "Contact sync: skip %s -> %s; relational type %s lacks conversion rule",
                    source_field,
                    target_field,
                    ftype,
                )
                continue

            if ftype not in supported_scalar_types:
                _logger.warning(
                    "Contact sync: skip %s -> %s; source type %s is not supported",
                    source_field,
                    target_field,
                    ftype,
                )
                continue

            raw_val = self[source_field]
            if raw_val is False or raw_val is None:
                continue

            if ftype in ("char", "text", "html", "selection"):
                val = str(raw_val).strip()
            elif ftype == "integer":
                val = int(raw_val)
            elif ftype == "float":
                val = float(raw_val)
            elif ftype == "boolean":
                val = bool(raw_val)
            elif ftype == "date":
                val = fields.Date.to_string(raw_val)
            elif ftype == "datetime":
                val = fields.Datetime.to_string(raw_val)
            else:
                val = str(raw_val)

            if val or ftype in ("boolean", "integer", "float"):
                remote_custom_values[target_field] = (ftype, val)

        sync_log = self.env["sgt.contact.sync.log"].sudo().create(
            {
                "lead_id": self.id,
                "payload_json": json.dumps(
                    partner_values,
                    ensure_ascii=False,
                    sort_keys=True,
                ),
            }
        )

        local_partner = self.env["res.partner"]
        try:
            local_partner, local_created = self._upsert_local_partner(
                partner_values
            )
        except (AccessError, UserError, ValidationError) as error:
            return self._record_failure(sync_log, str(error))

        try:
            remote_config = (
                self.env["sgt.remote.odoo"].sudo().get_active_config()
            )
            remote_partner_id, remote_created = (
                remote_config.sync_partner_by_phone(
                    partner_values,
                    remote_custom_values,
                )
            )
        except (AccessError, UserError, ValidationError) as error:
            return self._record_failure(
                sync_log,
                str(error),
                local_partner,
            )

        now = fields.Datetime.now()
        self.sudo().write(
            {
                "remote_sync_state": "success",
                "remote_sync_last_attempt": now,
                "remote_sync_last_error": False,
                "remote_partner_id": remote_partner_id,
            }
        )
        sync_log.sudo().write(
            {
                "status": "success",
                "local_partner_id": local_partner.id,
                "remote_partner_id": remote_partner_id,
                "remote_config_id": remote_config.id,
            }
        )

        local_result = _("created") if local_created else _("updated")
        remote_result = _("created") if remote_created else _("updated")

        return self._notification(
            _("Odoo 1 Contact was %s and Odoo 2 Contact was %s.")
            % (local_result, remote_result),
            "success",
            False,
        )

    def action_sync_to_hubspot(self):
        """Action button to trigger HubSpot Deal sync for this lead."""
        self.ensure_one()
        res = self.env["sgt.hubspot.deal.service"].sync_deal(self)
        if res.get("success"):
            action_name = _("updated") if res.get("action") == "update" else _("created")
            return {
                "type": "ir.actions.client",
                "tag": "display_notification",
                "params": {
                    "title": _("HubSpot Deal Sync"),
                    "message": _("HubSpot Deal %s successfully (ID: %s).") % (action_name, res.get("deal_id")),
                    "type": "success",
                    "sticky": False,
                },
            }
        else:
            return {
                "type": "ir.actions.client",
                "tag": "display_notification",
                "params": {
                    "title": _("HubSpot Deal Sync Failed"),
                    "message": res.get("error") or _("Synchronization to HubSpot failed."),
                    "type": "danger",
                    "sticky": True,
                },
            }

    def action_retry_hubspot_sync(self):
        """Retry synchronization for failed deal."""
        return self.action_sync_to_hubspot()

    def action_open_in_hubspot(self):
        """Open the Deal directly in HubSpot CRM in a new browser tab."""
        self.ensure_one()
        if not self.x_hubspot_deal_id:
            raise UserError(_("This Deal has not been synchronized to HubSpot yet."))
        portal_id = self.env["ir.config_parameter"].sudo().get_param("sgt_hubspot.portal_id", "247485450")
        url = f"https://app-na2.hubspot.com/contacts/{portal_id}/record/0-3/{self.x_hubspot_deal_id}"
        return {
            "type": "ir.actions.act_url",
            "url": url,
            "target": "new",
        }

    @api.model_create_multi
    def create(self, vals_list):
        for v in vals_list:
            if "x_hubspot_sync_status" not in v:
                v["x_hubspot_sync_status"] = "pending"
        leads = super().create(vals_list)

        # Auto sync if enabled and not disabled in context
        if not self.env.context.get("no_hubspot_deal_sync"):
            auto_sync = self.env["ir.config_parameter"].sudo().get_param("sgt_hubspot.auto_sync_deal", "True").lower() in ("true", "1", "yes")
            if auto_sync:
                for lead in leads:
                    try:
                        self.env["sgt.hubspot.deal.service"].sync_deal(lead)
                    except Exception as e:
                        _logger.error("[HubSpot Deal Sync] Failure during create for Lead #%d: %s", lead.id, e)
        return leads

    def write(self, vals):
        res = super().write(vals)
        sync_fields = {"name", "expected_revenue", "stage_id", "user_id", "partner_id", "x_event", "x_event_location"}
        if sync_fields.intersection(vals.keys()) and not self.env.context.get("no_hubspot_deal_sync"):
            auto_sync = self.env["ir.config_parameter"].sudo().get_param("sgt_hubspot.auto_sync_deal", "True").lower() in ("true", "1", "yes")
            if auto_sync:
                for lead in self:
                    if lead.x_hubspot_deal_id:
                        try:
                            self.env["sgt.hubspot.deal.service"].sync_deal(lead)
                        except Exception as e:
                            _logger.error("[HubSpot Deal Sync] Failure during write for Lead #%d: %s", lead.id, e)
        return res

    @api.model
    def cron_process_hubspot_deal_queue(self, batch_size=50):
        """Cron worker to process pending or failed deals."""
        _logger.info("[HubSpot Deal Sync Queue] Starting queue processor...")
        leads = self.search([
            ("x_hubspot_sync_status", "in", ["pending", "failed"]),
        ], limit=batch_size, order="id asc")

        success_count = 0
        fail_count = 0
        for lead in leads:
            try:
                res = self.env["sgt.hubspot.deal.service"].sync_deal(lead)
                if res.get("success"):
                    success_count += 1
                else:
                    fail_count += 1
            except Exception as exc:
                fail_count += 1
                _logger.error("[HubSpot Deal Sync Queue] Error processing Lead #%d: %s", lead.id, exc)
                lead.sudo().write({
                    "x_hubspot_sync_status": "failed",
                    "x_hubspot_sync_error": str(exc),
                })
        _logger.info(
            "[HubSpot Deal Sync Queue] Batch finished. Processed: %d, Success: %d, Failed: %d",
            len(leads), success_count, fail_count
        )
        return {"processed": len(leads), "success": success_count, "failed": fail_count}
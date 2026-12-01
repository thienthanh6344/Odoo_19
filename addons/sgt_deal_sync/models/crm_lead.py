import logging
from odoo import _, api, fields, models
from odoo.exceptions import UserError

_logger = logging.getLogger(__name__)


def _clean_for_xmlrpc(data):
    """Recursively clean data structures to ensure pure primitive Python types for XML-RPC."""
    if data is None or data is False:
        return False
    if data is True:
        return True
    if isinstance(data, (int, float)):
        return data
    if isinstance(data, (str, bytes)):
        if isinstance(data, bytes):
            return data.decode("utf-8", errors="replace")
        return str(data).encode("utf-8", errors="replace").decode("utf-8")
    if isinstance(data, dict):
        return {_clean_for_xmlrpc(k): _clean_for_xmlrpc(v) for k, v in data.items()}
    if isinstance(data, (list, tuple)):
        return [_clean_for_xmlrpc(x) for x in data]
    return str(data).encode("utf-8", errors="replace").decode("utf-8")


class CrmLead(models.Model):
    _inherit = "crm.lead"

    x_deal_id = fields.Char(
        string="Deal ID (NL)",
        copy=False,
        index=True,
        readonly=True,
        help="External identifier for synchronization, formatted as NL{id}",
    )
    deal_sync_state = fields.Selection(
        [
            ("not_synced", "Not Synchronized"),
            ("success", "Synchronized"),
            ("error", "Failed"),
        ],
        string="Odoo 2 Sync State",
        default="not_synced",
        copy=False,
        readonly=True,
        index=True,
        tracking=True,
    )
    deal_sync_last_attempt = fields.Datetime(
        string="Last Deal Sync Attempt",
        copy=False,
        readonly=True,
    )
    deal_sync_last_error = fields.Text(
        string="Last Deal Sync Error",
        copy=False,
        readonly=True,
    )
    deal_sync_retry_count = fields.Integer(
        string="Deal Sync Retry Count",
        default=0,
        copy=False,
        readonly=True,
    )
    remote_deal_id = fields.Integer(
        string="Remote Deal ID (Odoo 2)",
        copy=False,
        readonly=True,
    )
    deal_sync_log_ids = fields.One2many(
        "sgt.deal.sync.log",
        "lead_id",
        string="Deal Sync Logs",
        readonly=True,
    )

    @classmethod
    def _call_remote(cls, remote_config, proxy, method, *args):
        """Invoke XML-RPC method with recursively sanitized arguments."""
        cleaned_args = [_clean_for_xmlrpc(a) for a in args]
        return remote_config._call(proxy, method, *cleaned_args)

    @api.model_create_multi
    def create(self, vals_list):
        leads = super().create(vals_list)
        for lead in leads:
            if not lead.x_deal_id and lead.id:
                lead.sudo().write({"x_deal_id": f"NL{lead.id}"})

        # Non-blocking automatic sync to Odoo 2
        if not self.env.context.get("skip_deal_sync"):
            for lead in leads:
                if getattr(lead, "type", "opportunity") == "opportunity" or not lead.type:
                    lead._sync_deal_to_odoo2(sync_type="auto")
        return leads

    def write(self, vals):
        _logger.info("CRMLEAD WRITE CALLED: %s, vals: %s", self.ids, vals)
        res = super().write(vals)
        if not self.env.context.get("skip_deal_sync"):
            sync_fields = {
                "name", "expected_revenue", "partner_id", "description",
                "sgt_event", "x_event", "sgt_event_location", "x_event_location",
                "phone", "email_from", "x_notes", "stage_id", "user_id",
                "x_social_platform", "x_social_profile_name", "x_social_profile_url",
                "x_social_post_url", "x_social_page_url", "x_social_post_text",
            }
            if any(f in vals for f in sync_fields):
                for lead in self:
                    if getattr(lead, "type", "opportunity") == "opportunity" or not lead.type:
                        lead.with_context(skip_deal_sync=True)._sync_deal_to_odoo2(sync_type="auto")
        return res

    def _ensure_remote_lead_fields(self, remote_config, object_proxy, user_id):
        """Ensure required fields (x_deal_id, x_event, x_event_location) exist on remote crm.lead."""
        required_fields = [
            ("x_deal_id", "char", "Deal ID (Odoo 1)"),
            ("x_event", "char", "Event"),
            ("x_event_location", "char", "Event Location"),
        ]
        try:
            remote_fields = self._call_remote(
                remote_config,
                object_proxy,
                "execute_kw",
                remote_config.database,
                user_id,
                remote_config.password,
                "crm.lead",
                "fields_get",
                [[f[0] for f in required_fields]],
                {"attributes": ["type"]},
            )
            model_ids = None
            for field_name, field_type, field_label in required_fields:
                if field_name not in remote_fields:
                    if model_ids is None:
                        model_ids = self._call_remote(
                            remote_config,
                            object_proxy,
                            "execute_kw",
                            remote_config.database,
                            user_id,
                            remote_config.password,
                            "ir.model",
                            "search",
                            [[("model", "=", "crm.lead")]],
                        )
                    if model_ids:
                        self._call_remote(
                            remote_config,
                            object_proxy,
                            "execute_kw",
                            remote_config.database,
                            user_id,
                            remote_config.password,
                            "ir.model.fields",
                            "create",
                            [{
                                "name": field_name,
                                "field_description": field_label,
                                "model_id": model_ids[0],
                                "ttype": field_type,
                            }],
                        )
                        _logger.info("Deal sync: Auto-created missing field %s on Odoo 2 crm.lead", field_name)
        except Exception as err:
            _logger.warning("Deal sync: Error checking/creating remote fields on crm.lead: %s", err)

    def _resolve_remote_partner_id(self, remote_config, object_proxy, user_id):
        """Find or create matching partner on Odoo 2 for this lead."""
        self.ensure_one()
        partner = self.partner_id
        if not partner:
            return False

        # 1. Search by phone
        phone = str(partner.phone or partner.mobile or "").strip()
        if phone:
            matches = self._call_remote(
                remote_config,
                object_proxy,
                "execute_kw",
                remote_config.database,
                user_id,
                remote_config.password,
                "res.partner",
                "search",
                [[("phone", "=", phone)]],
                {"limit": 1},
            )
            if matches:
                return matches[0]

        # 2. Search by email
        email = str(partner.email or "").strip()
        if email:
            matches = self._call_remote(
                remote_config,
                object_proxy,
                "execute_kw",
                remote_config.database,
                user_id,
                remote_config.password,
                "res.partner",
                "search",
                [[("email", "=", email)]],
                {"limit": 1},
            )
            if matches:
                return matches[0]

        # 3. Search by name
        name = str(partner.name or "").strip()
        if name:
            matches = self._call_remote(
                remote_config,
                object_proxy,
                "execute_kw",
                remote_config.database,
                user_id,
                remote_config.password,
                "res.partner",
                "search",
                [[("name", "=", name)]],
                {"limit": 1},
            )
            if matches:
                return matches[0]

        # 4. If not found on Odoo 2, create minimal partner
        if name:
            create_vals = {"name": name}
            if phone:
                create_vals["phone"] = phone
            if email:
                create_vals["email"] = email
            try:
                return self._call_remote(
                    remote_config,
                    object_proxy,
                    "execute_kw",
                    remote_config.database,
                    user_id,
                    remote_config.password,
                    "res.partner",
                    "create",
                    [create_vals],
                )
            except Exception as err:
                _logger.warning("Deal sync: Could not auto-create remote partner for deal %s: %s", self.id, err)

        return False

    def _sync_deal_to_odoo2(self, sync_type="auto"):
        """Synchronize this deal to Odoo 2 via XML-RPC. Never raises to prevent rollback."""
        self.ensure_one()
        now = fields.Datetime.now()
        log_model = self.env["sgt.deal.sync.log"].sudo()

        if not self.x_deal_id and self.id:
            self.sudo().write({"x_deal_id": f"NL{self.id}"})

        try:
            remote_config = self.env["sgt.remote.odoo"].get_active_config()
            common, object_proxy = remote_config._proxies()

            user_id = self._call_remote(
                remote_config,
                common,
                "authenticate",
                remote_config.database,
                remote_config.login,
                remote_config.password,
                {},
            )
            if not user_id:
                raise UserError(_("Remote Odoo 2 authentication failed. Check login credentials."))

            # Ensure remote crm.lead fields
            self._ensure_remote_lead_fields(remote_config, object_proxy, user_id)

            # Match or create remote partner
            remote_partner_id = self._resolve_remote_partner_id(remote_config, object_proxy, user_id)

            raw_event = getattr(self, "sgt_event", False) or getattr(self, "x_event", False) or ""
            raw_location = getattr(self, "sgt_event_location", False) or getattr(self, "x_event_location", False) or ""
            raw_notes = self.description or getattr(self, "x_notes", False) or ""

            remote_vals = {
                "name": self.name or "",
                "type": "opportunity",
                "expected_revenue": float(self.expected_revenue or 0.0),
                "description": raw_notes or "",
                "x_deal_id": self.x_deal_id or "",
                "x_event": raw_event or "",
                "x_event_location": raw_location or "",
            }
            if remote_partner_id:
                remote_vals["partner_id"] = int(remote_partner_id)

            # Check if Deal already exists on Odoo 2 by external ID x_deal_id
            existing_deal_ids = self._call_remote(
                remote_config,
                object_proxy,
                "execute_kw",
                remote_config.database,
                user_id,
                remote_config.password,
                "crm.lead",
                "search",
                [[("x_deal_id", "=", str(self.x_deal_id))]],
                {"limit": 1},
            )

            if existing_deal_ids:
                remote_lead_id = existing_deal_ids[0]
                self._call_remote(
                    remote_config,
                    object_proxy,
                    "execute_kw",
                    remote_config.database,
                    user_id,
                    remote_config.password,
                    "crm.lead",
                    "write",
                    [[remote_lead_id], remote_vals],
                )
                _logger.info("Deal %s updated on Odoo 2 (Remote ID: %s)", self.x_deal_id, remote_lead_id)
            else:
                remote_lead_id = self._call_remote(
                    remote_config,
                    object_proxy,
                    "execute_kw",
                    remote_config.database,
                    user_id,
                    remote_config.password,
                    "crm.lead",
                    "create",
                    [remote_vals],
                )
                _logger.info("Deal %s created on Odoo 2 (Remote ID: %s)", self.x_deal_id, remote_lead_id)

            # Update local deal with success status
            self.sudo().write({
                "deal_sync_state": "success",
                "remote_deal_id": remote_lead_id,
                "deal_sync_last_attempt": now,
                "deal_sync_last_error": False,
            })

            log_model.create({
                "lead_id": self.id,
                "attempt_date": now,
                "status": "success",
                "remote_deal_id": remote_lead_id,
                "sync_type": sync_type,
            })
            return True, str(_("Deal %s synchronized successfully to Odoo 2 (Remote ID: %s).") % (self.x_deal_id, remote_lead_id))

        except Exception as exc:
            err_msg = str(exc)
            _logger.warning("Deal sync failed for %s (%s): %s", self.id, self.x_deal_id, err_msg)
            self.sudo().write({
                "deal_sync_state": "error",
                "deal_sync_last_attempt": now,
                "deal_sync_last_error": err_msg,
                "deal_sync_retry_count": (self.deal_sync_retry_count or 0) + 1,
            })
            log_model.create({
                "lead_id": self.id,
                "attempt_date": now,
                "status": "error",
                "error_message": err_msg,
                "sync_type": sync_type,
            })
            return False, err_msg

    def action_retry_deal_sync(self):
        """Action for Retry Sync Deal button on CRM Lead form."""
        self.ensure_one()
        success, message = self._sync_deal_to_odoo2(sync_type="manual")
        if success:
            return {
                "type": "ir.actions.client",
                "tag": "display_notification",
                "params": {
                    "title": str(_("Deal Synchronization")),
                    "message": str(message),
                    "type": "success",
                    "sticky": False,
                },
            }
        else:
            return {
                "type": "ir.actions.client",
                "tag": "display_notification",
                "params": {
                    "title": str(_("Deal Synchronization Failed")),
                    "message": str(_("Could not sync to Odoo 2: %s") % message),
                    "type": "danger",
                    "sticky": True,
                },
            }

    def action_bulk_retry_deal_sync(self):
        """Action for bulk retrying deal sync from list view."""
        success_count = 0
        fail_count = 0
        for lead in self:
            success, _ = lead._sync_deal_to_odoo2(sync_type="manual")
            if success:
                success_count += 1
            else:
                fail_count += 1

        msg = str(_("Processed %d Deals: %d succeeded, %d failed.") % (len(self), success_count, fail_count))
        return {
            "type": "ir.actions.client",
            "tag": "display_notification",
            "params": {
                "title": str(_("Bulk Deal Sync")),
                "message": msg,
                "type": "info" if fail_count == 0 else "warning",
                "sticky": False,
            },
        }

    @api.model
    def cron_retry_deal_sync(self, batch_size=20, max_retries=10):
        """Background queue: auto-retry deals that failed synchronization."""
        failed_deals = self.search([
            ("deal_sync_state", "=", "error"),
            ("deal_sync_retry_count", "<", max_retries),
        ], limit=batch_size, order="deal_sync_last_attempt asc")

        _logger.info("Cron Deal Sync: Processing %d failed deals", len(failed_deals))
        for deal in failed_deals:
            try:
                deal._sync_deal_to_odoo2(sync_type="cron")
            except Exception as err:
                _logger.error("Cron deal sync unexpected error for deal %s: %s", deal.id, err)
        return True

    @api.model
    def _cron_retry_deal_sync(self, batch_size=20, max_retries=10):
        return self.cron_retry_deal_sync(batch_size=batch_size, max_retries=max_retries)

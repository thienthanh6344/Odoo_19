# -*- coding: utf-8 -*-
"""HubSpot Bidirectional Contact Synchronization Service for Task 18."""

import hashlib
import json
import logging
import os
from datetime import datetime, timezone
from odoo import _, api, fields, models
from ..services.hubspot_client import HubSpotClient, HubSpotAPIError

_logger = logging.getLogger(__name__)

DEFAULT_FIELD_OWNERSHIP = {
    "email": "hubspot",
    "phone": "hubspot",
    "mobile": "hubspot",
    "function": "hubspot",
    "name": "odoo",
    "website": "odoo",
    "street": "odoo",
}


class SgtHubSpotBidirectionalService(models.AbstractModel):
    _name = "sgt.hubspot.bidirectional.service"
    _description = "SGT HubSpot Bidirectional Contact Sync Service"

    def _get_config(self):
        """Retrieve HubSpot API configuration."""
        ir_param = self.env["ir.config_parameter"].sudo()
        token = os.environ.get("HUBSPOT_ACCESS_TOKEN") or ir_param.get_param("sgt_hubspot.access_token", "")
        strategy = ir_param.get_param("sgt_hubspot.conflict_strategy", "last_updated_wins")
        return {
            "access_token": (token or "").strip(),
            "strategy": strategy,
        }

    def _compute_partner_hash(self, partner):
        """Compute MD5 hash of syncable contact fields to detect actual data changes."""
        raw = "|".join([
            str(partner.name or "").strip(),
            str(getattr(partner, "x_firstname", "") or "").strip(),
            str(getattr(partner, "x_lastname", "") or "").strip(),
            str(partner.phone or "").strip(),
            str(getattr(partner, "mobile", "") or "").strip(),
            str(partner.email or "").strip(),
            str(partner.function or "").strip(),
            str(partner.website or "").strip(),
        ])
        return hashlib.md5(raw.encode("utf-8")).hexdigest()

    def _prepare_contact_properties(self, partner):
        """Map Odoo res.partner fields to HubSpot CRM v3 contact properties."""
        first_name = (getattr(partner, "x_firstname", None) or "").strip()
        last_name = (getattr(partner, "x_lastname", None) or "").strip()

        if not first_name and not last_name:
            # Fallback: split from partner.name
            raw_name = (partner.name or "").strip()
            parts = raw_name.split()
            if len(parts) == 1:
                first_name = parts[0]
                last_name = ""
            elif len(parts) > 1:
                first_name = " ".join(parts[:-1])
                last_name = parts[-1]
            else:
                first_name = ""
                last_name = ""

        props = {
            "firstname": first_name,
            "lastname": last_name,
        }

        if partner.email:
            props["email"] = partner.email.strip()
        if partner.phone:
            props["phone"] = partner.phone.strip()
        if getattr(partner, "mobile", None):
            props["mobilephone"] = partner.mobile.strip()
        if partner.function:
            props["jobtitle"] = partner.function.strip()
        if partner.website:
            props["website"] = partner.website.strip()
        company_name = (partner.parent_id.name or getattr(partner, "commercial_company_name", "") or "").strip()
        if company_name:
            props["company"] = company_name

        return props

    @api.model
    def outbound_sync_contact(self, partner, force=False, token_override=None, mock_write_handler=None):
        """
        Synchronize an Odoo contact (res.partner) to HubSpot CRM (Outbound).
        Implements:
        - Real HubSpot Contact ID tracking (never fake HS-CNT-*)
        - Duplicate prevention: Search HubSpot by email/phone prior to create
        - 404 Recovery: Auto-recover/recreate if HubSpot ID no longer exists
        - Anti-Loop protection via context flag and content hash
        - Failure Isolation & Detailed debug logging

        :param partner: res.partner record or ID
        :param force: Bypass hash comparison
        :param token_override: Optional token string for testing
        :param mock_write_handler: Optional handler for testing
        :return: Dict containing sync result {'success': bool, 'contact_id': str, ...}
        """
        if isinstance(partner, (int, str)):
            partner = self.env["res.partner"].browse(int(partner))
        elif isinstance(partner, (list, tuple)) and partner:
            partner = self.env["res.partner"].browse(int(partner[0]))
        partner.ensure_one()
        _logger.info("[HubSpot Contact Sync] Starting outbound sync for Partner #%d ('%s')...", partner.id, partner.name)

        # Anti-Loop Check 1: Context flag
        if self.env.context.get("no_hubspot_sync"):
            _logger.info("[HubSpot Contact Sync] Suppressing sync due to no_hubspot_sync context flag.")
            return {"success": True, "action": "suppressed", "reason": "no_hubspot_sync context"}

        # Anti-Loop Check 2: Content Hash comparison
        current_hash = self._compute_partner_hash(partner)
        if not force and partner.x_hubspot_last_synced_hash and partner.x_hubspot_last_synced_hash == current_hash:
            _logger.info("[HubSpot Contact Sync] Data unchanged (Hash match: %s). Skipping sync to prevent loop.", current_hash)
            return {"success": True, "action": "unchanged", "reason": "hash_match", "contact_id": partner.x_hubspot_contact_id}

        config = self._get_config()
        token = token_override if token_override is not None else config["access_token"]

        if not token and not mock_write_handler:
            msg = "HubSpot Access Token is not configured. Set HUBSPOT_ACCESS_TOKEN or sgt_hubspot.access_token."
            _logger.error("[HubSpot Contact Sync] %s", msg)
            partner.sudo().write({
                "x_hubspot_sync_status": "failed",
                "x_hubspot_sync_error": msg,
            })
            return {"success": False, "error": msg}

        client = HubSpotClient(access_token=token)
        if mock_write_handler:
            client.set_mock_contact_write_handler(mock_write_handler)

        props = self._prepare_contact_properties(partner)

        try:
            has_pending = bool(partner.conflict_ids.filtered(lambda c: c.state == "pending"))
            target_status = "conflict" if has_pending else "success"

            raw_hs_id = str(partner.x_hubspot_contact_id or "").strip()
            # Detect legacy fake ID prefix
            if raw_hs_id.startswith("HS-CNT-"):
                _logger.warning("[HubSpot Contact Sync] Detected legacy/fake ID prefix 'HS-CNT-' on Partner #%d ('%s'). Resetting ID to recover real ID.", partner.id, raw_hs_id)
                partner.sudo().with_context(no_hubspot_sync=True).write({"x_hubspot_contact_id": False})
                raw_hs_id = ""

            real_id = None

            # Case A: Existing real ID -> Try update
            if raw_hs_id:
                _logger.info("[HubSpot Contact Sync] Updating HubSpot Contact ID: %s for Partner #%d", raw_hs_id, partner.id)
                try:
                    client.update_contact(raw_hs_id, props)
                    real_id = raw_hs_id
                    _logger.info("[HubSpot Contact Sync] Updated HubSpot Contact ID: %s successfully", real_id)
                except HubSpotAPIError as update_err:
                    if update_err.status_code == 404:
                        _logger.warning("[HubSpot Contact Sync] Contact ID %s not found on HubSpot (HTTP 404). Clearing ID to search/recreate...", raw_hs_id)
                        partner.sudo().with_context(no_hubspot_sync=True).write({"x_hubspot_contact_id": False})
                        raw_hs_id = ""
                    else:
                        raise

            # Case B: No ID (New contact or 404/legacy recovered) -> Search duplicates first
            if not real_id:
                existing_contact = None
                # Priority 1: Search by email
                if partner.email:
                    _logger.info("[HubSpot Contact Sync] Checking duplicate on HubSpot by email: %s", partner.email)
                    try:
                        existing_contact = client.search_contact_by_email(partner.email)
                    except Exception as s_err:
                        _logger.warning("[HubSpot Contact Sync] Search by email failed: %s", s_err)

                # Priority 2: Search by phone / mobile
                if not existing_contact and (partner.phone or getattr(partner, "mobile", None)):
                    ph_search = partner.phone or partner.mobile
                    _logger.info("[HubSpot Contact Sync] Checking duplicate on HubSpot by phone: %s", ph_search)
                    try:
                        existing_contact = client.search_contact_by_phone(ph_search)
                    except Exception as s_err:
                        _logger.warning("[HubSpot Contact Sync] Search by phone failed: %s", s_err)

                # If found existing contact on HubSpot -> reuse its real ID and update
                if existing_contact and existing_contact.get("id"):
                    real_id = str(existing_contact["id"]).strip()
                    _logger.info("[HubSpot Contact Sync] Found existing Contact on HubSpot (ID: %s). Updating properties...", real_id)
                    client.update_contact(real_id, props)
                else:
                    # Brand new contact -> Create on HubSpot
                    _logger.info("[HubSpot Contact Sync] Creating contact for partner #%d on HubSpot...", partner.id)
                    try:
                        create_res = client.create_contact(props)
                    except HubSpotAPIError as c_err:
                        if c_err.status_code == 409:
                            # 409 Conflict: parse existing ID or search again
                            import re
                            m = re.search(r"Existing ID:\s*(\d+)", c_err.message)
                            if m:
                                real_id = m.group(1)
                                _logger.info("[HubSpot Contact Sync] Recovered existing Contact ID %s from 409 Conflict. Updating...", real_id)
                                client.update_contact(real_id, props)
                                create_res = {"id": real_id}
                            else:
                                recov = client.search_contact_by_email(partner.email) if partner.email else None
                                if recov and recov.get("id"):
                                    real_id = str(recov["id"]).strip()
                                    _logger.info("[HubSpot Contact Sync] Recovered existing Contact ID %s via email search. Updating...", real_id)
                                    client.update_contact(real_id, props)
                                    create_res = {"id": real_id}
                                else:
                                    raise
                        else:
                            raise

                    real_id = str(create_res.get("id") or "").strip()
                    _logger.info("[HubSpot Contact Sync] HubSpot create response ID: %s", real_id)

            # Strict validation: Ensure ID is valid and not fake
            if not real_id or real_id.startswith("HS-CNT-"):
                _logger.error("[HubSpot Contact Sync] INVALID HUBSPOT CONTACT ID: %s", real_id)
                raise HubSpotAPIError(500, f"HubSpot API returned invalid Contact ID: {real_id}", "INVALID_HUBSPOT_CONTACT_ID")

            # Check if this real_id is already linked to another partner in Odoo
            other_partner = self.env["res.partner"].sudo().search([
                ("id", "!=", partner.id),
                ("x_hubspot_contact_id", "=", real_id),
            ], limit=1)
            if other_partner:
                err_msg = f"HubSpot Contact ID '{real_id}' is already linked to Partner #{other_partner.id} ('{other_partner.name}') in Odoo."
                _logger.warning("[HubSpot Contact Sync] %s", err_msg)
                partner.sudo().write({
                    "x_hubspot_sync_status": "failed",
                    "x_hubspot_sync_error": err_msg,
                })
                return {"success": False, "error": err_msg}

            _logger.info("[HubSpot Contact Sync] Saving x_hubspot_contact_id=%s for partner #%d", real_id, partner.id)
            partner.sudo().with_context(no_hubspot_sync=True).write({
                "x_hubspot_contact_id": real_id,
                "x_hubspot_sync_status": target_status,
                "x_hubspot_sync_date": fields.Datetime.now(),
                "x_hubspot_last_synced_hash": current_hash,
                "x_hubspot_sync_error": False,
            })
            _logger.info("[HubSpot Contact Sync] Contact verified successfully (Partner #%d -> HubSpot ID: %s)", partner.id, real_id)
            return {"success": True, "action": "synced", "contact_id": real_id}

        except HubSpotAPIError as err:
            err_msg = f"HubSpot API Error [{err.status_code}] ({err.error_type}): {err.message}"
            _logger.error("[HubSpot Contact Sync] CREATE/UPDATE FAILED for Partner #%d: %s", partner.id, err_msg)
            partner.sudo().write({
                "x_hubspot_sync_status": "failed",
                "x_hubspot_sync_error": err_msg,
            })
            return {"success": False, "error": err_msg}

        except Exception as exc:
            err_msg = f"Unexpected error during contact sync: {exc}"
            _logger.error("[HubSpot Contact Sync] SYNC FAILED for Partner #%d: %s", partner.id, err_msg, exc_info=True)
            partner.sudo().write({
                "x_hubspot_sync_status": "failed",
                "x_hubspot_sync_error": err_msg,
            })
            return {"success": False, "error": err_msg}

    @api.model
    def process_inbound_contact_with_conflict_resolution(self, hs_contact, strategy_override=None):
        """
        Process incoming HubSpot contact data with Conflict Detection and Resolution Strategies:
        1. Last Updated Wins
        2. HubSpot Master
        3. Odoo Master
        4. Field-level Ownership
        5. Manual Conflict Review

        :param hs_contact: Dict of HubSpot contact
        :param strategy_override: Optional strategy string
        :return: Dict of sync result
        """
        Partner = self.env["res.partner"].sudo()
        Conflict = self.env["sgt.hubspot.contact.conflict"].sudo()

        props = hs_contact.get("properties") if isinstance(hs_contact, dict) and "properties" in hs_contact else hs_contact
        hs_id = str(hs_contact.get("id") or props.get("hs_object_id") or "").strip()
        email = (props.get("email") or "").strip()
        phone = (props.get("phone") or "").strip()
        mobile = (props.get("mobilephone") or "").strip()

        config = self._get_config()
        strategy = strategy_override or config["strategy"]

        # Parse HubSpot modification date
        hs_mod_raw = props.get("lastmodifieddate") or props.get("hs_lastmodifieddate")
        hs_mod_dt = None
        if hs_mod_raw:
            try:
                if isinstance(hs_mod_raw, (int, float)):
                    hs_mod_dt = datetime.fromtimestamp(hs_mod_raw / 1000.0, tz=timezone.utc)
                elif str(hs_mod_raw).isdigit():
                    hs_mod_dt = datetime.fromtimestamp(int(hs_mod_raw) / 1000.0, tz=timezone.utc)
                else:
                    hs_mod_dt = datetime.fromisoformat(str(hs_mod_raw).replace("Z", "+00:00"))
            except Exception:
                hs_mod_dt = fields.Datetime.now()

        # Step 1: Find matching partner
        partner = None
        if hs_id:
            partner = Partner.search([("x_hubspot_contact_id", "=", hs_id)], limit=1)
        if not partner and email:
            partner = Partner.search([("email", "=ilike", email)], limit=1)
        if not partner and (phone or mobile):
            target_ph = phone or mobile
            partner = Partner.search([("phone", "=", target_ph)], limit=1)
            if not partner:
                partner = Partner.search([("mobile", "=", target_ph)], limit=1)
            if not partner:
                import re
                digits = re.sub(r"\D", "", target_ph)
                if len(digits) >= 7:
                    suffix = digits[-7:]
                    partner = Partner.search([("phone", "like", suffix)], limit=1)
                    if not partner:
                        partner = Partner.search([("mobile", "like", suffix)], limit=1)

        # If partner doesn't exist -> Create new partner (No conflict possible)
        if not partner:
            firstname = (props.get("firstname") or "").strip()
            lastname = (props.get("lastname") or "").strip()
            name_parts = [p for p in [firstname, lastname] if p]
            display_name = " ".join(name_parts) or email or phone or f"HubSpot Contact {hs_id}"

            vals = {
                "name": display_name,
                "x_firstname": firstname,
                "x_lastname": lastname,
                "email": email or False,
                "phone": phone or mobile or False,
                "mobile": mobile or False,
                "function": (props.get("jobtitle") or False),
                "website": (props.get("website") or False),
                "x_hubspot_contact_id": hs_id,
                "x_hubspot_sync_status": "success",
                "x_hubspot_sync_date": fields.Datetime.now(),
            }
            new_partner = Partner.with_context(no_hubspot_sync=True).create(vals)
            new_partner.x_hubspot_last_synced_hash = self._compute_partner_hash(new_partner)
            return {"action": "created", "partner_id": new_partner.id, "conflicts": 0}

        # Step 2: Compare fields and detect conflicts
        conflicts_created = []
        updates_to_apply = {}

        field_comparisons = [
            ("email", email),
            ("phone", phone),
            ("mobile", mobile),
            ("function", (props.get("jobtitle") or "").strip()),
            ("website", (props.get("website") or "").strip()),
        ]

        # Field ownership mapping
        ir_param = self.env["ir.config_parameter"].sudo()
        ownership_raw = ir_param.get_param("sgt_hubspot.field_ownership", "")
        ownership_map = json.loads(ownership_raw) if ownership_raw else DEFAULT_FIELD_OWNERSHIP

        for field_name, hs_val in field_comparisons:
            if not hs_val:
                continue

            odoo_val = str(getattr(partner, field_name, "") or "").strip()
            if not odoo_val or odoo_val == hs_val:
                # No conflict; simple update
                updates_to_apply[field_name] = hs_val
                continue

            # VALUES DIFFER: Conflict detected!
            _logger.warning(
                "[HubSpot Conflict] Conflict on Partner #%d field '%s': Odoo='%s' vs HubSpot='%s' (Strategy: %s)",
                partner.id, field_name, odoo_val, hs_val, strategy
            )

            # Apply Strategy:
            if strategy == "hubspot_master":
                # HubSpot always wins
                updates_to_apply[field_name] = hs_val

            elif strategy == "odoo_master":
                # Odoo always wins (Keep Odoo value, discard HubSpot value)
                pass

            elif strategy == "field_level":
                owner = ownership_map.get(field_name, "hubspot")
                if owner == "hubspot":
                    updates_to_apply[field_name] = hs_val
                else:
                    # Odoo owns this field; keep Odoo value
                    pass

            elif strategy == "last_updated_wins":
                odoo_write_dt = partner.write_date
                # Compare timestamps
                if hs_mod_dt and odoo_write_dt and hs_mod_dt.replace(tzinfo=None) > odoo_write_dt:
                    updates_to_apply[field_name] = hs_val
                else:
                    # Odoo was modified more recently -> Odoo wins
                    pass

            elif strategy == "manual":
                # Log conflict in Conflict Table and require human review
                conflict_rec = Conflict.create({
                    "partner_id": partner.id,
                    "hubspot_contact_id": hs_id,
                    "field_name": field_name,
                    "field_label": partner._fields[field_name].string if field_name in partner._fields else field_name,
                    "odoo_value": odoo_val,
                    "hubspot_value": hs_val,
                    "odoo_write_date": partner.write_date,
                    "hubspot_write_date": hs_mod_dt,
                    "strategy_used": "manual",
                    "state": "pending",
                })
                conflicts_created.append(conflict_rec.id)

        # Apply decided updates to Odoo partner with anti-loop context
        if updates_to_apply:
            updates_to_apply["x_hubspot_contact_id"] = hs_id
            updates_to_apply["x_hubspot_sync_status"] = "conflict" if conflicts_created else "success"
            updates_to_apply["x_hubspot_sync_date"] = fields.Datetime.now()
            partner.with_context(no_hubspot_sync=True).write(updates_to_apply)
            partner.x_hubspot_last_synced_hash = self._compute_partner_hash(partner)
        elif conflicts_created:
            partner.with_context(no_hubspot_sync=True).write({
                "x_hubspot_sync_status": "conflict",
            })

        return {
            "action": "updated",
            "partner_id": partner.id,
            "conflicts": len(conflicts_created),
            "conflict_ids": conflicts_created,
        }

# -*- coding: utf-8 -*-
"""HubSpot Contact Synchronization Service."""

import json
import logging
import os
from datetime import datetime, timezone

from odoo import _, api, fields, models
from ..services.hubspot_client import HubSpotClient, HubSpotAPIError

_logger = logging.getLogger(__name__)


class SgtHubSpotSyncService(models.AbstractModel):
    _name = "sgt.hubspot.sync.service"
    _description = "SGT HubSpot Contact Synchronization Service"

    def _get_config(self):
        """
        Retrieve HubSpot API configuration.
        Prioritizes environment variables, with fallback to ir.config_parameter.
        """
        ir_param = self.env["ir.config_parameter"].sudo()
        token = os.environ.get("HUBSPOT_ACCESS_TOKEN") or ir_param.get_param("sgt_hubspot.access_token", "")
        last_sync = ir_param.get_param("sgt_hubspot.last_sync_time", "")

        return {
            "access_token": (token or "").strip(),
            "last_sync_time": (last_sync or "").strip(),
        }

    def _set_last_sync_time(self, timestamp_str):
        """Save last sync timestamp to ir.config_parameter."""
        self.env["ir.config_parameter"].sudo().set_param("sgt_hubspot.last_sync_time", timestamp_str)

    def _match_country(self, country_str):
        """Resolve a string country name or code to res.country record."""
        if not country_str or not str(country_str).strip():
            return False

        c_str = str(country_str).strip()
        Country = self.env["res.country"].sudo()

        # Try match by code (e.g. 'VN', 'US')
        country = Country.search([("code", "=ilike", c_str)], limit=1)
        if country:
            return country

        # Try match by name
        country = Country.search([("name", "=ilike", c_str)], limit=1)
        if country:
            return country

        # Common alias map
        aliases = {
            "viet nam": "VN",
            "vietnam": "VN",
            "usa": "US",
            "united states": "US",
            "united states of america": "US",
            "uk": "GB",
            "united kingdom": "GB",
        }
        alias_code = aliases.get(c_str.lower())
        if alias_code:
            country = Country.search([("code", "=", alias_code)], limit=1)
            if country:
                return country

        return False

    @api.model
    def sync_contacts(self, force_full=False, token_override=None, mock_contacts=None, mock_client_handler=None):
        """
        Execute HubSpot Contact Synchronization to res.partner.

        :param force_full: If True, ignores last_sync_time and performs full sync.
        :param token_override: Optional token override for testing or wizard execution.
        :param mock_contacts: Optional direct contact list to bypass network calls for tests.
        :param mock_client_handler: Optional client mock handler.
        :return: Dict containing sync statistics.
        """
        _logger.info("[HubSpot Sync] Starting sync...")
        config = self._get_config()
        token = token_override or config["access_token"]
        last_sync_time = None if force_full else config["last_sync_time"]

        sync_mode = "full" if (force_full or not last_sync_time) else "incremental"
        sync_start_time = datetime.now(timezone.utc).isoformat()

        stats = {
            "success": True,
            "sync_mode": sync_mode,
            "fetched": 0,
            "created": 0,
            "updated": 0,
            "skipped": 0,
            "errors": 0,
            "message": "",
            "details": [],
        }

        # Step 1: Fetch Contacts from HubSpot
        raw_contacts = []
        if mock_contacts is not None:
            if not force_full and last_sync_time:
                raw_contacts = [
                    c for c in mock_contacts
                    if not (c.get("properties") if isinstance(c, dict) and "properties" in c else c).get("lastmodifieddate")
                    or str((c.get("properties") if isinstance(c, dict) and "properties" in c else c).get("lastmodifieddate")) >= str(last_sync_time)
                ]
            else:
                raw_contacts = mock_contacts
            _logger.info("[HubSpot Sync] Using provided mock contacts (%d records).", len(raw_contacts))
        else:
            if not token:
                msg = "HubSpot Access Token is not configured. Set HUBSPOT_ACCESS_TOKEN or sgt_hubspot.access_token."
                _logger.error("[HubSpot Sync] %s", msg)
                stats["success"] = False
                stats["errors"] = 1
                stats["message"] = msg
                self._record_log(stats)
                return stats

            client = HubSpotClient(access_token=token)
            if mock_client_handler:
                client.set_mock_handler(mock_client_handler)

            try:
                raw_contacts = client.fetch_contacts(modified_after=last_sync_time)
            except HubSpotAPIError as err:
                msg = f"HubSpot API Error [{err.status_code}] ({err.error_type}): {err.message}"
                _logger.error("[HubSpot Sync] %s", msg)
                stats["success"] = False
                stats["errors"] = 1
                stats["message"] = msg
                self._record_log(stats)
                return stats
            except Exception as exc:
                msg = f"Unexpected error during contact fetch: {exc}"
                _logger.error("[HubSpot Sync] %s", msg)
                stats["success"] = False
                stats["errors"] = 1
                stats["message"] = msg
                self._record_log(stats)
                return stats

        stats["fetched"] = len(raw_contacts)
        _logger.info("[HubSpot Sync] Fetched %d contacts.", stats["fetched"])

        if not raw_contacts:
            stats["message"] = "No contacts fetched from HubSpot."
            self._record_log(stats)
            return stats

        # Step 2: Transform, Duplicate Matching, and Upsert res.partner
        Partner = self.env["res.partner"].sudo()

        for idx, contact in enumerate(raw_contacts, start=1):
            try:
                # Handle both raw API object {'id': ..., 'properties': {...}} and flat dict
                props = contact.get("properties") if isinstance(contact, dict) and "properties" in contact else contact
                if not isinstance(props, dict):
                    stats["skipped"] += 1
                    stats["details"].append(f"Row {idx}: Invalid contact format skipped.")
                    continue

                hubspot_id = str(
                    contact.get("id")
                    or props.get("hs_object_id")
                    or props.get("id")
                    or ""
                ).strip()

                firstname = (props.get("firstname") or "").strip()
                lastname = (props.get("lastname") or "").strip()
                phone = (props.get("phone") or "").strip()
                mobile = (props.get("mobilephone") or "").strip()
                email = (props.get("email") or "").strip()
                jobtitle = (props.get("jobtitle") or "").strip()
                website = (props.get("website") or "").strip()
                country_raw = (props.get("country") or "").strip()

                # Basic validation: If completely blank contact, skip
                if not any([hubspot_id, firstname, lastname, phone, mobile, email]):
                    stats["skipped"] += 1
                    stats["details"].append(f"Row {idx}: Blank contact skipped.")
                    continue

                partner = False

                # STEP 1: Matching by HubSpot ID
                if hubspot_id:
                    partner = Partner.search([("x_hubspot_contact_id", "=", hubspot_id)], limit=1)

                # STEP 2: Matching by Email (if not found by HubSpot ID)
                if not partner and email:
                    partner = Partner.search([("email", "=ilike", email)], limit=1)

                # STEP 3: Matching by Phone / Mobile (if not found by Email)
                if not partner and (phone or mobile):
                    phone_conditions = []
                    if phone:
                        phone_conditions.extend([("phone", "=", phone), ("mobile", "=", phone)])
                    if mobile:
                        phone_conditions.extend([("phone", "=", mobile), ("mobile", "=", mobile)])

                    # Build OR domain
                    if len(phone_conditions) == 1:
                        domain = [phone_conditions[0]]
                    elif len(phone_conditions) == 2:
                        domain = ["|", phone_conditions[0], phone_conditions[1]]
                    elif len(phone_conditions) == 3:
                        domain = ["|", "|", phone_conditions[0], phone_conditions[1], phone_conditions[2]]
                    else:
                        domain = ["|", "|", "|", phone_conditions[0], phone_conditions[1], phone_conditions[2], phone_conditions[3]]

                    partner = Partner.search(domain, limit=1)

                # STEP 4: CREATE or UPDATE
                if partner:
                    # UPDATE existing contact
                    # RULE: Do not overwrite existing Odoo fields with empty HubSpot values!
                    update_vals = {}

                    # Always ensure HubSpot Contact ID is bound
                    if hubspot_id and partner.x_hubspot_contact_id != hubspot_id:
                        update_vals["x_hubspot_contact_id"] = hubspot_id

                    if firstname and hasattr(partner, "x_firstname"):
                        update_vals["x_firstname"] = firstname
                    if lastname and hasattr(partner, "x_lastname"):
                        update_vals["x_lastname"] = lastname

                    # Update partner name if appropriate
                    full_name = f"{firstname} {lastname}".strip()
                    if full_name:
                        # Only update partner name if currently generic or unassigned
                        if not partner.name or partner.name == partner.email or partner.name == partner.phone:
                            update_vals["name"] = full_name

                    if phone:
                        update_vals["phone"] = phone
                    if mobile and hasattr(partner, "mobile"):
                        update_vals["mobile"] = mobile
                    if email:
                        update_vals["email"] = email
                    if jobtitle:
                        update_vals["function"] = jobtitle
                    if website:
                        update_vals["website"] = website
                    if country_raw:
                        country = self._match_country(country_raw)
                        if country:
                            update_vals["country_id"] = country.id

                    if update_vals:
                        partner.with_context(no_hubspot_sync=True).write(update_vals)

                    stats["updated"] += 1
                    stats["details"].append(f"Updated Partner #{partner.id} ('{partner.name}') [HubSpot ID: {hubspot_id}]")

                else:
                    # CREATE new contact
                    full_name = f"{firstname} {lastname}".strip()
                    if not full_name:
                        full_name = email or phone or mobile or (f"HubSpot Contact {hubspot_id}" if hubspot_id else "Unnamed Contact")

                    create_vals = {
                        "name": full_name,
                    }
                    if hubspot_id:
                        create_vals["x_hubspot_contact_id"] = hubspot_id
                    if firstname and hasattr(Partner, "x_firstname"):
                        create_vals["x_firstname"] = firstname
                    if lastname and hasattr(Partner, "x_lastname"):
                        create_vals["x_lastname"] = lastname
                    if phone:
                        create_vals["phone"] = phone
                    if mobile and hasattr(Partner, "mobile"):
                        create_vals["mobile"] = mobile
                    if email:
                        create_vals["email"] = email
                    if jobtitle:
                        create_vals["function"] = jobtitle
                    if website:
                        create_vals["website"] = website
                    if country_raw:
                        country = self._match_country(country_raw)
                        if country:
                            create_vals["country_id"] = country.id

                    new_partner = Partner.with_context(no_hubspot_sync=True).create(create_vals)
                    stats["created"] += 1
                    stats["details"].append(f"Created Partner #{new_partner.id} ('{new_partner.name}') [HubSpot ID: {hubspot_id}]")

            except Exception as row_err:
                stats["errors"] += 1
                _logger.error("[HubSpot Sync] Error processing contact #%d: %s", idx, row_err, exc_info=True)
                stats["details"].append(f"Row {idx} Error: {row_err}")

        # Update last sync timestamp on success
        if stats["errors"] == 0 or stats["created"] > 0 or stats["updated"] > 0:
            self._set_last_sync_time(sync_start_time)

        stats["message"] = (
            f"HubSpot Sync completed. Fetched: {stats['fetched']}, "
            f"Created: {stats['created']}, Updated: {stats['updated']}, "
            f"Skipped: {stats['skipped']}, Errors: {stats['errors']}"
        )

        _logger.info("[HubSpot Sync] %s", stats["message"])
        _logger.info("[HubSpot Sync] Created: %d", stats["created"])
        _logger.info("[HubSpot Sync] Updated: %d", stats["updated"])
        _logger.info("[HubSpot Sync] Skipped: %d", stats["skipped"])
        _logger.info("[HubSpot Sync] Errors: %d", stats["errors"])

        self._record_log(stats)
        return stats

    def _record_log(self, stats):
        """Save sync execution results into sgt.hubspot.sync.log."""
        try:
            self.env["sgt.hubspot.sync.log"].sudo().create({
                "sync_mode": stats.get("sync_mode", "incremental"),
                "status": "success" if stats.get("success") and stats.get("errors", 0) == 0 else "error",
                "fetched": stats.get("fetched", 0),
                "created": stats.get("created", 0),
                "updated": stats.get("updated", 0),
                "skipped": stats.get("skipped", 0),
                "errors": stats.get("errors", 0),
                "message": stats.get("message", ""),
                "details": "\n".join(stats.get("details", [])[:100]),
            })
        except Exception as e:
            _logger.warning("[HubSpot Sync] Failed to record sync log: %s", e)

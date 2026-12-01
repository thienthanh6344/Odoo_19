# -*- coding: utf-8 -*-
"""HubSpot Deal Synchronization Service for Task 17."""

import json
import logging
import os
from odoo import _, fields, models
from ..services.hubspot_client import HubSpotClient, HubSpotAPIError

_logger = logging.getLogger(__name__)

DEFAULT_STAGE_MAPPING = {
    "new": "appointmentscheduled",
    "qualified": "qualifiedtobuy",
    "proposition": "presentationscheduled",
    "won": "closedwon",
    "lost": "closedlost",
}


class SgtHubSpotDealService(models.AbstractModel):
    _name = "sgt.hubspot.deal.service"
    _description = "SGT HubSpot Deal Synchronization Service"

    def _get_config(self):
        """Retrieve HubSpot API configuration."""
        ir_param = self.env["ir.config_parameter"].sudo()
        token = os.environ.get("HUBSPOT_ACCESS_TOKEN") or ir_param.get_param("sgt_hubspot.access_token", "")
        return {
            "access_token": (token or "").strip(),
        }

    def _get_stage_mapping(self, stage, lead=None):
        """Map Odoo CRM stage to HubSpot Deal stage."""
        if lead and lead.probability == 0 and not lead.active:
            return "closedlost"

        if not stage:
            return "appointmentscheduled"

        # Check custom configured mapping in ir.config_parameter
        ir_param = self.env["ir.config_parameter"].sudo()
        custom_mapping_raw = ir_param.get_param("sgt_hubspot.stage_mapping", "")
        if custom_mapping_raw:
            try:
                custom_mapping = json.loads(custom_mapping_raw)
                if str(stage.id) in custom_mapping:
                    return custom_mapping[str(stage.id)]
                if stage.name and stage.name.lower() in custom_mapping:
                    return custom_mapping[stage.name.lower()]
            except Exception as e:
                _logger.warning("[HubSpot Deal Sync] Failed to parse custom stage mapping JSON: %s", e)

        # Default fallback mapping
        stage_name = (stage.name or "").strip().lower()
        for key, hubspot_stage in DEFAULT_STAGE_MAPPING.items():
            if key in stage_name:
                return hubspot_stage

        return "appointmentscheduled"

    def _get_owner_mapping(self, user):
        """Map Odoo User to HubSpot Owner ID."""
        if not user:
            return False

        ir_param = self.env["ir.config_parameter"].sudo()
        owner_mapping_raw = ir_param.get_param("sgt_hubspot.owner_mapping", "")
        if owner_mapping_raw:
            try:
                owner_mapping = json.loads(owner_mapping_raw)
                if str(user.id) in owner_mapping:
                    return owner_mapping[str(user.id)]
                if user.login and user.login.lower() in owner_mapping:
                    return owner_mapping[user.login.lower()]
                if user.email and user.email.lower() in owner_mapping:
                    return owner_mapping[user.email.lower()]
            except Exception as e:
                _logger.warning("[HubSpot Deal Sync] Failed to parse custom owner mapping JSON: %s", e)

        return False

    def _resolve_contact_association(self, lead):
        """Build contact association payload if contact has HubSpot Contact ID."""
        partner = lead.partner_id
        if not partner:
            return None

        contact_id = partner.x_hubspot_contact_id if hasattr(partner, "x_hubspot_contact_id") else False
        if not contact_id:
            _logger.info(
                "[HubSpot Deal Sync] Partner #%d ('%s') has no HubSpot Contact ID. Deal created without association.",
                partner.id,
                partner.name,
            )
            return None

        return [
            {
                "to": {"id": str(contact_id)},
                "types": [
                    {
                        "associationCategory": "HUBSPOT_DEFINED",
                        "associationTypeId": 3,  # deal_to_contact
                    }
                ],
            }
        ]

    def _prepare_deal_properties(self, lead):
        """Prepare properties dictionary for HubSpot Deal API."""
        deal_name = (lead.name or f"Deal #{lead.id}").strip()
        amount = str(lead.expected_revenue or 0.0)
        deal_stage = self._get_stage_mapping(lead.stage_id, lead=lead)

        props = {
            "dealname": deal_name,
            "amount": amount,
            "dealstage": deal_stage,
            "pipeline": "default",
        }

        # Owner mapping
        owner_id = self._get_owner_mapping(lead.user_id)
        if owner_id:
            props["hubspot_owner_id"] = str(owner_id)

        # Event and Event Location
        ir_param = self.env["ir.config_parameter"].sudo()
        event_prop = ir_param.get_param("sgt_hubspot.event_property", "event")
        loc_prop = ir_param.get_param("sgt_hubspot.event_location_property", "event_location")

        if hasattr(lead, "x_event") and lead.x_event:
            props[event_prop] = str(lead.x_event).strip()
        if hasattr(lead, "x_event_location") and lead.x_event_location:
            props[loc_prop] = str(lead.x_event_location).strip()

        return props

    def sync_deal(self, lead=None, token_override=None, mock_client_handler=None):
        """
        Synchronize an Odoo crm.lead to a HubSpot Deal.
        Implements duplicate protection (Update if x_hubspot_deal_id exists, else Create).
        Guarantees failure isolation (never crashes Odoo transaction).

        :param lead: crm.lead record, ID, or None
        :param token_override: Optional token string for testing
        :param mock_client_handler: Optional handler for testing
        :return: Dict containing sync result {'success': bool, 'deal_id': str, ...}
        """
        if lead is None:
            if self._name == "crm.lead":
                lead = self
            elif self.env.context.get("active_id"):
                lead = self.env["crm.lead"].browse(self.env.context.get("active_id"))
            elif self.ids:
                lead = self.env["crm.lead"].browse(self.ids[0])
        elif isinstance(lead, (int, str)):
            lead = self.env["crm.lead"].browse(int(lead))
        elif isinstance(lead, (list, tuple)) and lead:
            lead = self.env["crm.lead"].browse(int(lead[0]))

        if not lead:
            return {"success": False, "error": "No lead record specified for sync."}

        lead.ensure_one()
        _logger.info("[HubSpot Deal Sync] Starting sync for Lead #%d ('%s')...", lead.id, lead.name)

        config = self._get_config()
        token = token_override if token_override is not None else config["access_token"]
        ir_param = self.env["ir.config_parameter"].sudo()
        mock_mode = ir_param.get_param("sgt_hubspot.mock_mode", "False").lower() in ("true", "1", "yes")

        if mock_mode and not mock_client_handler and token_override is None:
            import time
            def _internal_mock_deal(action, properties=None, deal_id=None, associations=None):
                if action == "create":
                    d_id = f"HS-DEAL-{int(time.time()*1000)}"
                    return {"id": d_id, "properties": properties or {}, "associations": associations or []}
                elif action == "update":
                    return {"id": deal_id, "properties": properties or {}}
                return {"id": deal_id or "HS-MOCK"}
            mock_client_handler = _internal_mock_deal
            if not token:
                token = "mock_token_for_ui_test"

        if not token and not mock_client_handler:
            msg = "HubSpot Access Token is not configured. Set HUBSPOT_ACCESS_TOKEN or sgt_hubspot.access_token."
            _logger.error("[HubSpot Deal Sync] %s", msg)
            lead.sudo().write({
                "x_hubspot_sync_status": "failed",
                "x_hubspot_sync_error": msg,
            })
            return {"success": False, "error": msg}

        client = HubSpotClient(access_token=token)
        if mock_client_handler:
            client.set_mock_deal_handler(mock_client_handler)

        props = self._prepare_deal_properties(lead)

        try:
            # DUPLICATE PROTECTION LOGIC
            if lead.x_hubspot_deal_id:
                # UPDATE existing HubSpot Deal
                deal_id = str(lead.x_hubspot_deal_id)
                _logger.info("[HubSpot Deal Sync] Updating existing HubSpot Deal ID %s", deal_id)
                client.update_deal(deal_id, props)

                # Associate contact if partner has HubSpot Contact ID
                if lead.partner_id and hasattr(lead.partner_id, "x_hubspot_contact_id") and lead.partner_id.x_hubspot_contact_id:
                    try:
                        client.associate_deal_to_contact(deal_id, str(lead.partner_id.x_hubspot_contact_id))
                    except Exception as assoc_err:
                        _logger.warning("[HubSpot Deal Sync] Warning associating contact: %s", assoc_err)

                lead.sudo().write({
                    "x_hubspot_sync_status": "success",
                    "x_hubspot_sync_date": fields.Datetime.now(),
                    "x_hubspot_sync_error": False,
                })
                _logger.info("[HubSpot Deal Sync] Successfully updated HubSpot Deal ID %s for Lead #%d", deal_id, lead.id)
                return {"success": True, "action": "update", "deal_id": deal_id}

            else:
                # CREATE new HubSpot Deal
                associations = self._resolve_contact_association(lead)
                _logger.info("[HubSpot Deal Sync] Creating new HubSpot Deal for Lead #%d", lead.id)
                result = client.create_deal(props, associations=associations)
                deal_id = str(result.get("id") or "")

                if not deal_id:
                    raise HubSpotAPIError(500, "HubSpot API did not return a valid Deal ID.", "INVALID_RESPONSE")

                lead.sudo().write({
                    "x_hubspot_deal_id": deal_id,
                    "x_hubspot_sync_status": "success",
                    "x_hubspot_sync_date": fields.Datetime.now(),
                    "x_hubspot_sync_error": False,
                })
                _logger.info("[HubSpot Deal Sync] Successfully created HubSpot Deal ID %s for Lead #%d", deal_id, lead.id)
                return {"success": True, "action": "create", "deal_id": deal_id}

        except HubSpotAPIError as err:
            err_msg = f"HubSpot API Error [{err.status_code}] ({err.error_type}): {err.message}"
            _logger.error("[HubSpot Deal Sync] Failed for Lead #%d: %s", lead.id, err_msg)
            lead.sudo().write({
                "x_hubspot_sync_status": "failed",
                "x_hubspot_sync_error": err_msg,
            })
            return {"success": False, "error": err_msg}

        except Exception as exc:
            err_msg = f"Unexpected error during HubSpot Deal sync: {exc}"
            _logger.error("[HubSpot Deal Sync] Failed for Lead #%d: %s", lead.id, err_msg, exc_info=True)
            lead.sudo().write({
                "x_hubspot_sync_status": "failed",
                "x_hubspot_sync_error": err_msg,
            })
            return {"success": False, "error": err_msg}

# -*- coding: utf-8 -*-
"""HubSpot CRM API v3 Client for Contact Synchronization."""

import json
import logging
import time
from datetime import datetime
import requests

_logger = logging.getLogger(__name__)

DEFAULT_PROPERTIES = [
    "firstname",
    "lastname",
    "phone",
    "mobilephone",
    "email",
    "jobtitle",
    "website",
    "country",
    "lastmodifieddate",
    "hs_object_id",
]


class HubSpotAPIError(Exception):
    """Custom Exception for HubSpot API interactions."""

    def __init__(self, status_code, message, error_type="UNKNOWN_ERROR", details=None):
        super().__init__(f"[{status_code}] {error_type}: {message}")
        self.status_code = status_code
        self.message = message
        self.error_type = error_type
        self.details = details or {}


class HubSpotClient:
    """Client for interacting with HubSpot CRM API v3."""

    def __init__(self, access_token=None, base_url="https://api.hubapi.com", timeout=15):
        self.access_token = (access_token or "").strip()
        self.base_url = base_url.rstrip("/")
        self.timeout = timeout
        self._mock_handler = None

    def set_mock_handler(self, handler):
        """Set a custom mock handler for testing without real HubSpot network calls."""
        self._mock_handler = handler

    def _get_headers(self):
        if not self.access_token:
            raise HubSpotAPIError(401, "HubSpot Access Token is not configured.", "INVALID_TOKEN")
        return {
            "Authorization": f"Bearer {self.access_token}",
            "Content-Type": "application/json",
            "Accept": "application/json",
        }

    def fetch_contacts(self, modified_after=None, properties=None, limit_per_page=100, max_pages=None):
        """
        Fetch contacts from HubSpot CRM v3.
        Supports both initial sync (all contacts) and incremental sync (modified_after).
        Handles pagination automatically.

        :param modified_after: datetime or timestamp (ms or ISO string). If set, only contacts modified on/after this time are fetched.
        :param properties: List of HubSpot contact property names.
        :param limit_per_page: Number of records per page (HubSpot max is 100).
        :param max_pages: Maximum pages to retrieve (default: unlimited).
        :return: List of HubSpot contact dictionaries.
        """
        if self._mock_handler:
            return self._mock_handler(modified_after=modified_after, properties=properties, limit=limit_per_page)

        props = properties or DEFAULT_PROPERTIES
        all_contacts = []
        after = None
        page_count = 0

        # Convert modified_after to millisecond timestamp for HubSpot Search API
        modified_after_ms = None
        if modified_after:
            if isinstance(modified_after, (int, float)):
                # If in seconds (< 1e11), convert to ms
                modified_after_ms = int(modified_after * 1000) if modified_after < 1e11 else int(modified_after)
            elif isinstance(modified_after, datetime):
                modified_after_ms = int(modified_after.timestamp() * 1000)
            elif isinstance(modified_after, str) and modified_after.strip():
                try:
                    # Try ISO format
                    dt = datetime.fromisoformat(modified_after.replace("Z", "+00:00"))
                    modified_after_ms = int(dt.timestamp() * 1000)
                except Exception:
                    try:
                        modified_after_ms = int(modified_after.strip())
                    except Exception:
                        _logger.warning("[HubSpot Client] Could not parse modified_after string: %s", modified_after)

        while True:
            page_count += 1
            if max_pages and page_count > max_pages:
                _logger.info("[HubSpot Client] Reached max_pages limit: %d", max_pages)
                break

            try:
                if modified_after_ms:
                    # Incremental fetch using Search API
                    url = f"{self.base_url}/crm/v3/objects/contacts/search"
                    payload = {
                        "filterGroups": [
                            {
                                "filters": [
                                    {
                                        "propertyName": "lastmodifieddate",
                                        "operator": "GTE",
                                        "value": str(modified_after_ms),
                                    }
                                ]
                            }
                        ],
                        "properties": props,
                        "limit": limit_per_page,
                        "sorts": [{"propertyName": "lastmodifieddate", "direction": "ASCENDING"}],
                    }
                    if after:
                        payload["after"] = str(after)

                    response = requests.post(
                        url,
                        headers=self._get_headers(),
                        json=payload,
                        timeout=self.timeout,
                    )
                else:
                    # Initial / Full fetch using GET Contacts
                    url = f"{self.base_url}/crm/v3/objects/contacts"
                    params = {
                        "limit": limit_per_page,
                        "properties": ",".join(props),
                    }
                    if after:
                        params["after"] = str(after)

                    response = requests.get(
                        url,
                        headers=self._get_headers(),
                        params=params,
                        timeout=self.timeout,
                    )

            except requests.exceptions.Timeout as exc:
                _logger.error("[HubSpot Client] Request timed out: %s", exc)
                raise HubSpotAPIError(408, f"HubSpot request timed out after {self.timeout}s", "TIMEOUT")
            except requests.exceptions.ConnectionError as exc:
                _logger.error("[HubSpot Client] Network connection error: %s", exc)
                raise HubSpotAPIError(503, f"Unable to connect to HubSpot API: {exc}", "NETWORK_ERROR")
            except HubSpotAPIError:
                raise
            except Exception as exc:
                _logger.error("[HubSpot Client] Unexpected request exception: %s", exc)
                raise HubSpotAPIError(500, f"Unexpected request failure: {exc}", "REQUEST_FAILED")

            # Check HTTP Status Code
            status = response.status_code
            if status == 401:
                _logger.error("[HubSpot Client] HTTP 401 Unauthorized - Invalid Access Token")
                raise HubSpotAPIError(401, "Invalid or expired HubSpot Access Token.", "UNAUTHORIZED")
            elif status == 403:
                _logger.error("[HubSpot Client] HTTP 403 Forbidden - Insufficient Permissions")
                raise HubSpotAPIError(403, "HubSpot Access Forbidden. Check API scopes.", "FORBIDDEN")
            elif status == 429:
                _logger.warning("[HubSpot Client] HTTP 429 Rate Limit Exceeded")
                raise HubSpotAPIError(429, "HubSpot API rate limit exceeded.", "RATE_LIMIT")
            elif status >= 500:
                _logger.error("[HubSpot Client] HTTP %d Server Error from HubSpot", status)
                raise HubSpotAPIError(status, f"HubSpot server error (HTTP {status}).", "SERVER_ERROR")
            elif not response.ok:
                try:
                    err_json = response.json()
                    msg = err_json.get("message", response.text)
                except Exception:
                    msg = response.text
                _logger.error("[HubSpot Client] HTTP %d: %s", status, msg)
                raise HubSpotAPIError(status, f"HubSpot API error: {msg}", "API_ERROR")

            try:
                data = response.json()
            except Exception as exc:
                _logger.error("[HubSpot Client] Failed to parse JSON response: %s", exc)
                raise HubSpotAPIError(500, "Invalid JSON received from HubSpot API.", "INVALID_JSON")

            results = data.get("results") or []
            all_contacts.extend(results)

            # Check pagination
            paging = data.get("paging", {})
            next_page = paging.get("next", {})
            after = next_page.get("after")

            if not after:
                break

        _logger.info("[HubSpot Client] Successfully fetched %d contacts across %d page(s).", len(all_contacts), page_count)
        return all_contacts

    def set_mock_deal_handler(self, handler):
        """Set a custom mock handler for deal operations during testing."""
        self._mock_deal_handler = handler

    def _handle_response(self, response, action_name="Deal operation"):
        """Standardized error check for HubSpot HTTP responses."""
        status = response.status_code
        if status == 401:
            _logger.error("[HubSpot Client] HTTP 401 Unauthorized - Invalid Access Token")
            raise HubSpotAPIError(401, "Invalid or expired HubSpot Access Token.", "UNAUTHORIZED")
        elif status == 403:
            _logger.error("[HubSpot Client] HTTP 403 Forbidden - Insufficient Permissions")
            raise HubSpotAPIError(403, "HubSpot Access Forbidden. Check API scopes.", "FORBIDDEN")
        elif status == 404:
            try:
                err_json = response.json()
                msg = err_json.get("message", response.text)
            except Exception:
                err_json = {}
                msg = response.text
            _logger.warning("[HubSpot Client] HTTP 404 Not Found during %s: %s", action_name, msg)
            raise HubSpotAPIError(404, f"Resource not found: {msg}", "NOT_FOUND", details=err_json)
        elif status == 409:
            try:
                err_json = response.json()
                msg = err_json.get("message", response.text)
            except Exception:
                err_json = {}
                msg = response.text
            _logger.warning("[HubSpot Client] HTTP 409 Conflict during %s: %s", action_name, msg)
            raise HubSpotAPIError(409, f"Conflict: {msg}", "CONFLICT", details=err_json)
        elif status == 429:
            _logger.warning("[HubSpot Client] HTTP 429 Rate Limit Exceeded")
            raise HubSpotAPIError(429, "HubSpot API rate limit exceeded.", "RATE_LIMIT")
        elif status >= 500:
            _logger.error("[HubSpot Client] HTTP %d Server Error from HubSpot", status)
            raise HubSpotAPIError(status, f"HubSpot server error (HTTP {status}).", "SERVER_ERROR")
        elif not response.ok:
            try:
                err_json = response.json()
                msg = err_json.get("message", response.text)
            except Exception:
                err_json = {}
                msg = response.text
            _logger.error("[HubSpot Client] HTTP %d during %s: %s", status, action_name, msg)
            raise HubSpotAPIError(status, f"HubSpot API error: {msg}", "API_ERROR", details=err_json)

        if response.text and response.text.strip():
            try:
                return response.json()
            except Exception as exc:
                _logger.error("[HubSpot Client] Failed to parse JSON response: %s", exc)
                raise HubSpotAPIError(500, "Invalid JSON received from HubSpot API.", "INVALID_JSON")
        return {}

    def create_deal(self, properties, associations=None):
        """
        Create a new Deal in HubSpot CRM v3.
        :param properties: Dictionary of deal properties (dealname, amount, dealstage, pipeline, etc.)
        :param associations: Optional list of association definitions (e.g. to contacts)
        :return: Dict of created HubSpot Deal record
        """
        if getattr(self, "_mock_deal_handler", None):
            return self._mock_deal_handler("create", properties=properties, associations=associations)

        url = f"{self.base_url}/crm/v3/objects/deals"
        payload = {"properties": properties}
        if associations:
            payload["associations"] = associations

        try:
            response = requests.post(
                url,
                headers=self._get_headers(),
                json=payload,
                timeout=self.timeout,
            )
        except requests.exceptions.Timeout as exc:
            _logger.error("[HubSpot Client] Create deal request timed out: %s", exc)
            raise HubSpotAPIError(408, f"HubSpot request timed out after {self.timeout}s", "TIMEOUT")
        except requests.exceptions.ConnectionError as exc:
            _logger.error("[HubSpot Client] Network connection error: %s", exc)
            raise HubSpotAPIError(503, f"Unable to connect to HubSpot API: {exc}", "NETWORK_ERROR")

        return self._handle_response(response, action_name="Create Deal")

    def update_deal(self, deal_id, properties):
        """
        Update an existing Deal in HubSpot CRM v3.
        :param deal_id: HubSpot Deal ID
        :param properties: Dictionary of properties to update
        :return: Dict of updated HubSpot Deal record
        """
        if getattr(self, "_mock_deal_handler", None):
            return self._mock_deal_handler("update", deal_id=deal_id, properties=properties)

        url = f"{self.base_url}/crm/v3/objects/deals/{deal_id}"
        payload = {"properties": properties}

        try:
            response = requests.patch(
                url,
                headers=self._get_headers(),
                json=payload,
                timeout=self.timeout,
            )
        except requests.exceptions.Timeout as exc:
            _logger.error("[HubSpot Client] Update deal request timed out: %s", exc)
            raise HubSpotAPIError(408, f"HubSpot request timed out after {self.timeout}s", "TIMEOUT")
        except requests.exceptions.ConnectionError as exc:
            _logger.error("[HubSpot Client] Network connection error: %s", exc)
            raise HubSpotAPIError(503, f"Unable to connect to HubSpot API: {exc}", "NETWORK_ERROR")

        return self._handle_response(response, action_name="Update Deal")

    def associate_deal_to_contact(self, deal_id, contact_id):
        """
        Associate a HubSpot Deal with a HubSpot Contact.
        :param deal_id: HubSpot Deal ID
        :param contact_id: HubSpot Contact ID
        :return: Dict or bool
        """
        if getattr(self, "_mock_deal_handler", None):
            return self._mock_deal_handler("associate", deal_id=deal_id, contact_id=contact_id)

        url = f"{self.base_url}/crm/v3/objects/deals/{deal_id}/associations/contacts/{contact_id}/deal_to_contact"

        try:
            response = requests.put(
                url,
                headers=self._get_headers(),
                timeout=self.timeout,
            )
        except requests.exceptions.Timeout as exc:
            _logger.error("[HubSpot Client] Associate deal request timed out: %s", exc)
            raise HubSpotAPIError(408, f"HubSpot request timed out after {self.timeout}s", "TIMEOUT")
        except requests.exceptions.ConnectionError as exc:
            _logger.error("[HubSpot Client] Network connection error: %s", exc)
            raise HubSpotAPIError(503, f"Unable to connect to HubSpot API: {exc}", "NETWORK_ERROR")

        return self._handle_response(response, action_name="Associate Deal to Contact")

    def get_deal(self, deal_id, properties=None):
        """
        Retrieve a Deal from HubSpot CRM v3 by ID.
        :param deal_id: HubSpot Deal ID
        :param properties: List of properties to retrieve
        :return: Dict of HubSpot Deal record
        """
        if getattr(self, "_mock_deal_handler", None):
            return self._mock_deal_handler("get", deal_id=deal_id)

        url = f"{self.base_url}/crm/v3/objects/deals/{deal_id}"
        params = {}
        if properties:
            params["properties"] = ",".join(properties)

        try:
            response = requests.get(
                url,
                headers=self._get_headers(),
                params=params,
                timeout=self.timeout,
            )
        except requests.exceptions.Timeout as exc:
            _logger.error("[HubSpot Client] Get deal request timed out: %s", exc)
            raise HubSpotAPIError(408, f"HubSpot request timed out after {self.timeout}s", "TIMEOUT")
        except requests.exceptions.ConnectionError as exc:
            _logger.error("[HubSpot Client] Network connection error: %s", exc)
            raise HubSpotAPIError(503, f"Unable to connect to HubSpot API: {exc}", "NETWORK_ERROR")

        return self._handle_response(response, action_name="Get Deal")

    def set_mock_contact_write_handler(self, handler):
        """Set a custom mock handler for outbound contact operations during testing."""
        self._mock_contact_write_handler = handler

    def create_contact(self, properties):
        """
        Create a new Contact in HubSpot CRM v3.
        :param properties: Dictionary of contact properties (firstname, lastname, email, phone, etc.)
        :return: Dict of created HubSpot Contact record
        """
        if getattr(self, "_mock_contact_write_handler", None):
            return self._mock_contact_write_handler("create", properties=properties)

        url = f"{self.base_url}/crm/v3/objects/contacts"
        payload = {"properties": properties}

        try:
            response = requests.post(
                url,
                headers=self._get_headers(),
                json=payload,
                timeout=self.timeout,
            )
        except requests.exceptions.Timeout as exc:
            _logger.error("[HubSpot Client] Create contact request timed out: %s", exc)
            raise HubSpotAPIError(408, f"HubSpot request timed out after {self.timeout}s", "TIMEOUT")
        except requests.exceptions.ConnectionError as exc:
            _logger.error("[HubSpot Client] Network connection error: %s", exc)
            raise HubSpotAPIError(503, f"Unable to connect to HubSpot API: {exc}", "NETWORK_ERROR")

        return self._handle_response(response, action_name="Create Contact")

    def search_contacts(self, filter_groups=None, filters=None, properties=None, limit=10):
        """
        Search contacts in HubSpot CRM v3 using Search API.
        POST /crm/v3/objects/contacts/search
        """
        if getattr(self, "_mock_contact_write_handler", None):
            return self._mock_contact_write_handler("search", filter_groups=filter_groups, filters=filters, limit=limit)

        url = f"{self.base_url}/crm/v3/objects/contacts/search"
        payload = {
            "limit": min(limit, 100),
            "properties": properties or DEFAULT_PROPERTIES,
        }
        if filter_groups:
            payload["filterGroups"] = filter_groups
        elif filters:
            payload["filterGroups"] = [{"filters": filters}]

        try:
            response = requests.post(
                url,
                headers=self._get_headers(),
                json=payload,
                timeout=self.timeout,
            )
        except requests.exceptions.Timeout as exc:
            _logger.error("[HubSpot Client] Search contact request timed out: %s", exc)
            raise HubSpotAPIError(408, f"HubSpot request timed out after {self.timeout}s", "TIMEOUT")
        except requests.exceptions.ConnectionError as exc:
            _logger.error("[HubSpot Client] Network connection error: %s", exc)
            raise HubSpotAPIError(503, f"Unable to connect to HubSpot API: {exc}", "NETWORK_ERROR")

        return self._handle_response(response, action_name="Search Contacts")

    def search_contact_by_email(self, email, properties=None):
        """Find a single contact by exact email match."""
        if not email or not str(email).strip():
            return None
        clean_email = str(email).strip().lower()
        filters = [{
            "propertyName": "email",
            "operator": "EQ",
            "value": clean_email,
        }]
        res = self.search_contacts(filters=filters, properties=properties, limit=1)
        results = res.get("results") or []
        return results[0] if results else None

    def search_contact_by_phone(self, phone, properties=None):
        """
        Find a single contact by equivalent phone number (supports formatted, international, domestic).
        """
        if not phone or not str(phone).strip():
            return None
        import re
        raw = str(phone).strip()
        digits = re.sub(r"\D", "", raw)
        variants = {raw}
        if digits:
            variants.add(digits)
            if digits.startswith("84") and len(digits) >= 10:
                domestic = "0" + digits[2:]
                variants.add(domestic)
                variants.add(f"+{digits}")
                if len(domestic) == 10:
                    variants.add(f"+84 {domestic[1:3]} {domestic[3:6]} {domestic[6:8]} {domestic[8:]}")
                    variants.add(f"+84 {domestic[1:]}")
            elif digits.startswith("0") and len(digits) >= 9:
                intl = "84" + digits[1:]
                variants.add(f"+{intl}")
                variants.add(intl)
                if len(digits) == 10:
                    variants.add(f"+84 {digits[1:3]} {digits[3:6]} {digits[6:8]} {digits[8:]}")
                    variants.add(f"+84 {digits[1:]}")

        filter_groups = []
        for v in variants:
            filter_groups.append({"filters": [{"propertyName": "phone", "operator": "EQ", "value": v}]})
            filter_groups.append({"filters": [{"propertyName": "mobilephone", "operator": "EQ", "value": v}]})

        res = self.search_contacts(filter_groups=filter_groups, properties=properties, limit=1)
        results = res.get("results") or []
        return results[0] if results else None

    def update_contact(self, contact_id, properties):
        """
        Update an existing Contact in HubSpot CRM v3.
        :param contact_id: HubSpot Contact ID (Real numeric/alphanumeric ID)
        :param properties: Dictionary of properties to update
        :return: Dict of updated HubSpot Contact record
        """
        clean_id = str(contact_id or "").strip()
        if clean_id.startswith("HS-CNT-"):
            raise HubSpotAPIError(400, f"Cannot update with fake ID format: {clean_id}", "INVALID_ID")

        if getattr(self, "_mock_contact_write_handler", None):
            return self._mock_contact_write_handler("update", contact_id=clean_id, properties=properties)

        url = f"{self.base_url}/crm/v3/objects/contacts/{clean_id}"
        payload = {"properties": properties}

        try:
            response = requests.patch(
                url,
                headers=self._get_headers(),
                json=payload,
                timeout=self.timeout,
            )
        except requests.exceptions.Timeout as exc:
            _logger.error("[HubSpot Client] Update contact request timed out: %s", exc)
            raise HubSpotAPIError(408, f"HubSpot request timed out after {self.timeout}s", "TIMEOUT")
        except requests.exceptions.ConnectionError as exc:
            _logger.error("[HubSpot Client] Network connection error: %s", exc)
            raise HubSpotAPIError(503, f"Unable to connect to HubSpot API: {exc}", "NETWORK_ERROR")

        return self._handle_response(response, action_name="Update Contact")

    def get_contact(self, contact_id, properties=None):
        """
        Retrieve a Contact from HubSpot CRM v3 by ID.
        :param contact_id: HubSpot Contact ID (Real numeric/alphanumeric ID)
        :param properties: List of properties to retrieve
        :return: Dict of HubSpot Contact record
        """
        clean_id = str(contact_id or "").strip()
        if clean_id.startswith("HS-CNT-"):
            raise HubSpotAPIError(400, f"Cannot get contact with fake ID format: {clean_id}", "INVALID_ID")

        if getattr(self, "_mock_contact_write_handler", None):
            return self._mock_contact_write_handler("get", contact_id=clean_id)

        url = f"{self.base_url}/crm/v3/objects/contacts/{clean_id}"
        params = {}
        if properties:
            params["properties"] = ",".join(properties)

        try:
            response = requests.get(
                url,
                headers=self._get_headers(),
                params=params,
                timeout=self.timeout,
            )
        except requests.exceptions.Timeout as exc:
            _logger.error("[HubSpot Client] Get contact request timed out: %s", exc)
            raise HubSpotAPIError(408, f"HubSpot request timed out after {self.timeout}s", "TIMEOUT")
        except requests.exceptions.ConnectionError as exc:
            _logger.error("[HubSpot Client] Network connection error: %s", exc)
            raise HubSpotAPIError(503, f"Unable to connect to HubSpot API: {exc}", "NETWORK_ERROR")

        return self._handle_response(response, action_name="Get Contact")


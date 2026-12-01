import http.client
import logging
import socket
import xmlrpc.client
from urllib.parse import urlparse

from odoo import _, api, fields, models
from odoo.exceptions import UserError, ValidationError


_logger = logging.getLogger(__name__)


class _TimeoutTransport(xmlrpc.client.Transport):
    """XML-RPC transport with a timeout for HTTP endpoints."""

    def __init__(self, timeout):
        super().__init__()
        self._timeout = timeout

    def make_connection(self, host):
        if self._connection and host == self._connection[0]:
            return self._connection[1]
        self._connection = (
            host,
            http.client.HTTPConnection(host, timeout=self._timeout),
        )
        return self._connection[1]


class _TimeoutSafeTransport(xmlrpc.client.SafeTransport):
    """XML-RPC transport with a timeout for HTTPS endpoints."""

    def __init__(self, timeout):
        super().__init__()
        self._timeout = timeout

    def make_connection(self, host):
        if self._connection and host == self._connection[0]:
            return self._connection[1]
        self._connection = (
            host,
            http.client.HTTPSConnection(
                host,
                timeout=self._timeout,
                context=self.context,
            ),
        )
        return self._connection[1]


class SgtRemoteOdoo(models.Model):
    _name = "sgt.remote.odoo"
    _description = "SGT Remote Odoo Configuration"
    _rec_name = "name"

    name = fields.Char(required=True, default="Odoo 2")
    active = fields.Boolean(default=True)
    url = fields.Char(
        required=True,
        help="Base URL only, for example http://odoo2:8069",
    )
    database = fields.Char(required=True)
    login = fields.Char(required=True)
    password = fields.Char(
        required=True,
        copy=False,
        groups="base.group_system",
    )
    timeout_seconds = fields.Integer(required=True, default=10)

    @api.constrains("url")
    def _check_url(self):
        for record in self:
            parsed = urlparse((record.url or "").strip())
            if parsed.scheme not in ("http", "https") or not parsed.netloc:
                raise ValidationError(
                    _("Remote URL must be a complete HTTP or HTTPS base URL.")
                )

    @api.constrains("timeout_seconds")
    def _check_timeout(self):
        for record in self:
            if not 1 <= record.timeout_seconds <= 120:
                raise ValidationError(
                    _("Timeout must be between 1 and 120 seconds.")
                )

    @api.model
    def get_active_config(self):
        configs = self.search([("active", "=", True)], limit=2)

        if not configs:
            raise UserError(
                _(
                    "No active Odoo 2 configuration was found. "
                    "Ask an administrator to configure it."
                )
            )
        if len(configs) > 1:
            raise UserError(
                _(
                    "More than one active Odoo 2 configuration exists. "
                    "Keep exactly one active configuration."
                )
            )

        config = configs[0]
        missing = [
            label
            for label, value in (
                (_("URL"), config.url),
                (_("Database"), config.database),
                (_("Login"), config.login),
                (_("Password"), config.password),
            )
            if not value
        ]

        if missing:
            raise UserError(
                _("The active Odoo 2 configuration is incomplete: %s.")
                % ", ".join(missing)
            )

        return config

    def _proxies(self):
        self.ensure_one()
        base_url = self.url.strip().rstrip("/")
        transport_class = (
            _TimeoutSafeTransport
            if base_url.startswith("https://")
            else _TimeoutTransport
        )

        common = xmlrpc.client.ServerProxy(
            "%s/xmlrpc/2/common" % base_url,
            allow_none=True,
            use_builtin_types=True,
            transport=transport_class(self.timeout_seconds),
        )
        object_proxy = xmlrpc.client.ServerProxy(
            "%s/xmlrpc/2/object" % base_url,
            allow_none=True,
            use_builtin_types=True,
            transport=transport_class(self.timeout_seconds),
        )
        return common, object_proxy

    @staticmethod
    def _fault_message(fault):
        text = (fault.faultString or "").lower()
        if any(
            token in text
            for token in (
                "access",
                "permission",
                "not allowed",
                "forbidden",
            )
        ):
            return _(
                "Odoo 2 denied permission for the remote user "
                "to read or modify Contacts."
            )

        return _(
            "Odoo 2 rejected the XML-RPC request (fault code %s)."
        ) % fault.faultCode

    @classmethod
    def _call(cls, proxy, method, *args):
        try:
            return getattr(proxy, method)(*args)
        except socket.timeout as error:
            raise UserError(
                _("Connection to Odoo 2 timed out.")
            ) from error
        except xmlrpc.client.Fault as error:
            raise UserError(cls._fault_message(error)) from error
        except xmlrpc.client.ProtocolError as error:
            raise UserError(
                _("Odoo 2 returned an HTTP protocol error (%s).")
                % error.errcode
            ) from error
        except (OSError, http.client.HTTPException) as error:
            raise UserError(
                _("Could not connect to Odoo 2: %s") % str(error)
            ) from error

    def _auto_create_remote_field(self, object_proxy, user_id, field_name, field_type):
        """Tự tạo custom field trên Odoo 2 res.partner nếu thiếu (yêu cầu Col 9)."""
        if not field_name.startswith("x_"):
            _logger.warning(
                "Contact sync: Cannot auto-create remote field %s; must start with 'x_'",
                field_name,
            )
            return False

        try:
            model_ids = self._call(
                object_proxy,
                "execute_kw",
                self.database,
                user_id,
                self.password,
                "ir.model",
                "search",
                [[("model", "=", "res.partner")]],
            )
            if not model_ids:
                return False

            label = (
                field_name.replace("x_custome_fields_", "")
                .replace("x_", "")
                .replace("_", " ")
                .title()
            )
            self._call(
                object_proxy,
                "execute_kw",
                self.database,
                user_id,
                self.password,
                "ir.model.fields",
                "create",
                [
                    {
                        "name": field_name,
                        "field_description": label,
                        "model_id": model_ids[0],
                        "ttype": field_type,
                    }
                ],
            )
            _logger.info(
                "Contact sync: Auto-created missing field %s (%s) on remote Odoo 2 res.partner",
                field_name,
                field_type,
            )
            return True
        except Exception as error:
            _logger.warning(
                "Contact sync: Failed to auto-create missing field %s on Odoo 2: %s",
                field_name,
                error,
            )
            return False

    def sync_partner_by_phone(
        self,
        partner_values,
        remote_custom_values=None,
    ):
        """Create or update a remote Contact by phone."""
        self.ensure_one()
        common, object_proxy = self._proxies()

        user_id = self._call(
            common,
            "authenticate",
            self.database,
            self.login,
            self.password,
            {},
        )
        if not user_id:
            raise UserError(
                _(
                    "Odoo 2 authentication failed. Check the remote "
                    "database, login, and password."
                )
            )

        SUPPORTED_SCALAR_TYPES = (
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

        remote_values = {k: v for k, v in partner_values.items() if not k.startswith("x_hubspot_")}
        if "mobile" in remote_values:
            remote_base_fields = self._call(
                object_proxy,
                "execute_kw",
                self.database,
                user_id,
                self.password,
                "res.partner",
                "fields_get",
                [["mobile"]],
                {"attributes": ["type"]},
            )
            if "mobile" not in remote_base_fields:
                remote_values.pop("mobile", None)
        if remote_custom_values:
            remote_fields = self._call(
                object_proxy,
                "execute_kw",
                self.database,
                user_id,
                self.password,
                "res.partner",
                "fields_get",
                [list(remote_custom_values)],
                {"attributes": ["type"]},
            )

            for field_name, (source_type, value) in remote_custom_values.items():
                remote_type = remote_fields.get(field_name, {}).get("type")

                if not remote_type:
                    # Tự động tạo custom field trên Odoo 2 nếu thiếu (theo yêu cầu Col 9)
                    if self._auto_create_remote_field(
                        object_proxy, user_id, field_name, source_type
                    ):
                        remote_values[field_name] = value
                    else:
                        _logger.warning(
                            "Contact sync: Odoo 2 lacks optional field %s",
                            field_name,
                        )
                elif remote_type != source_type:
                    _logger.warning(
                        "Contact sync: Odoo 2 field %s has type %s; expected %s",
                        field_name,
                        remote_type,
                        source_type,
                    )
                elif remote_type not in SUPPORTED_SCALAR_TYPES:
                    _logger.warning(
                        "Contact sync: Odoo 2 field %s has unsupported type %s",
                        field_name,
                        remote_type,
                    )
                else:
                    remote_values[field_name] = value

        arguments = [
            self.database,
            user_id,
            self.password,
            "res.partner",
            "search_read",
            [[("phone", "=", partner_values["phone"])]],
            {
                "fields": ["id"],
                "limit": 2,
                "context": {"active_test": False},
            },
        ]
        matches = self._call(
            object_proxy,
            "execute_kw",
            *arguments,
        )

        if len(matches) > 1:
            raise UserError(
                _(
                    "Odoo 2 has more than one Contact with this "
                    "phone number; synchronization is ambiguous."
                )
            )

        if matches:
            remote_partner_id = matches[0]["id"]
            self._call(
                object_proxy,
                "execute_kw",
                self.database,
                user_id,
                self.password,
                "res.partner",
                "write",
                [[remote_partner_id], remote_values],
            )
            return remote_partner_id, False

        remote_partner_id = self._call(
            object_proxy,
            "execute_kw",
            self.database,
            user_id,
            self.password,
            "res.partner",
            "create",
            [remote_values],
        )
        return remote_partner_id, True
# -*- coding: utf-8 -*-
from odoo import _, api, fields, models


class CrmLead(models.Model):
    _inherit = "crm.lead"

    gsheet_sync_state = fields.Selection(
        [
            ("not_synced", "Not Synced"),
            ("in_queue", "In Queue"),
            ("success", "Synced"),
            ("failed", "Failed"),
        ],
        string="Google Sheet Sync",
        default="not_synced",
        copy=False,
        readonly=True,
        index=True,
        tracking=True,
    )
    gsheet_last_sync = fields.Datetime(
        string="Last GSheet Sync",
        copy=False,
        readonly=True,
    )
    gsheet_last_error = fields.Text(
        string="Last GSheet Error",
        copy=False,
        readonly=True,
    )
    gsheet_queue_ids = fields.One2many(
        "sgt.deal.gsheet.queue",
        "lead_id",
        string="Google Sheet Queue Records",
        readonly=True,
    )
    gsheet_queue_count = fields.Integer(
        string="GSheet Logs Count",
        compute="_compute_gsheet_queue_count",
    )

    @api.depends("gsheet_queue_ids")
    def _compute_gsheet_queue_count(self):
        for lead in self:
            lead.gsheet_queue_count = len(lead.gsheet_queue_ids)

    def _prepare_gsheet_row(self):
        """
        Extract and format exactly the 11 required monitoring columns:
        1. Deal ID
        2. Deal Name
        3. Contact
        4. Phone
        5. Email
        6. Amount
        7. Salesperson
        8. Event
        9. Event Location
        10. Created Date
        11. Sync Odoo2 Status
        """
        self.ensure_one()
        deal_id = self.x_deal_id or (f"NL{self.id}" if self.id else "")
        deal_name = self.name or ""
        contact = self.partner_id.name or self.contact_name or ""
        phone = self.phone or self.mobile or ""
        email = self.email_from or ""
        amount = float(self.expected_revenue or 0.0)
        salesperson = self.user_id.name if self.user_id else "Unassigned"
        event = getattr(self, "sgt_event", False) or getattr(self, "x_event", "") or ""
        event_location = getattr(self, "sgt_event_location", False) or getattr(self, "x_event_location", "") or ""
        created_date = fields.Datetime.to_string(self.create_date) if self.create_date else fields.Datetime.to_string(fields.Datetime.now())
        sync_odoo2_status = getattr(self, "deal_sync_state", "not_synced") or "not_synced"

        return [
            deal_id,
            deal_name,
            contact,
            phone,
            email,
            amount,
            salesperson,
            event,
            event_location,
            created_date,
            sync_odoo2_status,
        ]

    def action_sync_to_gsheet(self):
        """Action button to manually trigger synchronization of selected Deals to Google Sheet."""
        queue_model = self.env["sgt.deal.gsheet.queue"]
        queued = queue_model._enqueue_leads(self, sync_type="manual")
        return {
            "type": "ir.actions.client",
            "tag": "display_notification",
            "params": {
                "title": _("Google Sheet Sync"),
                "message": _("Enqueued %d Deal(s) for Google Sheet synchronization.") % len(queued),
                "type": "info",
                "sticky": False,
            },
        }

    def action_view_gsheet_queues(self):
        """Smart button action to view queue and log history for this Deal."""
        self.ensure_one()
        return {
            "name": _("Google Sheet Queue History"),
            "type": "ir.actions.act_window",
            "res_model": "sgt.deal.gsheet.queue",
            "view_mode": "list,form",
            "domain": [("lead_id", "=", self.id)],
            "context": {"default_lead_id": self.id},
        }

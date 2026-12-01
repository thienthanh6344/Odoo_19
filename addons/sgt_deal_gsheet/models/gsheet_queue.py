# -*- coding: utf-8 -*-
import json
import logging
from odoo import _, api, fields, models

_logger = logging.getLogger(__name__)


class SgtDealGSheetQueue(models.Model):
    _name = "sgt.deal.gsheet.queue"
    _description = "Google Sheet Deal Sync Queue"
    _order = "create_date desc, id desc"

    name = fields.Char(
        string="Queue Reference",
        compute="_compute_name",
        store=True,
    )
    lead_id = fields.Many2one(
        "crm.lead",
        string="CRM Deal",
        required=True,
        ondelete="cascade",
        index=True,
    )
    deal_name = fields.Char(
        string="Deal Name",
        related="lead_id.name",
        store=True,
        readonly=True,
    )
    deal_x_id = fields.Char(
        string="Deal External ID",
        related="lead_id.x_deal_id",
        store=True,
        readonly=True,
    )
    state = fields.Selection(
        [
            ("draft", "In Queue"),
            ("processing", "Processing"),
            ("done", "Synced"),
            ("failed", "Failed"),
        ],
        string="Sync Status",
        default="draft",
        index=True,
        copy=False,
    )
    retry_count = fields.Integer(
        string="Retry Count",
        default=0,
        copy=False,
    )
    max_retries = fields.Integer(
        string="Max Retries",
        default=5,
    )
    last_attempt = fields.Datetime(
        string="Last Attempt",
        copy=False,
    )
    error_message = fields.Text(
        string="Last Error",
        copy=False,
    )
    row_data = fields.Text(
        string="Google Sheet Row (JSON)",
        help="The 11-column row payload to append to Google Sheet",
    )
    sync_type = fields.Selection(
        [
            ("wizard", "Bulk Deal Wizard"),
            ("manual", "Manual Trigger"),
            ("cron", "Cron Auto-Retry"),
            ("lead_create", "Deal Creation"),
        ],
        string="Sync Source",
        default="wizard",
    )
    log_ids = fields.One2many(
        "sgt.deal.gsheet.log",
        "queue_id",
        string="Execution Logs",
        readonly=True,
    )

    @api.depends("lead_id", "create_date")
    def _compute_name(self):
        for rec in self:
            deal_ref = rec.deal_x_id or (f"Deal#{rec.lead_id.id}" if rec.lead_id else "New")
            rec.name = f"GSQ/{rec.id or 'New'}-{deal_ref}"

    @api.model
    def _enqueue_leads(self, leads, sync_type="wizard"):
        """
        Safely enqueue CRM Deals to be synchronized with Google Sheet.
        FAILURE ISOLATION GUARANTEE: This method wraps all logic in try-except
        to ensure Deal creation transactions NEVER fail due to Google Sheet errors.
        """
        queued_records = self.env["sgt.deal.gsheet.queue"]
        if not leads:
            return queued_records

        try:
            IrParam = self.env["ir.config_parameter"].sudo()
            auto_sync = IrParam.get_param("sgt_deal_gsheet.auto_sync", "True").lower() in ("true", "1", "yes")
            max_retries = int(IrParam.get_param("sgt_deal_gsheet.max_retries", 5))

            for lead in leads:
                try:
                    row_values = lead._prepare_gsheet_row()
                    queue_item = self.create({
                        "lead_id": lead.id,
                        "state": "draft",
                        "retry_count": 0,
                        "max_retries": max_retries,
                        "sync_type": sync_type,
                        "row_data": json.dumps(row_values, ensure_ascii=False),
                    })
                    lead.sudo().write({"gsheet_sync_state": "in_queue"})
                    queued_records |= queue_item

                    if auto_sync:
                        queue_item.action_process()
                except Exception as lead_err:
                    _logger.exception("Task 13: Error queuing individual deal ID %s: %s", lead.id, lead_err)
        except Exception as e:
            _logger.exception("Task 13: Critical error in _enqueue_leads: %s", e)

        return queued_records

    def action_process(self):
        """Process queued records and send them to Google Sheet."""
        Service = self.env["sgt.deal.gsheet.service"]
        for record in self:
            if not record.lead_id.exists():
                record.write({
                    "state": "failed",
                    "error_message": "CRM Deal record no longer exists.",
                    "last_attempt": fields.Datetime.now(),
                })
                continue

            record.write({
                "state": "processing",
                "last_attempt": fields.Datetime.now(),
                "retry_count": record.retry_count + 1,
            })

            # Refresh row data with latest lead fields (especially Odoo 2 sync state)
            row_values = record.lead_id._prepare_gsheet_row()
            record.row_data = json.dumps(row_values, ensure_ascii=False)

            success, message, details = Service.append_deal_row(row_values)

            # Record log entry
            config = Service._get_config()
            self.env["sgt.deal.gsheet.log"].sudo().create({
                "queue_id": record.id,
                "lead_id": record.lead_id.id,
                "status": "success" if success else "error",
                "mode": config.get("mode", "mock"),
                "payload": json.dumps(row_values, ensure_ascii=False),
                "response": json.dumps(details or {}, ensure_ascii=False),
                "error_message": False if success else message,
            })

            if success:
                record.write({
                    "state": "done",
                    "error_message": False,
                })
                record.lead_id.sudo().write({
                    "gsheet_sync_state": "success",
                    "gsheet_last_sync": fields.Datetime.now(),
                    "gsheet_last_error": False,
                })
            else:
                record.write({
                    "state": "failed",
                    "error_message": message,
                })
                record.lead_id.sudo().write({
                    "gsheet_sync_state": "failed",
                    "gsheet_last_error": message,
                })

        return True

    def action_retry(self):
        """Manual retry action from UI."""
        self.ensure_one()
        self.error_message = False
        self.action_process()
        if self.state == "done":
            return {
                "type": "ir.actions.client",
                "tag": "display_notification",
                "params": {
                    "title": _("Google Sheet Sync"),
                    "message": _("Deal %s logged to Google Sheet successfully.") % (self.deal_x_id or self.deal_name),
                    "type": "success",
                    "sticky": False,
                },
            }
        else:
            return {
                "type": "ir.actions.client",
                "tag": "display_notification",
                "params": {
                    "title": _("Google Sheet Sync Failed"),
                    "message": self.error_message or _("Unknown error during Google Sheet synchronization."),
                    "type": "danger",
                    "sticky": True,
                },
            }

    @api.model
    def cron_process_queue(self, batch_size=50):
        """Cron task to automatically retry pending or failed items in the queue."""
        failed_or_draft = self.search([
            ("state", "in", ["draft", "failed"]),
            ("retry_count", "<", 5),
        ], limit=batch_size, order="create_date asc")

        _logger.info("Task 13 (Cron): Found %d queue items to process/retry", len(failed_or_draft))
        for item in failed_or_draft:
            try:
                item.action_process()
            except Exception as e:
                _logger.exception("Task 13 (Cron): Error processing queue item %d: %s", item.id, e)
        return True

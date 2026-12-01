# -*- coding: utf-8 -*-
import logging
from odoo import _, api, fields, models

_logger = logging.getLogger(__name__)


class SgtGSheetImportJob(models.Model):
    _name = "sgt.gsheet.import.job"
    _description = "Google Sheet CRM Import Execution Job"
    _order = "create_date desc, id desc"

    name = fields.Char(
        string="Job Reference",
        readonly=True,
        default=lambda self: _("New Import Job"),
    )
    start_time = fields.Datetime(
        string="Started At",
        readonly=True,
    )
    end_time = fields.Datetime(
        string="Finished At",
        readonly=True,
    )
    state = fields.Selection(
        [
            ("draft", "Draft"),
            ("running", "Running"),
            ("done", "Completed"),
            ("failed", "Failed"),
        ],
        string="Job Status",
        default="draft",
        readonly=True,
        index=True,
    )
    total_rows = fields.Integer(
        string="Total Rows Read",
        readonly=True,
        default=0,
    )
    success_count = fields.Integer(
        string="Deals Created",
        readonly=True,
        default=0,
    )
    error_count = fields.Integer(
        string="Errors Count",
        readonly=True,
        default=0,
    )
    skipped_count = fields.Integer(
        string="Skipped (Duplicates)",
        readonly=True,
        default=0,
    )
    log_ids = fields.One2many(
        "sgt.gsheet.import.row.log",
        "job_id",
        string="Row Logs",
        readonly=True,
    )

    def action_run_import(self):
        """Manual trigger to process candidate rows from Google Sheet Queue."""
        self.ensure_one()
        return self._execute_import()

    @api.model
    def action_create_and_run(self):
        """Classmethod button to create a new job and run it immediately."""
        job = self.create({
            "name": f"IMPORT/{fields.Datetime.to_string(fields.Datetime.now())}",
        })
        job._execute_import()
        return {
            "type": "ir.actions.act_window",
            "name": _("Import Job"),
            "res_model": "sgt.gsheet.import.job",
            "res_id": job.id,
            "view_mode": "form",
            "target": "current",
        }

    @api.model
    def cron_process_import_queue(self):
        """Cron poller to automatically pull and ingest NEW/retriable rows."""
        job = self.create({
            "name": f"CRON-IMPORT/{fields.Datetime.to_string(fields.Datetime.now())}",
        })
        return job._execute_import()

    def _execute_import(self):
        """
        Execute queue processing pipeline:
        1. Fetch candidate rows (NEW or retriable ERROR).
        2. Lock candidate row (State change NEW -> PROCESSING).
        3. Idempotency check against existing crm.lead.
        4. Validate data & match/create partner.
        5. Create CRM Deal (crm.lead).
        6. Update Google Sheet state (PROCESSING -> DONE or ERROR).
        """
        self.ensure_one()
        Reader = self.env["sgt.gsheet.reader.service"]
        config = Reader._get_config()

        self.write({
            "state": "running",
            "start_time": fields.Datetime.now(),
        })

        candidates = Reader.fetch_candidate_rows()
        self.total_rows = len(candidates)
        _logger.info("Task 14: Job %s fetched %d candidate rows", self.name, len(candidates))

        success_count = 0
        error_count = 0
        skipped_count = 0

        for row in candidates:
            row_index = row.get("row_index")
            row_id = str(row.get("row_id") or f"ROW-{row_index}").strip()
            deal_name = (row.get("deal_name") or "").strip()
            contact_name = (row.get("contact_name") or "").strip()
            phone = (row.get("phone") or "").strip()
            email = (row.get("email") or "").strip()
            event = (row.get("event") or "").strip()
            try:
                amount = float(row.get("amount") or 0.0)
            except Exception:
                amount = 0.0
            retry_count = int(row.get("retry_count") or 0)

            # -----------------------------------------------------------------
            # STEP 1: CONCURRENCY LOCK (NEW -> PROCESSING)
            # -----------------------------------------------------------------
            Reader.update_row_state(row_index, "PROCESSING")

            # -----------------------------------------------------------------
            # STEP 2: IDEMPOTENCY CHECK (Never process the same row twice)
            # -----------------------------------------------------------------
            existing_lead = self.env["crm.lead"].search([
                "|",
                ("x_gsheet_row_id", "=", row_id),
                "&",
                ("name", "=", deal_name),
                ("phone", "=", phone) if phone else ("email_from", "=", email) if email else ("name", "=", deal_name),
            ], limit=1)

            if existing_lead:
                _logger.info("Task 14: Row %s already imported as Deal %s (ID %s). Skipping creation.", row_id, existing_lead.x_deal_id, existing_lead.id)
                # Confirm DONE on sheet
                Reader.update_row_state(
                    row_index,
                    "DONE",
                    odoo_deal_id=existing_lead.x_deal_id or f"NL{existing_lead.id}",
                    error_msg="",
                )
                self.env["sgt.gsheet.import.row.log"].create({
                    "job_id": self.id,
                    "row_index": row_index,
                    "row_id": row_id,
                    "status": "skipped",
                    "deal_name": deal_name,
                    "contact_name": contact_name,
                    "phone": phone,
                    "email": email,
                    "event": event,
                    "amount": amount,
                    "lead_id": existing_lead.id,
                    "error_details": _("Already imported as Deal %s") % (existing_lead.x_deal_id or existing_lead.id),
                    "retry_count": retry_count,
                })
                skipped_count += 1
                continue

            # -----------------------------------------------------------------
            # STEP 3: VALIDATE REQUIRED FIELDS
            # -----------------------------------------------------------------
            if not deal_name:
                err_msg = "Validation Error: 'deal_name' is missing or empty."
                _logger.warning("Task 14: %s on Row %s", err_msg, row_index)
                new_retry = retry_count + 1
                Reader.update_row_state(row_index, "ERROR", error_msg=err_msg, retry_count=new_retry)
                self.env["sgt.gsheet.import.row.log"].create({
                    "job_id": self.id,
                    "row_index": row_index,
                    "row_id": row_id,
                    "status": "error",
                    "deal_name": deal_name,
                    "contact_name": contact_name,
                    "phone": phone,
                    "email": email,
                    "event": event,
                    "amount": amount,
                    "error_details": err_msg,
                    "retry_count": new_retry,
                })
                error_count += 1
                continue

            # -----------------------------------------------------------------
            # STEP 4: PARTNER RESOLUTION & CREATION
            # -----------------------------------------------------------------
            partner = False
            if config.get("auto_create_partner") and (email or phone or contact_name):
                partner = self._find_or_create_partner(contact_name, email, phone)

            # -----------------------------------------------------------------
            # STEP 5: CREATE CRM DEAL
            # -----------------------------------------------------------------
            try:
                lead_vals = {
                    "name": deal_name,
                    "type": "opportunity",
                    "partner_id": partner.id if partner else False,
                    "phone": phone or False,
                    "email_from": email or False,
                    "expected_revenue": amount,
                    "sgt_event": event or False,
                    "sgt_event_location": "Imported from Google Sheet",
                    "x_event": event or False,
                    "x_event_location": "Imported from Google Sheet",
                    "x_gsheet_row_id": row_id,
                    "x_gsheet_imported": True,
                }
                new_lead = self.env["crm.lead"].create(lead_vals)

                # Ensure x_deal_id is populated (from Task 10 module)
                deal_external_id = new_lead.x_deal_id or f"NL{new_lead.id}"

                # -------------------------------------------------------------
                # STEP 6: TRANSITION PROCESSING -> DONE
                # -------------------------------------------------------------
                Reader.update_row_state(
                    row_index,
                    "DONE",
                    odoo_deal_id=deal_external_id,
                    error_msg="",
                )

                self.env["sgt.gsheet.import.row.log"].create({
                    "job_id": self.id,
                    "row_index": row_index,
                    "row_id": row_id,
                    "status": "success",
                    "deal_name": deal_name,
                    "contact_name": contact_name,
                    "phone": phone,
                    "email": email,
                    "event": event,
                    "amount": amount,
                    "lead_id": new_lead.id,
                    "retry_count": retry_count,
                })
                success_count += 1
                _logger.info("Task 14: Row %s successfully imported as Deal ID %s (%s)", row_id, new_lead.id, deal_external_id)

            except Exception as e:
                err_msg = f"Failed to create CRM Deal: {str(e)}"
                _logger.exception("Task 14: Exception creating Deal for row %s: %s", row_id, e)
                new_retry = retry_count + 1
                Reader.update_row_state(
                    row_index,
                    "ERROR",
                    error_msg=err_msg,
                    retry_count=new_retry,
                )
                self.env["sgt.gsheet.import.row.log"].create({
                    "job_id": self.id,
                    "row_index": row_index,
                    "row_id": row_id,
                    "status": "error",
                    "deal_name": deal_name,
                    "contact_name": contact_name,
                    "phone": phone,
                    "email": email,
                    "event": event,
                    "amount": amount,
                    "error_details": err_msg,
                    "retry_count": new_retry,
                })
                error_count += 1

        self.write({
            "state": "done",
            "end_time": fields.Datetime.now(),
            "success_count": success_count,
            "error_count": error_count,
            "skipped_count": skipped_count,
        })
        return True

    def _find_or_create_partner(self, contact_name, email, phone):
        """Find existing partner by email or phone, or create a new one."""
        Partner = self.env["res.partner"].sudo()
        domain = []
        if email and phone:
            domain = ["|", ("email", "=ilike", email), ("phone", "=", phone)]
        elif email:
            domain = [("email", "=ilike", email)]
        elif phone:
            domain = ["|", ("phone", "=", phone), ("mobile", "=", phone)]

        if domain:
            existing = Partner.search(domain, limit=1)
            if existing:
                return existing

        partner_vals = {
            "name": contact_name or email or phone or _("Contact from Google Sheet"),
            "email": email or False,
            "phone": phone or False,
        }
        return Partner.create(partner_vals)

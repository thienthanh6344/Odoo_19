# -*- coding: utf-8 -*-
import base64
import csv
import io
import logging
from odoo import api, fields, models, _
from odoo.exceptions import UserError

_logger = logging.getLogger(__name__)


class SgtLeadScoreExportWizard(models.TransientModel):
    _name = "sgt.lead.score.export.wizard"
    _description = "Export ML-Ready Lead Scoring Dataset"

    date_from = fields.Date(string="From Date")
    date_to = fields.Date(string="To Date")
    score_level = fields.Selection([
        ("all", "All Score Levels"),
        ("hot", "HOT Only (70+)"),
        ("warm", "WARM Only (40–69)"),
        ("cold", "COLD Only (0–39)"),
    ], string="Score Level Filter", default="all", required=True)
    source_id = fields.Many2one("utm.source", string="Lead Source Filter")

    state = fields.Selection([
        ("choose", "Choose Filters"),
        ("get", "Download Ready"),
    ], default="choose")

    file_data = fields.Binary(string="Exported CSV File", readonly=True)
    file_name = fields.Char(string="File Name", readonly=True)
    record_count = fields.Integer(string="Exported Record Count", readonly=True)

    def action_export_csv(self):
        """Generate ML-Ready CSV dataset with exact columns specified in Task 57 Section 19."""
        domain = [("type", "in", ["lead", "opportunity"])]

        if self.date_from:
            domain.append(("create_date", ">=", fields.Datetime.to_string(self.date_from)))
        if self.date_to:
            domain.append(("create_date", "<=", fields.Datetime.to_string(self.date_to) + " 23:59:59"))
        if self.score_level != "all":
            domain.append(("x_sgt_score_level", "=", self.score_level))
        if self.source_id:
            domain.append(("source_id", "=", self.source_id.id))

        leads = self.env["crm.lead"].search(domain, order="id asc")
        if not leads:
            raise UserError(_("No leads match the specified criteria to export."))

        output = io.StringIO()
        # UTF-8 BOM is written so Excel opens it with perfect Vietnamese character support
        output.write("\ufeff")

        writer = csv.writer(output, delimiter=",", quotechar='"', quoting=csv.QUOTE_MINIMAL)

        headers = [
            "lead_id",
            "lead_name",
            "source",
            "country",
            "industry",
            "interest_level",
            "activity_count",
            "message_count",
            "meeting_count",
            "phone_call_count",
            "lead_score",
            "score_level",
            "stage",
            "probability",
            "create_date",
            "write_date",
            "date_closed",
            "won",
        ]
        writer.writerow(headers)

        for lead in leads:
            is_won = 1 if (lead.stage_id and lead.stage_id.is_won) else 0
            row = [
                lead.id,
                lead.name or "",
                lead.source_id.name if lead.source_id else "",
                lead._sgt_get_effective_country(),
                lead._sgt_get_effective_industry(),
                lead.x_sgt_interest_level or "",
                lead.x_sgt_activity_count,
                lead.x_sgt_message_count,
                lead.x_sgt_meeting_count,
                lead.x_sgt_phone_call_count,
                lead.x_sgt_lead_score,
                (lead.x_sgt_score_level or "cold").upper(),
                lead.stage_id.name if lead.stage_id else "",
                lead.probability or 0.0,
                lead.create_date.strftime("%Y-%m-%d %H:%M:%S") if lead.create_date else "",
                lead.write_date.strftime("%Y-%m-%d %H:%M:%S") if lead.write_date else "",
                lead.date_closed.strftime("%Y-%m-%d %H:%M:%S") if lead.date_closed else "",
                is_won,
            ]
            writer.writerow(row)

        csv_content = output.getvalue().encode("utf-8")
        today_str = fields.Date.today().strftime("%Y%m%d")
        fname = f"crm_lead_scoring_ml_dataset_{today_str}.csv"

        self.write({
            "state": "get",
            "file_data": base64.b64encode(csv_content),
            "file_name": fname,
            "record_count": len(leads),
        })

        return {
            "type": "ir.actions.act_window",
            "res_model": "sgt.lead.score.export.wizard",
            "view_mode": "form",
            "res_id": self.id,
            "target": "new",
        }

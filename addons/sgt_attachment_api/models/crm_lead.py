from odoo import api, fields, models


class CrmLead(models.Model):
    _inherit = "crm.lead"

    screenshot_count = fields.Integer(
        string="Screenshots",
        compute="_compute_screenshot_count",
        help="Number of image screenshots attached to this Deal",
    )

    def _compute_screenshot_count(self):
        attachment_model = self.env["ir.attachment"]
        for lead in self:
            if not lead.id:
                lead.screenshot_count = 0
                continue
            count = attachment_model.search_count([
                ("res_model", "=", "crm.lead"),
                ("res_id", "=", lead.id),
                ("mimetype", "=ilike", "image/%"),
            ])
            lead.screenshot_count = count

    def action_view_screenshots(self):
        """Action button to view all screenshots attached to this Deal."""
        self.ensure_one()
        return {
            "name": f"Screenshots: {self.name}",
            "type": "ir.actions.act_window",
            "res_model": "ir.attachment",
            "view_mode": "kanban,list,form",
            "domain": [
                ("res_model", "=", "crm.lead"),
                ("res_id", "=", self.id),
                ("mimetype", "=ilike", "image/%"),
            ],
            "context": {
                "default_res_model": "crm.lead",
                "default_res_id": self.id,
            },
            "target": "current",
        }

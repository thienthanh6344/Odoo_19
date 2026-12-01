# -*- coding: utf-8 -*-
from odoo import api, fields, models


class CrmLead(models.Model):
    _inherit = "crm.lead"

    def _sync_sales_kpi(self):
        """Helper to trigger KPI recomputation for leads/opportunities."""
        Kpi = self.env["sgt.sales.kpi"]
        for lead in self:
            if lead.user_id:
                dates_to_check = []
                if lead.date_closed:
                    dates_to_check.append(lead.date_closed.date().replace(day=1))
                if lead.create_date:
                    dates_to_check.append(lead.create_date.date().replace(day=1))

                for m_date in set(dates_to_check):
                    kpis = Kpi.search([
                        ("salesperson_id", "=", lead.user_id.id),
                        ("month", "=", m_date),
                    ])
                    if kpis:
                        kpis._compute_kpi_metrics()

    def action_set_won(self):
        res = super().action_set_won()
        self._sync_sales_kpi()
        return res

    def action_set_lost(self, **kwargs):
        res = super().action_set_lost(**kwargs)
        self._sync_sales_kpi()
        return res

    def write(self, vals):
        res = super().write(vals)
        if any(f in vals for f in ["stage_id", "user_id", "date_closed", "won_status", "active"]):
            self._sync_sales_kpi()
        return res

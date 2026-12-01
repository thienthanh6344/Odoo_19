# -*- coding: utf-8 -*-
from odoo import api, fields, models


class SaleOrder(models.Model):
    _inherit = "sale.order"

    def _sync_sales_kpi(self):
        """Helper to trigger KPI recomputation for orders."""
        Kpi = self.env["sgt.sales.kpi"]
        for order in self:
            if order.user_id and order.date_order:
                m_date = order.date_order.date().replace(day=1)
                kpis = Kpi.search([
                    ("salesperson_id", "=", order.user_id.id),
                    ("month", "=", m_date),
                ])
                if kpis:
                    kpis._compute_kpi_metrics()

    def action_confirm(self):
        res = super().action_confirm()
        self._sync_sales_kpi()
        return res

    def action_cancel(self):
        res = super().action_cancel()
        self._sync_sales_kpi()
        return res

    def write(self, vals):
        res = super().write(vals)
        if any(f in vals for f in ["state", "amount_total", "user_id", "date_order"]):
            self._sync_sales_kpi()
        return res

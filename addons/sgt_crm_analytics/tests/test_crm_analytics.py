# -*- coding: utf-8 -*-
from datetime import datetime, date
from odoo.tests.common import TransactionCase, tagged


@tagged("post_install", "-at_install", "sgt_crm")
class TestCrmAnalyticsDashboard(TransactionCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.Dashboard = cls.env["crm.analytics.dashboard"]
        cls.Lead = cls.env["crm.lead"].with_context(active_test=False)

        # Ensure demo data is generated
        cls.Dashboard.generate_demo_data()

        # Find or create reference records for testing
        cls.country_vn = cls.env["res.country"].search([("code", "=", "VN")], limit=1)
        cls.source_fb = cls.env["utm.source"].search([("name", "=ilike", "Facebook")], limit=1)
        cls.user_admin = cls.env.ref("base.user_admin")
        cls.stage_won = cls.env["crm.stage"].search([("is_won", "=", True)], limit=1)

    def test_01_filter_options(self):
        """Test retrieving filter options from real CRM data."""
        opts = self.Dashboard.get_filter_options()
        self.assertIn("salespersons", opts)
        self.assertIn("events", opts)
        self.assertIn("countries", opts)
        self.assertIn("sources", opts)
        self.assertIn("stages", opts)
        self.assertIn("default_date_from", opts)
        self.assertIn("default_date_to", opts)

        self.assertTrue(len(opts["events"]) > 0, "Events list should not be empty")
        self.assertTrue(len(opts["sources"]) > 0, "Sources list should not be empty")

    def test_02_dashboard_kpis(self):
        """Test KPI calculation logic against real CRM records."""
        filters = {
            "date_from": "2026-10-01",
            "date_to": "2026-10-14",
            "salesperson_id": "all",
            "event": "all",
            "country_id": "all",
            "source_id": "all",
        }
        res = self.Dashboard.get_dashboard_data(filters)
        self.assertFalse(res.get("error"), f"Unexpected error: {res.get('error')}")
        kpis = res["kpis"]

        self.assertGreater(kpis["total_leads"], 0, "Total leads should be > 0")
        self.assertGreater(kpis["total_deals"], 0, "Total deals should be > 0")
        self.assertGreaterEqual(kpis["won"], 0, "Won deals should be >= 0")
        self.assertGreaterEqual(kpis["lost"], 0, "Lost deals should be >= 0")
        self.assertGreaterEqual(kpis["revenue"], 0, "Revenue should be >= 0")

        # Test Conversion Rate formula: Won / Total Leads * 100
        if kpis["total_leads"] > 0:
            expected_cr = round((kpis["won"] / kpis["total_leads"]) * 100, 1)
            self.assertEqual(kpis["conversion_rate"], expected_cr)

        # Test Avg Deal Value formula: Revenue / Won
        if kpis["won"] > 0:
            expected_adv = round(kpis["revenue"] / kpis["won"], 2)
            self.assertEqual(kpis["avg_deal_value"], expected_adv)

    def test_03_date_filter_validation(self):
        """Test Date From > Date To returns warning message."""
        filters = {
            "date_from": "2026-10-20",
            "date_to": "2026-10-05",  # Invalid: from > to
        }
        res = self.Dashboard.get_dashboard_data(filters)
        self.assertTrue(res.get("warning") or res.get("error"))
        self.assertEqual(res.get("warning"), "Ngày bắt đầu không được lớn hơn ngày kết thúc.")

    def test_04_salesperson_filter(self):
        """Test filtering by specific salesperson."""
        opts = self.Dashboard.get_filter_options()
        if opts["salespersons"]:
            sp_id = opts["salespersons"][0]["id"]
            filters = {
                "date_from": "2026-10-01",
                "date_to": "2026-10-14",
                "salesperson_id": sp_id,
            }
            res = self.Dashboard.get_dashboard_data(filters)
            # Check summary rows belong only to this salesperson
            for row in res.get("summary", []):
                self.assertEqual(row["salesperson"], opts["salespersons"][0]["name"])

    def test_05_event_filter(self):
        """Test filtering by specific event (e.g. ARGO, GEAREA)."""
        filters = {
            "date_from": "2026-10-01",
            "date_to": "2026-10-14",
            "event": "ARGO",
        }
        res = self.Dashboard.get_dashboard_data(filters)
        for row in res.get("summary", []):
            self.assertEqual(row["event"], "ARGO")

    def test_06_country_filter(self):
        """Test filtering by Country."""
        if self.country_vn:
            filters = {
                "date_from": "2026-10-01",
                "date_to": "2026-10-14",
                "country_id": self.country_vn.id,
            }
            res = self.Dashboard.get_dashboard_data(filters)
            for row in res.get("summary", []):
                self.assertIn(self.country_vn.name, row["country"])

    def test_07_source_filter(self):
        """Test filtering by Source (Facebook, HubSpot, etc.)."""
        if self.source_fb:
            filters = {
                "date_from": "2026-10-01",
                "date_to": "2026-10-14",
                "source_id": self.source_fb.id,
            }
            res = self.Dashboard.get_dashboard_data(filters)
            for row in res.get("summary", []):
                self.assertEqual(row["source"], self.source_fb.name)

    def test_08_empty_state(self):
        """Test empty state when filters match zero records."""
        filters = {
            "date_from": "2010-01-01",
            "date_to": "2010-01-02",
        }
        res = self.Dashboard.get_dashboard_data(filters)
        self.assertTrue(res.get("is_empty"))
        self.assertEqual(res["kpis"]["total_leads"], 0)
        self.assertEqual(res["kpis"]["total_deals"], 0)
        self.assertEqual(len(res["daily"]), 0)

    def test_09_charts_data_structure(self):
        """Test all required chart data structures are returned."""
        filters = {
            "date_from": "2026-10-01",
            "date_to": "2026-10-14",
        }
        res = self.Dashboard.get_dashboard_data(filters)
        self.assertIn("daily", res)
        self.assertIn("stages", res)
        self.assertIn("salespersons", res)
        self.assertIn("events", res)
        self.assertIn("sources", res)
        self.assertIn("countries", res)
        self.assertIn("summary", res)

        if res["daily"]:
            item = res["daily"][0]
            self.assertIn("date", item)
            self.assertIn("leads", item)
            self.assertIn("deals", item)
            self.assertIn("won", item)
            self.assertIn("revenue", item)

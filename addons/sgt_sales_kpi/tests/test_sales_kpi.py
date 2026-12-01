# -*- coding: utf-8 -*-
import calendar
from datetime import date, datetime, time
from odoo.tests.common import TransactionCase
from odoo.exceptions import ValidationError, AccessError


class TestSalesKpi(TransactionCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.Kpi = cls.env["sgt.sales.kpi"]
        cls.SaleOrder = cls.env["sale.order"]
        cls.CrmLead = cls.env["crm.lead"]
        cls.Partner = cls.env["res.partner"]
        cls.Stage = cls.env["crm.stage"]
        cls.User = cls.env["res.users"]
        cls.Product = cls.env["product.product"]

        # 1. Partner & Product
        cls.customer = cls.Partner.create({
            "name": "SGT Test Customer Corp",
            "email": "customer@test.sgt",
        })
        cls.test_product = cls.Product.create({
            "name": "Consulting Service Test",
            "type": "service",
            "list_price": 50000000.0,
            "taxes_id": [(5, 0, 0)],
        })

        # 2. Stages
        cls.won_stage = cls.Stage.search([("is_won", "=", True)], limit=1)
        if not cls.won_stage:
            cls.won_stage = cls.Stage.create({
                "name": "Won Stage Test",
                "is_won": True,
                "sequence": 99,
            })
        cls.new_stage = cls.Stage.search([("is_won", "=", False)], limit=1)
        if not cls.new_stage:
            cls.new_stage = cls.Stage.create({
                "name": "New Stage Test",
                "is_won": False,
                "sequence": 1,
            })

        # 3. Test Users
        group_user = cls.env.ref("base.group_user")
        group_salesman = cls.env.ref("sales_team.group_sale_salesman")
        group_manager = cls.env.ref("sales_team.group_sale_manager")

        cls.user_salesman_1 = cls.User.create({
            "name": "Test Salesman One",
            "login": "test_salesman_1_unique@sgt.com",
            "email": "test_salesman_1_unique@sgt.com",
            "group_ids": [(6, 0, [group_user.id, group_salesman.id])],
        })
        cls.user_salesman_2 = cls.User.create({
            "name": "Test Salesman Two",
            "login": "test_salesman_2_unique@sgt.com",
            "email": "test_salesman_2_unique@sgt.com",
            "group_ids": [(6, 0, [group_user.id, group_salesman.id])],
        })
        cls.user_salesman_3 = cls.User.create({
            "name": "Test Salesman Three",
            "login": "test_salesman_3_unique@sgt.com",
            "email": "test_salesman_3_unique@sgt.com",
            "group_ids": [(6, 0, [group_user.id, group_salesman.id])],
        })
        cls.user_manager = cls.User.create({
            "name": "Test Sales Manager",
            "login": "test_sales_manager_unique@sgt.com",
            "email": "test_sales_manager_unique@sgt.com",
            "group_ids": [(6, 0, [group_user.id, group_manager.id])],
        })

        cls.test_month = date(2026, 10, 1)

    # -------------------------------------------------------------------------
    # TEST 1: CREATE KPI
    # -------------------------------------------------------------------------
    def test_01_create_kpi(self):
        """Test 1: KPI record created successfully with initial default calculations."""
        kpi = self.Kpi.create({
            "salesperson_id": self.user_salesman_1.id,
            "month": self.test_month,
            "target_revenue": 500000000.0,
            "target_deals": 10,
        })
        self.assertTrue(kpi.id, "KPI record should be created successfully")
        self.assertEqual(kpi.month, date(2026, 10, 1))
        self.assertEqual(kpi.target_revenue, 500000000.0)
        self.assertEqual(kpi.target_deals, 10)
        self.assertEqual(kpi.actual_revenue, 0.0)
        self.assertEqual(kpi.won_deals, 0)

    # -------------------------------------------------------------------------
    # TEST 2: DUPLICATE KPI PREVENTION
    # -------------------------------------------------------------------------
    def test_02_duplicate_kpi_prevented(self):
        """Test 2: Creating a duplicate KPI for same salesperson and month is prevented."""
        self.Kpi.create({
            "salesperson_id": self.user_salesman_1.id,
            "month": self.test_month,
            "target_revenue": 300000000.0,
            "target_deals": 5,
        })
        with self.assertRaises(ValidationError, msg="Duplicate KPI must raise ValidationError"):
            self.Kpi.create({
                "salesperson_id": self.user_salesman_1.id,
                "month": date(2026, 10, 15),  # Even with different day, normalizes to 1st
                "target_revenue": 400000000.0,
                "target_deals": 6,
            })

    # -------------------------------------------------------------------------
    # TEST 3: CONFIRMED SALES ORDER INCREASES ACTUAL REVENUE
    # -------------------------------------------------------------------------
    def test_03_confirmed_sales_order_increases_actual_revenue(self):
        """Test 3: Confirmed Sales Order increases Actual Revenue."""
        kpi = self.Kpi.create({
            "salesperson_id": self.user_salesman_1.id,
            "month": self.test_month,
            "target_revenue": 500000000.0,
            "target_deals": 5,
        })
        self.assertEqual(kpi.actual_revenue, 0.0)

        # Create SO
        so = self.SaleOrder.create({
            "partner_id": self.customer.id,
            "user_id": self.user_salesman_1.id,
            "date_order": datetime(2026, 10, 10, 10, 0, 0),
            "order_line": [(0, 0, {
                "product_id": self.test_product.id,
                "product_uom_qty": 2,
                "price_unit": 100000000.0,
            })],
        })
        so.action_confirm()

        kpi._compute_kpi_metrics()
        self.assertEqual(kpi.actual_revenue, 200000000.0)
        self.assertEqual(kpi.revenue_achievement, 40.0)

    # -------------------------------------------------------------------------
    # TEST 4: CANCELLED ORDER EXCLUDED
    # -------------------------------------------------------------------------
    def test_04_cancelled_order_excluded(self):
        """Test 4: Cancelled Sales Order is excluded from Actual Revenue."""
        kpi = self.Kpi.create({
            "salesperson_id": self.user_salesman_1.id,
            "month": self.test_month,
            "target_revenue": 500000000.0,
        })
        so = self.SaleOrder.create({
            "partner_id": self.customer.id,
            "user_id": self.user_salesman_1.id,
            "date_order": datetime(2026, 10, 12, 10, 0, 0),
            "order_line": [(0, 0, {
                "product_id": self.test_product.id,
                "product_uom_qty": 1,
                "price_unit": 150000000.0,
            })],
        })
        so.action_confirm()
        kpi._compute_kpi_metrics()
        self.assertEqual(kpi.actual_revenue, 150000000.0)

        # Cancel the order
        so.action_cancel()
        kpi._compute_kpi_metrics()
        self.assertEqual(kpi.actual_revenue, 0.0, "Cancelled order must not be included in actual revenue")

    # -------------------------------------------------------------------------
    # TEST 5: WON CRM LEAD INCREASES WON DEALS
    # -------------------------------------------------------------------------
    def test_05_won_crm_lead_increases_won_deals(self):
        """Test 5: CRM Opportunity with is_won stage increases won_deals count."""
        kpi = self.Kpi.create({
            "salesperson_id": self.user_salesman_1.id,
            "month": self.test_month,
            "target_revenue": 500000000.0,
            "target_deals": 5,
        })
        lead = self.CrmLead.create({
            "name": "Won Deal Test",
            "partner_id": self.customer.id,
            "user_id": self.user_salesman_1.id,
            "type": "opportunity",
            "stage_id": self.won_stage.id,
            "date_closed": datetime(2026, 10, 15, 12, 0, 0),
        })
        kpi._compute_kpi_metrics()
        self.assertEqual(kpi.won_deals, 1)
        self.assertEqual(kpi.deal_achievement, 20.0)

    # -------------------------------------------------------------------------
    # TEST 6: OPEN / LOST LEAD NOT COUNTED AS WON
    # -------------------------------------------------------------------------
    def test_06_open_or_lost_lead_not_counted_as_won(self):
        """Test 6: Leads in open or non-won stages are not counted in won_deals."""
        kpi = self.Kpi.create({
            "salesperson_id": self.user_salesman_1.id,
            "month": self.test_month,
            "target_deals": 5,
        })
        self.CrmLead.create({
            "name": "Open Deal Test",
            "partner_id": self.customer.id,
            "user_id": self.user_salesman_1.id,
            "type": "opportunity",
            "stage_id": self.new_stage.id,
            "create_date": datetime(2026, 10, 5, 8, 0, 0),
        })
        kpi._compute_kpi_metrics()
        self.assertEqual(kpi.won_deals, 0)
        self.assertEqual(kpi.total_opportunities, 1)

    # -------------------------------------------------------------------------
    # TEST 7: CONVERSION RATE CALCULATION
    # -------------------------------------------------------------------------
    def test_07_conversion_rate(self):
        """Test 7: Conversion rate is correctly calculated as Won / Total Opportunities * 100."""
        kpi = self.Kpi.create({
            "salesperson_id": self.user_salesman_1.id,
            "month": self.test_month,
            "target_deals": 10,
        })
        # Create 2 won leads
        for i in range(2):
            self.CrmLead.create({
                "name": f"Won Lead {i}",
                "partner_id": self.customer.id,
                "user_id": self.user_salesman_1.id,
                "type": "opportunity",
                "stage_id": self.won_stage.id,
                "date_closed": datetime(2026, 10, 10 + i, 10, 0, 0),
            })
        # Create 3 open leads
        for i in range(3):
            self.CrmLead.create({
                "name": f"Open Lead {i}",
                "partner_id": self.customer.id,
                "user_id": self.user_salesman_1.id,
                "type": "opportunity",
                "stage_id": self.new_stage.id,
                "create_date": datetime(2026, 10, 10 + i, 10, 0, 0),
            })
        kpi._compute_kpi_metrics()
        self.assertEqual(kpi.won_deals, 2)
        self.assertEqual(kpi.total_opportunities, 5)
        self.assertEqual(kpi.conversion_rate, 40.0)

    # -------------------------------------------------------------------------
    # TEST 8: TARGET = 0 DIVISION BY ZERO PROTECTION
    # -------------------------------------------------------------------------
    def test_08_target_zero_no_division_by_zero(self):
        """Test 8: Handles Target = 0 safely without division by zero error."""
        kpi = self.Kpi.create({
            "salesperson_id": self.user_salesman_1.id,
            "month": self.test_month,
            "target_revenue": 0.0,
            "target_deals": 0,
        })
        kpi._compute_kpi_metrics()
        self.assertEqual(kpi.revenue_achievement, 0.0)
        self.assertEqual(kpi.deal_achievement, 0.0)
        self.assertEqual(kpi.conversion_rate, 0.0)
        self.assertEqual(kpi.kpi_status, "draft")

    # -------------------------------------------------------------------------
    # TEST 9: FORECAST REVENUE CALCULATION
    # -------------------------------------------------------------------------
    def test_09_forecast_revenue(self):
        """Test 9: Forecast revenue projects month-end revenue accurately using calendar days."""
        kpi = self.Kpi.create({
            "salesperson_id": self.user_salesman_1.id,
            "month": self.test_month,
            "target_revenue": 500000000.0,
        })
        # Order of 150M in Oct
        so = self.SaleOrder.create({
            "partner_id": self.customer.id,
            "user_id": self.user_salesman_1.id,
            "date_order": datetime(2026, 10, 10, 10, 0, 0),
            "order_line": [(0, 0, {
                "product_id": self.test_product.id,
                "product_uom_qty": 1,
                "price_unit": 150000000.0,
            })],
        })
        so.action_confirm()
        kpi._compute_kpi_metrics()

        today = date.today()
        num_days = calendar.monthrange(2026, 10)[1]  # 31
        if today.year == 2026 and today.month == 10:
            expected_days = min(max(today.day, 1), num_days)
            expected_forecast = round((kpi.actual_revenue / expected_days) * num_days, 2)
            self.assertAlmostEqual(kpi.forecast_revenue, expected_forecast, delta=1.0)
        self.assertTrue(kpi.forecast_revenue > 0)

    # -------------------------------------------------------------------------
    # TEST 10: SALES USER SECURITY RESTRICTION
    # -------------------------------------------------------------------------
    def test_10_sales_user_security(self):
        """Test 10: Sales User can only view their own KPI records via record rules."""
        kpi_1 = self.Kpi.create({
            "salesperson_id": self.user_salesman_1.id,
            "month": self.test_month,
            "target_revenue": 400000000.0,
        })
        kpi_2 = self.Kpi.create({
            "salesperson_id": self.user_salesman_2.id,
            "month": self.test_month,
            "target_revenue": 500000000.0,
        })

        # Switch to salesman_1 context
        kpi_as_user1 = self.Kpi.with_user(self.user_salesman_1)
        user1_kpis = kpi_as_user1.search([])
        self.assertIn(kpi_1.id, user1_kpis.ids, "Salesman 1 should see own KPI")
        self.assertNotIn(kpi_2.id, user1_kpis.ids, "Salesman 1 should NOT see Salesman 2 KPI")

    # -------------------------------------------------------------------------
    # TEST 11: SALES MANAGER SECURITY ACCESS
    # -------------------------------------------------------------------------
    def test_11_sales_manager_security(self):
        """Test 11: Sales Manager can view all KPI records across all salespeople."""
        kpi_1 = self.Kpi.create({
            "salesperson_id": self.user_salesman_1.id,
            "month": self.test_month,
            "target_revenue": 400000000.0,
        })
        kpi_2 = self.Kpi.create({
            "salesperson_id": self.user_salesman_2.id,
            "month": self.test_month,
            "target_revenue": 500000000.0,
        })

        # Switch to manager context
        kpi_as_manager = self.Kpi.with_user(self.user_manager)
        manager_kpis = kpi_as_manager.search([])
        self.assertIn(kpi_1.id, manager_kpis.ids, "Manager must see Salesman 1 KPI")
        self.assertIn(kpi_2.id, manager_kpis.ids, "Manager must see Salesman 2 KPI")

    # -------------------------------------------------------------------------
    # TEST 12: SALES RANKING CALCULATION
    # -------------------------------------------------------------------------
    def test_12_sales_ranking(self):
        """Test 12: Ranking is automatically calculated based on revenue achievement."""
        ranking_month = date(2026, 12, 1)
        kpi_1 = self.Kpi.create({
            "salesperson_id": self.user_salesman_1.id,
            "month": ranking_month,
            "target_revenue": 500000000.0,
        })
        kpi_2 = self.Kpi.create({
            "salesperson_id": self.user_salesman_2.id,
            "month": ranking_month,
            "target_revenue": 500000000.0,
        })
        kpi_3 = self.Kpi.create({
            "salesperson_id": self.user_salesman_3.id,
            "month": ranking_month,
            "target_revenue": 500000000.0,
        })

        # Orders: User 2 gets 550M (110%), User 1 gets 420M (84%), User 3 gets 300M (60%)
        so2 = self.SaleOrder.create({
            "partner_id": self.customer.id,
            "user_id": self.user_salesman_2.id,
            "order_line": [(0, 0, {"product_id": self.test_product.id, "product_uom_qty": 1, "price_unit": 550000000.0})],
        })
        so2.action_confirm()
        so2.write({"date_order": datetime(2026, 12, 5, 10, 0, 0)})

        so1 = self.SaleOrder.create({
            "partner_id": self.customer.id,
            "user_id": self.user_salesman_1.id,
            "order_line": [(0, 0, {"product_id": self.test_product.id, "product_uom_qty": 1, "price_unit": 420000000.0})],
        })
        so1.action_confirm()
        so1.write({"date_order": datetime(2026, 12, 5, 10, 0, 0)})

        so3 = self.SaleOrder.create({
            "partner_id": self.customer.id,
            "user_id": self.user_salesman_3.id,
            "order_line": [(0, 0, {"product_id": self.test_product.id, "product_uom_qty": 1, "price_unit": 300000000.0})],
        })
        so3.action_confirm()
        so3.write({"date_order": datetime(2026, 12, 5, 10, 0, 0)})

        kpi_1._compute_kpi_metrics()
        kpi_2._compute_kpi_metrics()
        kpi_3._compute_kpi_metrics()

        # Compute rankings
        kpi_1._compute_ranking()
        kpi_2._compute_ranking()
        kpi_3._compute_ranking()

        self.assertEqual(kpi_2.ranking, 1, "User 2 with 110% achievement must be Rank 1")
        self.assertEqual(kpi_1.ranking, 2, "User 1 with 84% achievement must be Rank 2")
        self.assertEqual(kpi_3.ranking, 3, "User 3 with 60% achievement must be Rank 3")

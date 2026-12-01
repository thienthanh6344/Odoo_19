# -*- coding: utf-8 -*-
from odoo.tests.common import TransactionCase, tagged
from odoo.exceptions import UserError, ValidationError, AccessError
from odoo import fields


@tagged('post_install', '-at_install', 'sgt_sales_commission')
class TestSalesCommission(TransactionCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.Company = cls.env['res.company']
        cls.company = cls.env.company

        # Ensure currency
        cls.vnd = cls.env.ref('base.VND', raise_if_not_found=False)
        cls.usd = cls.env.ref('base.USD', raise_if_not_found=False)

        # Groups
        cls.group_user = cls.env.ref('sgt_sales_commission.group_commission_user')
        cls.group_manager = cls.env.ref('sgt_sales_commission.group_commission_manager')
        cls.group_accountant = cls.env.ref('sgt_sales_commission.group_commission_accounting')
        cls.group_sale_salesman = cls.env.ref('sales_team.group_sale_salesman')

        # Test Users
        cls.sales_user_a = cls.env['res.users'].create({
            'name': 'Sales User A (Test)',
            'login': 'test_sales_a@example.com',
            'email': 'test_sales_a@example.com',
            'group_ids': [(6, 0, [cls.group_user.id, cls.group_sale_salesman.id])],
        })
        cls.sales_user_b = cls.env['res.users'].create({
            'name': 'Sales User B (Test)',
            'login': 'test_sales_b@example.com',
            'email': 'test_sales_b@example.com',
            'group_ids': [(6, 0, [cls.group_user.id, cls.group_sale_salesman.id])],
        })
        cls.manager_user = cls.env['res.users'].create({
            'name': 'Sales Commission Manager (Test)',
            'login': 'test_manager@example.com',
            'email': 'test_manager@example.com',
            'group_ids': [(6, 0, [cls.group_manager.id])],
        })
        cls.accountant_user = cls.env['res.users'].create({
            'name': 'Accountant User (Test)',
            'login': 'test_accountant@example.com',
            'email': 'test_accountant@example.com',
            'group_ids': [(6, 0, [cls.group_accountant.id])],
        })

        # Test Team & Products
        cls.team_a = cls.env['crm.team'].create({
            'name': 'North Sales Team (Test)',
        })
        cls.prod_a = cls.env['product.product'].create({
            'name': 'Standard Service A (Test)',
            'type': 'service',
            'list_price': 50000000,
        })
        cls.prod_b = cls.env['product.product'].create({
            'name': 'Premium Solution B (Test)',
            'type': 'service',
            'list_price': 100000000,
        })

        # Test Partner
        cls.partner = cls.env['res.partner'].create({
            'name': 'Test Client SGT',
            'customer_rank': 1,
        })

        # Find or create CRM Won stage
        cls.stage_won = cls.env['crm.stage'].search([('is_won', '=', True)], limit=1)
        if not cls.stage_won:
            cls.stage_won = cls.env['crm.stage'].create({
                'name': 'Won (Test)',
                'is_won': True,
                'sequence': 100,
            })

        cls.stage_in_progress = cls.env['crm.stage'].search([('is_won', '=', False)], limit=1)
        if not cls.stage_in_progress:
            cls.stage_in_progress = cls.env['crm.stage'].create({
                'name': 'Proposition (Test)',
                'is_won': False,
                'sequence': 1,
            })

    def setUp(self):
        super().setUp()
        # Deactivate demo/other rules to ensure isolated testing
        self.env['sgt.sales.commission.rule'].search([]).write({'active': False})

        # Base Revenue Tier Rules
        # Tier 1: 0 - 100M -> 2%
        self.rule_tier_1 = self.env['sgt.sales.commission.rule'].create({
            'name': 'Test Tier 1: 0 - 100M (2%)',
            'basis': 'all',
            'min_revenue': 0,
            'max_revenue': 100000000,
            'commission_rate': 2.0,
            'sequence': 10,
            'active': True,
        })
        # Tier 2: 100M - 500M -> 5%
        self.rule_tier_2 = self.env['sgt.sales.commission.rule'].create({
            'name': 'Test Tier 2: 100M - 500M (5%)',
            'basis': 'all',
            'min_revenue': 100000000,
            'max_revenue': 500000000,
            'commission_rate': 5.0,
            'sequence': 20,
            'active': True,
        })
        # Tier 3: > 500M -> 8%
        self.rule_tier_3 = self.env['sgt.sales.commission.rule'].create({
            'name': 'Test Tier 3: > 500M (8%)',
            'basis': 'all',
            'min_revenue': 500000000,
            'max_revenue': 0,
            'commission_rate': 8.0,
            'sequence': 30,
            'active': True,
        })

    def test_01_rule_revenue_tier(self):
        """Test rule matching across distinct revenue tiers."""
        Rule = self.env['sgt.sales.commission.rule']

        # Revenue 50M -> Tier 1 (2%)
        matched_50m = Rule.match_rule(basis='deal_won', revenue=50000000)
        self.assertEqual(matched_50m.id, self.rule_tier_1.id)
        self.assertEqual(matched_50m.commission_rate, 2.0)

        # Revenue 250M -> Tier 2 (5%)
        matched_250m = Rule.match_rule(basis='deal_won', revenue=250000000)
        self.assertEqual(matched_250m.id, self.rule_tier_2.id)
        self.assertEqual(matched_250m.commission_rate, 5.0)

        # Revenue 800M -> Tier 3 (8%)
        matched_800m = Rule.match_rule(basis='deal_won', revenue=800000000)
        self.assertEqual(matched_800m.id, self.rule_tier_3.id)
        self.assertEqual(matched_800m.commission_rate, 8.0)

    def test_02_deal_won_creates_commission(self):
        """Marking a CRM lead as Won automatically generates a commission record in draft."""
        lead = self.env['crm.lead'].create({
            'name': 'Deal Won Test 02',
            'partner_id': self.partner.id,
            'user_id': self.sales_user_a.id,
            'expected_revenue': 200000000,
            'stage_id': self.stage_in_progress.id,
        })
        self.assertEqual(lead.commission_count, 0)

        # Action Won
        lead.action_set_won()

        commissions = self.env['sgt.sales.commission'].search([('deal_id', '=', lead.id)])
        self.assertEqual(len(commissions), 1)
        self.assertEqual(commissions.state, 'draft')
        self.assertEqual(commissions.basis, 'deal_won')
        self.assertEqual(commissions.salesperson_id.id, self.sales_user_a.id)
        self.assertEqual(commissions.revenue_amount, 200000000)

    def test_03_commission_calculation_accuracy(self):
        """Validate accurate commission amount calculation based on matched tier rate."""
        lead = self.env['crm.lead'].create({
            'name': 'Deal Calculation Test 03',
            'partner_id': self.partner.id,
            'user_id': self.sales_user_a.id,
            'expected_revenue': 300000000,  # 300M -> Tier 2 (5%) -> 15M
            'stage_id': self.stage_in_progress.id,
        })
        lead.action_set_won()

        comm = self.env['sgt.sales.commission'].search([('deal_id', '=', lead.id)], limit=1)
        self.assertTrue(comm)
        self.assertEqual(comm.commission_rate, 5.0)
        self.assertEqual(comm.commission_value, 15000000.0)

    def test_04_deal_won_duplicate_prevention(self):
        """Clicking Won repeatedly or writing won stage must not create duplicate commission records."""
        lead = self.env['crm.lead'].create({
            'name': 'Duplicate Prevention Test 04',
            'partner_id': self.partner.id,
            'user_id': self.sales_user_a.id,
            'expected_revenue': 200000000,
            'stage_id': self.stage_in_progress.id,
        })
        lead.action_set_won()
        self.assertEqual(lead.commission_count, 1)

        # Re-trigger Won
        lead.action_set_won()
        lead.write({'stage_id': self.stage_won.id})
        lead._generate_deal_won_commission()

        commissions = self.env['sgt.sales.commission'].search([('deal_id', '=', lead.id)])
        self.assertEqual(len(commissions), 1, "Duplicate commissions must NOT be generated for the same Won Deal.")

        # Ensure database unique constraint prevents manual duplicate injection
        with self.assertRaises(ValidationError):
            self.env['sgt.sales.commission'].create({
                'salesperson_id': self.sales_user_a.id,
                'deal_id': lead.id,
                'basis': 'deal_won',
                'revenue_amount': 200000000,
                'commission_rate': 5.0,
                'duplicate_key': commissions.duplicate_key,
            })

    def test_05_paid_invoice_creates_commission(self):
        """Paid customer invoice triggers automatic commission generation."""
        invoice = self.env['account.move'].create({
            'move_type': 'out_invoice',
            'partner_id': self.partner.id,
            'invoice_user_id': self.sales_user_a.id,
            'invoice_date': fields.Date.today(),
            'invoice_line_ids': [(0, 0, {
                'product_id': self.prod_a.id,
                'quantity': 2,
                'price_unit': 50000000,  # 100M total
            })],
        })
        invoice.action_post()
        # Simulate payment state reached
        invoice.write({'payment_state': 'paid'})

        commissions = self.env['sgt.sales.commission'].search([('invoice_id', '=', invoice.id)])
        self.assertTrue(len(commissions) >= 1)
        self.assertEqual(commissions[0].basis, 'paid_invoice')
        self.assertEqual(commissions[0].salesperson_id.id, self.sales_user_a.id)
        self.assertEqual(commissions[0].state, 'draft')

    def test_06_unpaid_invoice_no_commission(self):
        """Posted but unpaid invoices must NOT generate commission."""
        invoice = self.env['account.move'].create({
            'move_type': 'out_invoice',
            'partner_id': self.partner.id,
            'invoice_user_id': self.sales_user_a.id,
            'invoice_line_ids': [(0, 0, {
                'product_id': self.prod_a.id,
                'quantity': 1,
                'price_unit': 80000000,
            })],
        })
        invoice.action_post()
        self.assertEqual(invoice.state, 'posted')
        self.assertEqual(invoice.payment_state, 'not_paid')

        commissions = self.env['sgt.sales.commission'].search([('invoice_id', '=', invoice.id)])
        self.assertEqual(len(commissions), 0, "No commission should be created for unpaid invoices.")

    def test_07_paid_invoice_duplicate_prevention(self):
        """Re-evaluating or writing payment_state repeatedly must not duplicate commission."""
        invoice = self.env['account.move'].create({
            'move_type': 'out_invoice',
            'partner_id': self.partner.id,
            'invoice_user_id': self.sales_user_a.id,
            'invoice_line_ids': [(0, 0, {
                'product_id': self.prod_a.id,
                'quantity': 2,
                'price_unit': 50000000,
            })],
        })
        invoice.action_post()
        invoice.write({'payment_state': 'paid'})
        initial_count = len(self.env['sgt.sales.commission'].search([('invoice_id', '=', invoice.id)]))
        self.assertEqual(initial_count, 1)

        # Trigger re-evaluations
        invoice.write({'payment_state': 'paid'})
        invoice._generate_paid_invoice_commission()

        final_count = len(self.env['sgt.sales.commission'].search([('invoice_id', '=', invoice.id)]))
        self.assertEqual(final_count, 1, "Invoice commission must remain unique without duplicate rows.")

    def test_08_workflow_draft_approved_paid(self):
        """Validate state lifecycle: draft -> approved -> paid and invalid transition prevention."""
        comm = self.env['sgt.sales.commission'].create({
            'salesperson_id': self.sales_user_a.id,
            'basis': 'deal_won',
            'revenue_amount': 100000000,
            'commission_rate': 5.0,
            'state': 'draft',
        })
        self.assertEqual(comm.state, 'draft')

        # Cannot mark as paid directly from draft
        with self.assertRaises(UserError):
            comm.with_user(self.accountant_user).action_paid()

        # Approve by manager
        comm.with_user(self.manager_user).action_approve()
        self.assertEqual(comm.state, 'approved')
        self.assertEqual(comm.approved_by.id, self.manager_user.id)
        self.assertTrue(comm.approved_date)

        # Mark paid by accountant
        comm.with_user(self.accountant_user).action_paid()
        self.assertEqual(comm.state, 'paid')
        self.assertTrue(comm.paid_date)

        # Paid commission cannot be cancelled
        with self.assertRaises(UserError):
            comm.with_user(self.manager_user).action_cancel()

    def test_09_correct_salesperson(self):
        """Commission beneficiary must strictly match salesperson on deal/invoice."""
        lead_b = self.env['crm.lead'].create({
            'name': 'Deal for Salesperson B',
            'partner_id': self.partner.id,
            'user_id': self.sales_user_b.id,
            'expected_revenue': 150000000,
            'stage_id': self.stage_in_progress.id,
        })
        lead_b.action_set_won()

        comm = self.env['sgt.sales.commission'].search([('deal_id', '=', lead_b.id)], limit=1)
        self.assertEqual(comm.salesperson_id.id, self.sales_user_b.id)

    def test_10_team_rule_priority(self):
        """Team-specific rule has priority over generic revenue tier rule."""
        team_rule = self.env['sgt.sales.commission.rule'].create({
            'name': 'North Team Special (7%)',
            'basis': 'all',
            'team_id': self.team_a.id,
            'min_revenue': 0,
            'max_revenue': 0,
            'commission_rate': 7.0,
            'sequence': 5,
            'active': True,
        })

        matched = self.env['sgt.sales.commission.rule'].match_rule(
            basis='deal_won',
            revenue=200000000,  # 200M normally matches Tier 2 (5%)
            team_id=self.team_a.id,
        )
        self.assertEqual(matched.id, team_rule.id)
        self.assertEqual(matched.commission_rate, 7.0)

    def test_11_product_rule_priority(self):
        """Product-specific rule has priority over team and generic tier rules."""
        prod_rule = self.env['sgt.sales.commission.rule'].create({
            'name': 'Product B Special (10%)',
            'basis': 'all',
            'product_id': self.prod_b.id,
            'min_revenue': 0,
            'max_revenue': 0,
            'commission_rate': 10.0,
            'sequence': 5,
            'active': True,
        })

        matched = self.env['sgt.sales.commission.rule'].match_rule(
            basis='paid_invoice',
            revenue=50000000,  # 50M normally matches Tier 1 (2%)
            product_id=self.prod_b.id,
            team_id=self.team_a.id,
        )
        self.assertEqual(matched.id, prod_rule.id)
        self.assertEqual(matched.commission_rate, 10.0)

    def test_12_revenue_tier_boundaries(self):
        """Test exact revenue threshold boundaries (0, min, max, unbounded)."""
        Rule = self.env['sgt.sales.commission.rule']

        # Zero revenue matches Tier 1
        m_zero = Rule.match_rule(basis='all', revenue=0)
        self.assertEqual(m_zero.id, self.rule_tier_1.id)

        # Boundary at 100M: Tier 2 has sequence 20 vs Tier 1 sequence 10,
        # but with tie-breaking towards higher tier or explicit sequence:
        m_100m = Rule.match_rule(basis='all', revenue=100000000)
        self.assertTrue(m_100m.id in (self.rule_tier_1.id, self.rule_tier_2.id))

        # Revenue just above 100M strictly matches Tier 2
        m_101m = Rule.match_rule(basis='all', revenue=100000001)
        self.assertEqual(m_101m.id, self.rule_tier_2.id)

        # Boundary at 500M
        m_500m = Rule.match_rule(basis='all', revenue=500000000)
        self.assertTrue(m_500m.id in (self.rule_tier_2.id, self.rule_tier_3.id))

        # Revenue > 500M matches Tier 3
        m_high = Rule.match_rule(basis='all', revenue=1000000000)
        self.assertEqual(m_high.id, self.rule_tier_3.id)

    def test_13_rule_priority_hierarchy(self):
        """Ensure full hierarchy: (1) Prod+Team+Tier > (2) Prod+Tier > (3) Team+Tier > (4) Tier > (5) Default."""
        Rule = self.env['sgt.sales.commission.rule']

        # Deactivate setUp rules so only the 5 hierarchy levels compete
        self.rule_tier_1.active = False
        self.rule_tier_2.active = False
        self.rule_tier_3.active = False

        # Level 1: Prod + Team + Tier (15%)
        r1 = Rule.create({
            'name': 'L1: Prod+Team+Tier',
            'product_id': self.prod_a.id,
            'team_id': self.team_a.id,
            'min_revenue': 10000000,
            'max_revenue': 100000000,
            'commission_rate': 15.0,
            'active': True,
        })
        # Level 2: Prod + Tier (12%)
        r2 = Rule.create({
            'name': 'L2: Prod+Tier',
            'product_id': self.prod_a.id,
            'min_revenue': 10000000,
            'max_revenue': 100000000,
            'commission_rate': 12.0,
            'active': True,
        })
        # Level 3: Team + Tier (9%)
        r3 = Rule.create({
            'name': 'L3: Team+Tier',
            'team_id': self.team_a.id,
            'min_revenue': 10000000,
            'max_revenue': 100000000,
            'commission_rate': 9.0,
            'active': True,
        })
        # Level 4: Tier (5%)
        r4 = Rule.create({
            'name': 'L4: Tier',
            'min_revenue': 10000000,
            'max_revenue': 100000000,
            'commission_rate': 5.0,
            'active': True,
        })
        # Level 5: Default (1%)
        r5 = Rule.create({
            'name': 'L5: Default',
            'min_revenue': 0,
            'max_revenue': 0,
            'commission_rate': 1.0,
            'active': True,
        })

        # Test hierarchy cascading down as higher-level rules are deactivated
        m = Rule.match_rule(revenue=50000000, product_id=self.prod_a.id, team_id=self.team_a.id)
        self.assertEqual(m.id, r1.id, "Level 1 (Prod+Team+Tier) must win first.")

        r1.active = False
        m = Rule.match_rule(revenue=50000000, product_id=self.prod_a.id, team_id=self.team_a.id)
        self.assertEqual(m.id, r2.id, "Level 2 (Prod+Tier) must win second.")

        r2.active = False
        m = Rule.match_rule(revenue=50000000, product_id=self.prod_a.id, team_id=self.team_a.id)
        self.assertEqual(m.id, r3.id, "Level 3 (Team+Tier) must win third.")

        r3.active = False
        m = Rule.match_rule(revenue=50000000, product_id=self.prod_a.id, team_id=self.team_a.id)
        self.assertEqual(m.id, r4.id, "Level 4 (Tier) must win fourth.")

        r4.active = False
        m = Rule.match_rule(revenue=50000000, product_id=self.prod_a.id, team_id=self.team_a.id)
        self.assertEqual(m.id, r5.id, "Level 5 (Default) must win fifth.")

    def test_14_security_roles_access(self):
        """Validate access control: Salesperson reads own records only; Manager controls workflow; Accounting marks paid."""
        Commission = self.env['sgt.sales.commission']

        comm_a = Commission.create({
            'salesperson_id': self.sales_user_a.id,
            'basis': 'deal_won',
            'revenue_amount': 50000000,
            'commission_rate': 2.0,
            'state': 'draft',
        })
        comm_b = Commission.create({
            'salesperson_id': self.sales_user_b.id,
            'basis': 'deal_won',
            'revenue_amount': 50000000,
            'commission_rate': 2.0,
            'state': 'draft',
        })

        # Sales User A can only see User A's commission
        user_a_records = Commission.with_user(self.sales_user_a).search([])
        self.assertIn(comm_a.id, user_a_records.ids)
        self.assertNotIn(comm_b.id, user_a_records.ids)

        # Sales User A cannot approve commissions
        with self.assertRaises(AccessError):
            # Record rule / access rights prevent write on non-own or approving
            comm_b.with_user(self.sales_user_a).action_approve()

        # Manager can see both and approve
        manager_records = Commission.with_user(self.manager_user).search([])
        self.assertIn(comm_a.id, manager_records.ids)
        self.assertIn(comm_b.id, manager_records.ids)
        comm_a.with_user(self.manager_user).action_approve()
        self.assertEqual(comm_a.state, 'approved')

        # Accounting can mark approved commission as paid
        comm_a.with_user(self.accountant_user).action_paid()
        self.assertEqual(comm_a.state, 'paid')

    def test_15_currency_rounding(self):
        """Calculate commission value with accurate currency precision rounding."""
        # Test VND (0 decimal places)
        comm_vnd = self.env['sgt.sales.commission'].create({
            'salesperson_id': self.sales_user_a.id,
            'basis': 'deal_won',
            'revenue_amount': 33333333,
            'commission_rate': 3.33,  # 33333333 * 0.0333 = 1109999.9889 -> rounded to 1110000
        })
        self.assertEqual(comm_vnd.commission_value, round(comm_vnd.commission_value, 0))

    def test_16_no_matching_rule_handled(self):
        """When no rule matches criteria, system handles gracefully without crashing."""
        # Deactivate all rules
        self.env['sgt.sales.commission.rule'].search([]).write({'active': False})

        matched = self.env['sgt.sales.commission.rule'].match_rule(
            basis='deal_won',
            revenue=100000000,
        )
        self.assertFalse(matched)

        # Creating won lead does not crash and creates 0 commissions
        lead = self.env['crm.lead'].create({
            'name': 'No Rule Lead Test 16',
            'partner_id': self.partner.id,
            'user_id': self.sales_user_a.id,
            'expected_revenue': 100000000,
            'stage_id': self.stage_in_progress.id,
        })
        lead.action_set_won()
        self.assertEqual(lead.commission_count, 0)

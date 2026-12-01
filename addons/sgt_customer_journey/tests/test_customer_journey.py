# -*- coding: utf-8 -*-
from datetime import datetime, timedelta
from odoo.tests.common import TransactionCase
from odoo.tests import tagged
from odoo import fields


@tagged('post_install', '-at_install', 'sgt_customer_journey')
class TestCustomerJourney(TransactionCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.Journey = cls.env['sgt.customer.journey']
        cls.Partner = cls.env['res.partner']
        cls.Lead = cls.env['crm.lead']
        cls.SaleOrder = cls.env['sale.order']
        cls.AccountMove = cls.env['account.move']

        # Setup test partner
        cls.partner = cls.Partner.create({
            'name': 'Test Journey Customer',
            'email': 'customer@testjourney.com',
            'is_company': True,
        })

        # Setup test product for sales and invoices
        cls.product = cls.env['product.product'].create({
            'name': 'Consulting Service',
            'type': 'service',
            'list_price': 1000.0,
        })

    def test_01_lead_created_event(self):
        """Test 1: Lead created with partner generates 'lead' / 'created' event."""
        lead = self.Lead.create({
            'name': 'Inbound ERP Inquiry',
            'partner_id': self.partner.id,
            'type': 'lead',
        })
        event = self.Journey.search([
            ('customer_id', '=', self.partner.id),
            ('record_model', '=', 'crm.lead'),
            ('record_id', '=', lead.id),
            ('stage', '=', 'lead'),
            ('event_type', '=', 'created'),
        ], limit=1)
        self.assertTrue(event, "A Customer Journey event for lead created should exist.")
        self.assertEqual(event.stage, 'lead')
        self.assertEqual(event.event_type, 'created')

    def test_02_contact_converted_event(self):
        """Test 2: Assigning partner to existing lead generates 'contact' / 'converted' event."""
        lead = self.Lead.create({
            'name': 'Cold Website Visitor',
            'type': 'lead',
        })
        # Assign partner to lead
        lead.write({'partner_id': self.partner.id})

        event = self.Journey.search([
            ('customer_id', '=', self.partner.id),
            ('record_model', '=', 'crm.lead'),
            ('record_id', '=', lead.id),
            ('stage', '=', 'contact'),
            ('event_type', '=', 'converted'),
        ], limit=1)
        self.assertTrue(event, "Assigning partner to lead should record a contact converted event.")

    def test_03_deal_created_event(self):
        """Test 3: Converting lead to opportunity generates 'deal' / 'created' event."""
        lead = self.Lead.create({
            'name': 'Enterprise Migration Deal',
            'partner_id': self.partner.id,
            'type': 'lead',
        })
        lead.write({'type': 'opportunity'})

        event = self.Journey.search([
            ('customer_id', '=', self.partner.id),
            ('record_model', '=', 'crm.lead'),
            ('record_id', '=', lead.id),
            ('stage', '=', 'deal'),
            ('event_type', '=', 'created'),
        ], limit=1)
        self.assertTrue(event, "Converting lead to opportunity should record a deal created event.")

    def test_04_deal_won_event(self):
        """Test 4: Marking deal won generates 'deal' / 'won' event."""
        opp = self.Lead.create({
            'name': 'Signed SLA Deal',
            'partner_id': self.partner.id,
            'type': 'opportunity',
            'expected_revenue': 50000.0,
        })
        opp.action_set_won()

        event = self.Journey.search([
            ('customer_id', '=', self.partner.id),
            ('record_model', '=', 'crm.lead'),
            ('record_id', '=', opp.id),
            ('stage', '=', 'deal'),
            ('event_type', '=', 'won'),
        ], limit=1)
        self.assertTrue(event, "Marking deal as won should record a deal won event.")

    def test_05_deal_lost_event(self):
        """Test 5: Marking deal lost generates 'deal' / 'lost' event."""
        opp = self.Lead.create({
            'name': 'Cancelled Expansion Opportunity',
            'partner_id': self.partner.id,
            'type': 'opportunity',
        })
        opp.action_set_lost()

        event = self.Journey.search([
            ('customer_id', '=', self.partner.id),
            ('record_model', '=', 'crm.lead'),
            ('record_id', '=', opp.id),
            ('stage', '=', 'deal'),
            ('event_type', '=', 'lost'),
        ], limit=1)
        self.assertTrue(event, "Marking deal as lost should record a deal lost event.")

    def test_06_sale_confirmed_event(self):
        """Test 6: Confirming first sale order records 'sale' / 'confirmed', purchase_number=1."""
        so = self.SaleOrder.create({
            'partner_id': self.partner.id,
            'order_line': [(0, 0, {
                'product_id': self.product.id,
                'product_uom_qty': 2,
                'price_unit': 1000.0,
            })],
        })
        so.action_confirm()

        event = self.Journey.search([
            ('customer_id', '=', self.partner.id),
            ('record_model', '=', 'sale.order'),
            ('record_id', '=', so.id),
        ], limit=1)
        self.assertTrue(event, "First confirmed sale order must record an event.")
        self.assertEqual(event.stage, 'sale')
        self.assertEqual(event.event_type, 'confirmed')
        self.assertEqual(event.purchase_number, 1)
        self.assertFalse(event.is_repeat_purchase)

    def test_07_repeat_purchase_event(self):
        """Test 7: Confirming second sale order records 'repeat_purchase', purchase_number=2, is_repeat=True."""
        # Confirm first order
        so1 = self.SaleOrder.create({
            'partner_id': self.partner.id,
            'order_line': [(0, 0, {
                'product_id': self.product.id,
                'product_uom_qty': 1,
                'price_unit': 1000.0,
            })],
        })
        so1.action_confirm()

        # Confirm second order
        so2 = self.SaleOrder.create({
            'partner_id': self.partner.id,
            'order_line': [(0, 0, {
                'product_id': self.product.id,
                'product_uom_qty': 5,
                'price_unit': 1000.0,
            })],
        })
        so2.action_confirm()

        event2 = self.Journey.search([
            ('customer_id', '=', self.partner.id),
            ('record_model', '=', 'sale.order'),
            ('record_id', '=', so2.id),
        ], limit=1)
        self.assertTrue(event2, "Second confirmed sale order must record a repeat purchase event.")
        self.assertEqual(event2.stage, 'repeat_purchase')
        self.assertEqual(event2.event_type, 'repeat_purchase')
        self.assertEqual(event2.purchase_number, 2)
        self.assertTrue(event2.is_repeat_purchase)

    def test_08_invoice_created_event(self):
        """Test 8: Posting an out_invoice creates 'invoice' / 'invoice_created'."""
        invoice = self.AccountMove.create({
            'move_type': 'out_invoice',
            'partner_id': self.partner.id,
            'invoice_date': fields.Date.today(),
            'invoice_line_ids': [(0, 0, {
                'product_id': self.product.id,
                'quantity': 1,
                'price_unit': 2000.0,
            })],
        })
        invoice.action_post()

        event = self.Journey.search([
            ('customer_id', '=', self.partner.id),
            ('record_model', '=', 'account.move'),
            ('record_id', '=', invoice.id),
            ('event_type', '=', 'invoice_created'),
        ], limit=1)
        self.assertTrue(event, "Posted invoice must create an invoice_created event.")
        self.assertEqual(event.stage, 'invoice')

    def test_09_invoice_paid_event(self):
        """Test 9: Paid invoice creates 'invoice' / 'invoice_paid'."""
        invoice = self.AccountMove.create({
            'move_type': 'out_invoice',
            'partner_id': self.partner.id,
            'invoice_date': fields.Date.today(),
            'invoice_line_ids': [(0, 0, {
                'product_id': self.product.id,
                'quantity': 1,
                'price_unit': 3000.0,
            })],
        })
        invoice.action_post()
        # Simulate payment state
        invoice.write({'payment_state': 'paid'})

        event = self.Journey.search([
            ('customer_id', '=', self.partner.id),
            ('record_model', '=', 'account.move'),
            ('record_id', '=', invoice.id),
            ('event_type', '=', 'invoice_paid'),
        ], limit=1)
        self.assertTrue(event, "Paid invoice must record an invoice_paid event.")

    def test_10_anti_duplication(self):
        """Test 10: Anti-duplication prevents duplicate events for same logical key."""
        vals = {
            'customer_id': self.partner.id,
            'stage': 'lead',
            'event_type': 'created',
            'record_model': 'crm.lead',
            'record_id': 99999,
        }
        ev1 = self.Journey.register_event(dict(vals))
        ev2 = self.Journey.register_event(dict(vals))
        self.assertEqual(ev1.id, ev2.id, "Second call with same logical key must return existing record.")

    def test_11_duration_calculation(self):
        """Test 11: Duration between consecutive events is computed in days."""
        now = fields.Datetime.now()
        p = self.Partner.create({'name': 'Duration Test Partner'})

        ev1 = self.Journey.register_event({
            'customer_id': p.id,
            'stage': 'lead',
            'event_type': 'created',
            'record_model': 'crm.lead',
            'record_id': 8801,
            'datetime': now - timedelta(days=5),
        })

        ev2 = self.Journey.register_event({
            'customer_id': p.id,
            'stage': 'contact',
            'event_type': 'converted',
            'record_model': 'crm.lead',
            'record_id': 8801,
            'datetime': now,
        })
        self.assertAlmostEqual(ev2.duration_from_previous, 5.0, delta=0.2)
        self.assertEqual(ev2.previous_event_id.id, ev1.id)

    def test_12_bottleneck_detection(self):
        """Test 12: Dashboard data correctly identifies bottleneck stage with highest duration."""
        now = fields.Datetime.now()
        p = self.Partner.create({'name': 'Bottleneck Test Partner'})

        # Lead -> Contact (1 day)
        self.Journey.register_event({
            'customer_id': p.id, 'stage': 'lead', 'event_type': 'created',
            'record_model': 'crm.lead', 'record_id': 7701, 'datetime': now - timedelta(days=20),
        })
        self.Journey.register_event({
            'customer_id': p.id, 'stage': 'contact', 'event_type': 'converted',
            'record_model': 'crm.lead', 'record_id': 7701, 'datetime': now - timedelta(days=19),
        })
        # Contact -> Deal (14 days - the bottleneck!)
        self.Journey.register_event({
            'customer_id': p.id, 'stage': 'deal', 'event_type': 'created',
            'record_model': 'crm.lead', 'record_id': 7701, 'datetime': now - timedelta(days=5),
        })
        # Deal -> Sale (2 days)
        self.Journey.register_event({
            'customer_id': p.id, 'stage': 'sale', 'event_type': 'confirmed',
            'record_model': 'sale.order', 'record_id': 7701, 'datetime': now - timedelta(days=3),
        })

        dash_data = self.Journey.get_dashboard_data({'customer_id': p.id})
        self.assertIn('Contact → Deal', dash_data['kpi']['bottleneck_stage'])
        self.assertAlmostEqual(dash_data['kpi']['bottleneck_duration'], 14.0, delta=0.5)

    def test_13_zero_data_safety(self):
        """Test 13: Dashboard metrics run safely on empty dataset without ZeroDivisionError."""
        fresh_partner = self.Partner.create({'name': 'Zero Events Partner'})
        dash_data = self.Journey.get_dashboard_data({'customer_id': fresh_partner.id})

        self.assertIsNotNone(dash_data)
        self.assertEqual(dash_data['kpi']['total_customers'], 0)
        self.assertEqual(dash_data['kpi']['repeat_purchase_rate'], 0.0)
        self.assertEqual(dash_data['kpi']['avg_journey_duration'], 0.0)
        self.assertEqual(dash_data['kpi']['bottleneck_duration'], 0.0)

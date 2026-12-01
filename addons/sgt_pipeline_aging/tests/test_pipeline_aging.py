# -*- coding: utf-8 -*-
from datetime import datetime, timedelta
from odoo.tests.common import TransactionCase
from odoo.tests import tagged
from odoo import fields


@tagged('post_install', '-at_install', 'sgt_pipeline_aging')
class TestPipelineAging(TransactionCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.Lead = cls.env['crm.lead']
        cls.Stage = cls.env['crm.stage']
        cls.Partner = cls.env['res.partner']
        cls.History = cls.env['sgt.pipeline.stage.history']
        cls.Report = cls.env['sgt.pipeline.aging.report']

        # Setup test manager & salesperson
        cls.manager = cls.env.ref('base.user_admin')
        cls.salesperson = cls.env['res.users'].create({
            'name': 'Test Aging Salesperson',
            'login': 'aging_salesperson@example.com',
            'email': 'aging_salesperson@example.com',
        })

        # Setup test partner
        cls.partner = cls.Partner.create({
            'name': 'Aging Test Customer Corp',
            'email': 'aging_customer@example.com',
        })

        # Setup custom test stages with explicit SLAs
        cls.stage_new = cls.Stage.create({
            'name': 'Aging Stage 1: New',
            'sequence': 10,
            'max_days': 5,
            'warning_days': 3,
            'manager_id': cls.manager.id,
            'auto_activity': True,
            'auto_email': True,
        })

        cls.stage_prop = cls.Stage.create({
            'name': 'Aging Stage 2: Proposal',
            'sequence': 20,
            'max_days': 7,
            'warning_days': 4,
            'manager_id': cls.manager.id,
            'auto_activity': True,
            'auto_email': True,
        })

        cls.stage_won = cls.Stage.create({
            'name': 'Aging Stage 3: Won',
            'sequence': 30,
            'is_won': True,
            'max_days': 0,
        })

    def test_01_entered_stage_date_on_create(self):
        """Test 1: Lead creation initializes entered_stage_date and creates stage history log."""
        lead = self.Lead.create({
            'name': 'New Inbound Opportunity',
            'partner_id': self.partner.id,
            'stage_id': self.stage_new.id,
            'user_id': self.salesperson.id,
            'expected_revenue': 10000000.0,
        })
        self.assertTrue(lead.entered_stage_date, "entered_stage_date should be automatically populated on create.")

        history = self.History.search([('lead_id', '=', lead.id)])
        self.assertEqual(len(history), 1, "An initial stage history record should be created.")
        self.assertEqual(history.stage_id.id, self.stage_new.id)
        self.assertFalse(history.exit_date)
        self.assertTrue(history.is_current_stage)

    def test_02_stage_change_updates_date_and_history(self):
        """Test 2: Changing stage closes old history, resets alert flag, and starts new history."""
        now = fields.Datetime.now()
        past_date = now - timedelta(days=4)

        lead = self.Lead.create({
            'name': 'Stage Transition Deal',
            'partner_id': self.partner.id,
            'stage_id': self.stage_new.id,
            'entered_stage_date': past_date,
        })

        # Transition to Proposal stage
        lead.write({'stage_id': self.stage_prop.id})

        # Check entered_stage_date updated
        self.assertTrue(lead.entered_stage_date >= now - timedelta(seconds=5))

        # Check histories: old closed, new opened
        histories = self.History.search([('lead_id', '=', lead.id)], order='entered_date asc')
        self.assertEqual(len(histories), 2, "There should be 2 stage history entries after stage transition.")

        old_hist = histories[0]
        new_hist = histories[1]

        self.assertEqual(old_hist.stage_id.id, self.stage_new.id)
        self.assertTrue(old_hist.exit_date, "Previous history entry must have exit_date filled.")
        self.assertFalse(old_hist.is_current_stage)

        self.assertEqual(new_hist.stage_id.id, self.stage_prop.id)
        self.assertFalse(new_hist.exit_date)
        self.assertTrue(new_hist.is_current_stage)

    def test_03_age_days_calculation(self):
        """Test 3: Age days is correctly calculated from entered_stage_date."""
        now = fields.Datetime.now()
        ten_days_ago = now - timedelta(days=10)

        lead = self.Lead.create({
            'name': 'Aging Calc Opportunity',
            'stage_id': self.stage_new.id,
            'entered_stage_date': ten_days_ago,
        })
        lead._compute_stage_aging()

        self.assertEqual(lead.age_days, 10)
        self.assertAlmostEqual(lead.age_days_float, 10.0, delta=0.2)
        self.assertEqual(lead.aging_bracket, 'b8_14')

    def test_04_overdue_flag_and_days_overdue(self):
        """Test 4: Exceeding max_days flags deal as overdue and computes days_overdue."""
        now = fields.Datetime.now()
        # Stage max_days is 5, deal is 9 days old
        nine_days_ago = now - timedelta(days=9)

        lead = self.Lead.create({
            'name': 'Overdue Deal',
            'stage_id': self.stage_new.id, # max_days = 5
            'entered_stage_date': nine_days_ago,
            'expected_revenue': 50000000.0,
        })
        lead._compute_stage_aging()

        self.assertTrue(lead.is_overdue_stage)
        self.assertEqual(lead.days_overdue, 4) # 9 - 5 = 4
        self.assertEqual(lead.stage_aging_status, 'overdue')

    def test_05_warning_status(self):
        """Test 5: Deal between warning_days and max_days is marked 'At Risk' (warning)."""
        now = fields.Datetime.now()
        # Stage max_days = 7, warning_days = 4. Deal is 5 days old.
        five_days_ago = now - timedelta(days=5)

        lead = self.Lead.create({
            'name': 'At Risk Deal',
            'stage_id': self.stage_prop.id,
            'entered_stage_date': five_days_ago,
        })
        lead._compute_stage_aging()

        self.assertFalse(lead.is_overdue_stage)
        self.assertEqual(lead.stage_aging_status, 'warning')
        self.assertEqual(lead.days_overdue, 0)

    def test_06_won_lost_deals_not_overdue(self):
        """Test 6: Won and Lost deals are never marked as overdue."""
        now = fields.Datetime.now()
        long_ago = now - timedelta(days=30)

        # Won deal
        lead_won = self.Lead.create({
            'name': 'Won Deal (Long Ago)',
            'stage_id': self.stage_won.id,
            'probability': 100.0,
            'entered_stage_date': long_ago,
        })
        lead_won._compute_stage_aging()
        self.assertFalse(lead_won.is_overdue_stage)
        self.assertEqual(lead_won.stage_aging_status, 'normal')

        # Lost deal
        lead_lost = self.Lead.create({
            'name': 'Lost Deal',
            'stage_id': self.stage_new.id,
            'active': False,
            'entered_stage_date': long_ago,
        })
        lead_lost._compute_stage_aging()
        self.assertFalse(lead_lost.is_overdue_stage)
        self.assertEqual(lead_lost.stage_aging_status, 'normal')

    def test_07_cron_check_and_escalation(self):
        """Test 7: Daily cron identifies overdue deals and triggers notifications."""
        now = fields.Datetime.now()
        overdue_date = now - timedelta(days=12)

        lead = self.Lead.create({
            'name': 'Cron Target Overdue Deal',
            'stage_id': self.stage_new.id, # max_days = 5
            'entered_stage_date': overdue_date,
            'user_id': self.salesperson.id,
            'expected_revenue': 20000000.0,
        })

        self.assertFalse(lead.overdue_alert_sent)

        # Run Cron
        self.Lead.cron_check_pipeline_aging()

        lead.invalidate_recordset()
        lead = self.Lead.browse(lead.id)
        self.assertTrue(lead.overdue_alert_sent, "Cron must mark overdue_alert_sent as True.")

    def test_08_activity_and_email_escalation(self):
        """Test 8: Escalation creates high-priority mail.activity for the stage manager."""
        now = fields.Datetime.now()
        overdue_date = now - timedelta(days=15)

        lead = self.Lead.create({
            'name': 'Escalation Activity Deal',
            'stage_id': self.stage_new.id,
            'entered_stage_date': overdue_date,
            'user_id': self.salesperson.id,
            'expected_revenue': 75000000.0,
        })

        lead._send_stage_overdue_escalation()

        # Check mail.activity created for manager
        activity = self.env['mail.activity'].search([
            ('res_model', '=', 'crm.lead'),
            ('res_id', '=', lead.id),
            ('user_id', '=', self.manager.id),
        ])
        self.assertTrue(activity, "An escalation activity should be scheduled for the sales manager.")
        self.assertIn("Aging Warning", activity.summary)

    def test_09_manual_escalation_button(self):
        """Test 9: Manual action button triggers escalation successfully."""
        now = fields.Datetime.now()
        lead = self.Lead.create({
            'name': 'Manual Alert Deal',
            'stage_id': self.stage_new.id,
            'entered_stage_date': now - timedelta(days=8),
        })
        lead._compute_stage_aging()

        res = lead.action_send_manual_overdue_alert()
        self.assertEqual(res.get('type'), 'ir.actions.client')
        self.assertTrue(lead.overdue_alert_sent)

    def test_10_sql_aging_report_view(self):
        """Test 10: SQL Analysis Report view queries correctly."""
        now = fields.Datetime.now()
        lead = self.Lead.create({
            'name': 'SQL Report Deal',
            'partner_id': self.partner.id,
            'stage_id': self.stage_prop.id,
            'entered_stage_date': now - timedelta(days=10),
            'expected_revenue': 80000000.0,
        })
        lead._compute_stage_aging()
        self.env.flush_all()

        report_record = self.Report.search([('lead_id', '=', lead.id)], limit=1)
        self.assertTrue(report_record, "Deal should appear in sgt.pipeline.aging.report view.")
        self.assertEqual(report_record.age_days, 10)
        self.assertTrue(report_record.is_overdue)
        self.assertEqual(report_record.expected_revenue, 80000000.0)

    def test_11_dashboard_data_api(self):
        """Test 11: Dashboard data API returns valid KPI metrics and charts."""
        now = fields.Datetime.now()
        self.Lead.create({
            'name': 'Dashboard Deal 1',
            'stage_id': self.stage_new.id,
            'entered_stage_date': now - timedelta(days=12),
            'expected_revenue': 30000000.0,
        })
        self.Lead.create({
            'name': 'Dashboard Deal 2',
            'stage_id': self.stage_prop.id,
            'entered_stage_date': now - timedelta(days=2),
            'expected_revenue': 50000000.0,
        })

        dash_data = self.Report.get_dashboard_data({})
        self.assertIsNotNone(dash_data)
        self.assertIn('kpi', dash_data)
        self.assertIn('charts', dash_data)
        self.assertIn('overdue_table', dash_data)
        self.assertGreaterEqual(dash_data['kpi']['total_deals'], 2)
        self.assertGreaterEqual(dash_data['kpi']['overdue_count'], 1)

    def test_12_zero_data_safety(self):
        """Test 12: get_dashboard_data handles zero records safely without ZeroDivisionError."""
        dash_data = self.Report.get_dashboard_data({'salesperson_id': 999999})
        self.assertEqual(dash_data['kpi']['total_deals'], 0)
        self.assertEqual(dash_data['kpi']['avg_age'], 0.0)
        self.assertEqual(dash_data['kpi']['stagnant_rate'], 0.0)
        self.assertEqual(len(dash_data['overdue_table']), 0)

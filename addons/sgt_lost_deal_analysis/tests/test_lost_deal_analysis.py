# -*- coding: utf-8 -*-
from odoo.tests.common import TransactionCase
from odoo.tests import tagged
from odoo.exceptions import ValidationError, UserError
from odoo import fields
from ..models.ai_keyword_analyzer import LostDealAIAnalyzer

@tagged('post_install', '-at_install', 'sgt_lost_deal_analysis')
class TestLostDealAnalysis(TransactionCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.Lead = cls.env['crm.lead']
        cls.Reason = cls.env['crm.lost.reason']
        cls.Competitor = cls.env['crm.competitor']
        cls.Partner = cls.env['res.partner']
        cls.Report = cls.env['sgt.lost.deal.report']

        cls.partner = cls.Partner.create({'name': 'Test Client Corp'})
        cls.reason_price = cls.Reason.create({'name': 'Giá quá cao'})
        cls.reason_competitor = cls.Reason.create({'name': 'Thua đối thủ'})
        cls.competitor_misa = cls.Competitor.create({
            'name': 'MISA',
            'website': 'https://misa.vn'
        })

    def test_01_mandatory_lost_reason_on_write(self):
        """Test 1: Marking a lead as lost without lost_reason_id raises ValidationError."""
        lead = self.Lead.create({
            'name': 'Active Opportunity Deal',
            'partner_id': self.partner.id,
            'expected_revenue': 50000000.0,
        })
        with self.assertRaises(ValidationError):
            lead.write({'active': False, 'probability': 0.0})

    def test_02_marking_lost_with_reason_succeeds(self):
        """Test 2: Marking a lead as lost with lost_reason_id succeeds and sets lost_date."""
        lead = self.Lead.create({
            'name': 'Deal Lost with Reason',
            'partner_id': self.partner.id,
            'expected_revenue': 80000000.0,
        })
        lead.write({
            'lost_reason_id': self.reason_price.id,
            'active': False,
            'probability': 0.0,
        })
        self.assertFalse(lead.active)
        self.assertTrue(lead.lost_date)
        self.assertTrue(lead.is_lost_deal)

    def test_03_ai_analyzer_pricing_category(self):
        """Test 3: AI analyzer classifies pricing feedback accurately."""
        feedback = "Báo giá quá đắt, chi phí vượt ngân sách dự toán của công ty"
        res = LostDealAIAnalyzer.analyze(feedback)
        self.assertEqual(res['category'], 'pricing')
        self.assertIn('đắt', res['keywords'])

    def test_04_ai_analyzer_competitor_detection(self):
        """Test 4: AI analyzer detects competitor mention and extracts name."""
        feedback = "Khách hàng đã ký hợp đồng bên MISA vì chiết khấu sâu hơn"
        res = LostDealAIAnalyzer.analyze(feedback)
        self.assertIn(res['category'], ['competitor', 'pricing'])
        self.assertEqual(res['competitor_name'], 'MISA')

    def test_05_ai_analyzer_product_fit(self):
        """Test 5: AI analyzer identifies missing features feedback."""
        feedback = "Hệ thống thiếu tính năng mobile app và báo cáo tùy biến phức tạp"
        res = LostDealAIAnalyzer.analyze(feedback)
        self.assertEqual(res['category'], 'product_fit')
        self.assertIn('tính năng', res['keywords'])

    def test_06_ai_analyzer_timing(self):
        """Test 6: AI analyzer identifies postponed project."""
        feedback = "Khách hàng hoãn dự án sang năm sau do chưa có nhu cầu cấp bách"
        res = LostDealAIAnalyzer.analyze(feedback)
        self.assertEqual(res['category'], 'timing')
        self.assertIn('hoãn', res['keywords'])

    def test_07_ai_analyzer_service_and_sentiment(self):
        """Test 7: AI analyzer detects service issues and negative sentiment."""
        feedback = "Nhân viên tư vấn phản hồi rất chậm, hỗ trợ kém và thái độ không nhiệt tình"
        res = LostDealAIAnalyzer.analyze(feedback)
        self.assertEqual(res['category'], 'service')
        self.assertEqual(res['sentiment'], 'negative')

    def test_08_wizard_application(self):
        """Test 8: crm.lead.lost wizard applies reasons and triggers AI categorization."""
        lead = self.Lead.create({
            'name': 'Wizard Target Deal',
            'partner_id': self.partner.id,
            'expected_revenue': 120000000.0,
        })

        wizard = self.env['crm.lead.lost'].with_context(active_ids=[lead.id]).create({
            'lost_reason_id': self.reason_price.id,
            'competitor_id': self.competitor_misa.id,
            'lost_feedback': 'Giá cao hơn ngân sách dự toán',
        })
        wizard.action_lost_reason_apply()

        lead.invalidate_recordset()
        self.assertFalse(lead.active)
        self.assertEqual(lead.lost_reason_id.id, self.reason_price.id)
        self.assertEqual(lead.competitor_id.id, self.competitor_misa.id)
        self.assertEqual(lead.lost_category, 'pricing')

    def test_09_competitor_statistics(self):
        """Test 9: Competitor computes lost deal count and lost revenue total."""
        lead = self.Lead.create({
            'name': 'Deal Lost to MISA',
            'partner_id': self.partner.id,
            'expected_revenue': 60000000.0,
            'competitor_id': self.competitor_misa.id,
            'lost_reason_id': self.reason_competitor.id,
            'active': False,
            'probability': 0.0,
        })
        self.competitor_misa._compute_lost_stats()
        self.assertGreaterEqual(self.competitor_misa.lost_lead_count, 1)
        self.assertGreaterEqual(self.competitor_misa.lost_revenue_total, 60000000.0)

    def test_10_sql_report_view(self):
        """Test 10: SQL View sgt.lost.deal.report queries data correctly."""
        lead = self.Lead.create({
            'name': 'SQL Report Lost Deal',
            'partner_id': self.partner.id,
            'expected_revenue': 45000000.0,
            'lost_reason_id': self.reason_price.id,
            'active': False,
            'probability': 0.0,
        })
        self.env.flush_all()
        report_record = self.Report.search([('lead_id', '=', lead.id)], limit=1)
        self.assertTrue(report_record)
        self.assertEqual(report_record.expected_revenue, 45000000.0)

    def test_11_dashboard_data_api(self):
        """Test 11: get_dashboard_data returns complete KPI, charts, and table structure."""
        data = self.Report.get_dashboard_data({})
        self.assertIn('kpi', data)
        self.assertIn('charts', data)
        self.assertIn('recommendations', data)
        self.assertIn('top_lost_table', data)
        self.assertIn('keyword_cloud', data)

    def test_12_zero_data_safety(self):
        """Test 12: get_dashboard_data handles non-matching filters safely without ZeroDivisionError."""
        data = self.Report.get_dashboard_data({'salesperson_id': 999999})
        self.assertEqual(data['kpi']['total_lost_deals'], 0)
        self.assertEqual(data['kpi']['total_lost_revenue'], 0.0)
        self.assertEqual(data['kpi']['avg_lost_value'], 0.0)
        self.assertEqual(len(data['top_lost_table']), 0)

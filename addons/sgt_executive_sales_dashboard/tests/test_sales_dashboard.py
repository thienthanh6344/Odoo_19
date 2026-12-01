# -*- coding: utf-8 -*-
from datetime import datetime, date
from dateutil.relativedelta import relativedelta
from odoo.tests.common import TransactionCase, tagged


@tagged('post_install', '-at_install', 'sgt_dashboard')
class TestExecutiveSalesDashboard(TransactionCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.Dashboard = cls.env['sales.executive.dashboard']
        cls.Lead = cls.env['crm.lead']
        cls.Order = cls.env['sale.order']
        cls.Partner = cls.env['res.partner']
        cls.Team = cls.env['crm.team']
        cls.Source = cls.env['utm.source']
        cls.User = cls.env['res.users']

        # Ensure demo test partner
        cls.partner = cls.Partner.create({
            'name': 'Test Dashboard Partner Co',
            'email': 'dashboard_test@example.com',
        })

        # Ensure sales team
        cls.team = cls.Team.search([], limit=1)
        if not cls.team:
            cls.team = cls.Team.create({'name': 'Test Executive Sales Team'})

        # Ensure UTM source
        cls.source = cls.Source.search([], limit=1)
        if not cls.source:
            cls.source = cls.Source.create({'name': 'Test Digital Campaign'})

        # Create sample opportunity
        cls.won_stage = cls.env['crm.stage'].search([('is_won', '=', True)], limit=1)
        cls.new_stage = cls.env['crm.stage'].search([('is_won', '=', False)], order='sequence asc', limit=1)

        cls.lead_open = cls.Lead.create({
            'name': 'Big Opportunity Open Deal',
            'partner_id': cls.partner.id,
            'expected_revenue': 50000000,
            'probability': 40,
            'stage_id': cls.new_stage.id if cls.new_stage else False,
            'team_id': cls.team.id,
            'source_id': cls.source.id,
            'user_id': cls.env.user.id,
        })

        cls.lead_won = cls.Lead.create({
            'name': 'Big Opportunity Won Deal',
            'partner_id': cls.partner.id,
            'expected_revenue': 80000000,
            'probability': 100,
            'stage_id': cls.won_stage.id if cls.won_stage else False,
            'team_id': cls.team.id,
            'source_id': cls.source.id,
            'user_id': cls.env.user.id,
        })

        # Ensure product for order line
        cls.Product = cls.env['product.product']
        cls.product = cls.Product.search([], limit=1)
        if not cls.product:
            cls.product = cls.Product.create({
                'name': 'Executive Consulting Service',
                'type': 'service',
                'list_price': 25000000.0,
            })

        # Create sample confirmed sale order
        cls.sale_order = cls.Order.create({
            'partner_id': cls.partner.id,
            'team_id': cls.team.id,
            'user_id': cls.env.user.id,
            'order_line': [(0, 0, {
                'product_id': cls.product.id,
                'name': cls.product.name,
                'product_uom_qty': 1.0,
                'price_unit': 25000000.0,
            })],
        })
        cls.sale_order.action_confirm()

    def test_01_filter_options(self):
        """Kiểm tra API trả về đầy đủ danh sách bộ lọc Teams, Sources, Salespersons"""
        options = self.Dashboard.get_filter_options()
        self.assertIn('teams', options)
        self.assertIn('sources', options)
        self.assertIn('salespersons', options)
        self.assertIn('current_user', options)

        self.assertTrue(len(options['teams']) >= 1, "Phải có ít nhất 1 Sales Team")
        self.assertTrue(len(options['sources']) >= 1, "Phải có ít nhất 1 UTM Source")
        self.assertTrue(len(options['salespersons']) >= 1, "Phải có ít nhất 1 Salesperson")
        self.assertEqual(options['current_user']['id'], self.env.user.id)

    def test_02_period_date_range_calc(self):
        """Kiểm tra logic tính toán khoảng ngày cho từng period"""
        # Test today
        df, dt, pdf, pdt = self.Dashboard._get_period_date_range('today')
        self.assertEqual(df, date.today())
        self.assertEqual(dt, date.today())

        # Test this_week
        df, dt, pdf, pdt = self.Dashboard._get_period_date_range('this_week')
        self.assertIsNotNone(df)
        self.assertIsNotNone(dt)
        self.assertTrue(df <= dt)

        # Test this_month
        df, dt, pdf, pdt = self.Dashboard._get_period_date_range('this_month')
        self.assertEqual(df.day, 1)

        # Test this_quarter
        df, dt, pdf, pdt = self.Dashboard._get_period_date_range('this_quarter')
        self.assertIsNotNone(df)
        self.assertIsNotNone(dt)

        # Test this_year
        df, dt, pdf, pdt = self.Dashboard._get_period_date_range('this_year')
        self.assertEqual(df, date(date.today().year, 1, 1))
        self.assertEqual(dt, date(date.today().year, 12, 31))

        # Test custom
        c_from = "2026-01-01"
        c_to = "2026-03-31"
        df, dt, pdf, pdt = self.Dashboard._get_period_date_range('custom', c_from, c_to)
        self.assertEqual(str(df), c_from)
        self.assertEqual(str(dt), c_to)

        # Test all
        df, dt, pdf, pdt = self.Dashboard._get_period_date_range('all')
        self.assertIsNone(df)
        self.assertIsNone(dt)

    def test_03_dashboard_data_structure(self):
        """Kiểm tra dữ liệu trả về từ get_dashboard_data với đầy đủ 6 KPIs và các charts"""
        data = self.Dashboard.get_dashboard_data({'period': 'all'})

        # Check top-level keys
        self.assertIn('period_label', data)
        self.assertIn('kpis', data)
        self.assertIn('revenue_trend', data)
        self.assertIn('pipeline_funnel', data)
        self.assertIn('top_salespersons', data)
        self.assertIn('source_breakdown', data)
        self.assertIn('recent_orders', data)
        self.assertIn('recent_deals', data)

        # Check 6 KPI cards
        kpis = data['kpis']
        self.assertEqual(len(kpis), 6, "Dashboard bắt buộc phải có đủ 6 KPI Cards")
        kpi_ids = [k['id'] for k in kpis]
        expected_ids = ['kpi_revenue', 'kpi_pipeline', 'kpi_won', 'kpi_lost', 'kpi_avg_deal', 'kpi_conversion']
        for exp_id in expected_ids:
            self.assertIn(exp_id, kpi_ids, f"KPI {exp_id} phải tồn tại")

        # Check Revenue Trend (6 months)
        trend = data['revenue_trend']
        self.assertEqual(len(trend), 6, "Revenue trend phải có đủ 6 tháng")
        for item in trend:
            self.assertIn('label', item)
            self.assertIn('revenue', item)
            self.assertIn('won_revenue', item)

        # Check Funnel
        funnel = data['pipeline_funnel']
        self.assertTrue(len(funnel) >= 1, "Pipeline funnel phải có ít nhất 1 Stage")
        for stg in funnel:
            self.assertIn('stage_name', stg)
            self.assertIn('count', stg)
            self.assertIn('revenue', stg)

        # Check Top Salespersons
        top_sp = data['top_salespersons']
        self.assertTrue(len(top_sp) >= 1, "Phải có ít nhất 1 nhân viên kinh doanh có doanh số/deal")

        # Check Source breakdown
        src_breakdown = data['source_breakdown']
        self.assertTrue(len(src_breakdown) >= 1, "Phải có phân bổ theo nguồn")

    def test_04_filtered_dashboard_data(self):
        """Kiểm tra gọi get_dashboard_data với các bộ lọc team_id, source_id, user_id"""
        filters = {
            'period': 'all',
            'team_id': str(self.team.id),
            'source_id': str(self.source.id),
            'user_id': str(self.env.user.id),
        }
        data = self.Dashboard.get_dashboard_data(filters)
        self.assertIsNotNone(data)
        self.assertTrue(len(data['kpis']) == 6)

    def test_05_drilldown_domains_validity(self):
        """Yêu cầu nâng cao: Kiểm tra tính hợp lệ của tất cả drill-down domain trả về"""
        data = self.Dashboard.get_dashboard_data({'period': 'all'})

        # Test drill-down từ KPI cards
        for kpi in data['kpis']:
            drill_model = kpi.get('drill_model')
            drill_domain = kpi.get('drill_domain')
            self.assertIn(drill_model, ['sale.order', 'crm.lead'])
            self.assertIsInstance(drill_domain, list)
            # Thực thi search_count để đảm bảo domain ORM 100% hợp lệ
            count = self.env[drill_model].with_context(active_test=False).search_count(drill_domain)
            self.assertGreaterEqual(count, 0)

        # Test drill-down từ Funnel Stages
        for stage in data['pipeline_funnel']:
            drill_model = stage.get('drill_model')
            drill_domain = stage.get('drill_domain')
            self.assertEqual(drill_model, 'crm.lead')
            count = self.env[drill_model].search_count(drill_domain)
            self.assertGreaterEqual(count, 0)

        # Test drill-down từ Top Salespersons
        for sp in data['top_salespersons']:
            drill_model = sp.get('drill_model')
            drill_domain = sp.get('drill_domain')
            self.assertEqual(drill_model, 'sale.order')
            count = self.env[drill_model].search_count(drill_domain)
            self.assertGreaterEqual(count, 0)

        # Test drill-down từ Source breakdown
        for src in data['source_breakdown']:
            drill_model = src.get('drill_model')
            drill_domain = src.get('drill_domain')
            self.assertEqual(drill_model, 'crm.lead')
            count = self.env[drill_model].with_context(active_test=False).search_count(drill_domain)
            self.assertGreaterEqual(count, 0)

# -*- coding: utf-8 -*-
from odoo.tests.common import TransactionCase, tagged


@tagged('post_install', '-at_install', 'sgt_event_dashboard')
class TestEventPerformanceDashboard(TransactionCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.Event = cls.env['sgt.event']
        cls.Lead = cls.env['crm.lead']
        cls.Partner = cls.env['res.partner']
        cls.Country = cls.env['res.country']
        cls.Dashboard = cls.env['event.performance.dashboard']

        cls.vn = cls.env.ref('base.vn', raise_if_not_found=False) or cls.Country.search([], limit=1)

        # Tạo đối tác test
        cls.partner = cls.Partner.create({
            'name': 'Tokyo Trading Co',
            'email': 'tokyo_test@example.com',
            'country_id': cls.vn.id if cls.vn else False,
        })

        # Tạo sự kiện mẫu
        cls.test_event = cls.Event.create({
            'name': 'Test International Tech Expo 2026',
            'code': 'TITEXPO-26',
            'date_start': '2026-05-10',
            'date_end': '2026-05-12',
            'location': 'SECC TP.HCM',
            'country_id': cls.vn.id if cls.vn else False,
            'budget': 120000000.0,
            'cost': 100000000.0,
            'state': 'done',
        })

        cls.won_stage = cls.env['crm.stage'].search([('is_won', '=', True)], limit=1)
        cls.new_stage = cls.env['crm.stage'].search([('is_won', '=', False)], order='sequence asc', limit=1)

        # Tạo 3 leads thuộc sự kiện
        cls.lead_won = cls.Lead.create({
            'name': 'Deal Won from Event',
            'partner_id': cls.partner.id,
            'sgt_event_id': cls.test_event.id,
            'expected_revenue': 250000000.0,
            'probability': 100,
            'stage_id': cls.won_stage.id if cls.won_stage else False,
            'country_id': cls.vn.id if cls.vn else False,
        })

        cls.lead_open = cls.Lead.create({
            'name': 'Deal Open from Event',
            'partner_id': cls.partner.id,
            'sgt_event_id': cls.test_event.id,
            'expected_revenue': 60000000.0,
            'probability': 50,
            'stage_id': cls.new_stage.id if cls.new_stage else False,
            'country_id': cls.vn.id if cls.vn else False,
        })

        cls.lead_lost = cls.Lead.create({
            'name': 'Deal Lost from Event',
            'partner_id': cls.partner.id,
            'sgt_event_id': cls.test_event.id,
            'expected_revenue': 40000000.0,
            'active': False,
            'country_id': cls.vn.id if cls.vn else False,
        })

    def test_01_event_creation_and_computed_metrics(self):
        """Kiểm tra tính toán các chỉ số kinh doanh và ROI trên model sgt.event"""
        evt = self.test_event
        evt._compute_metrics()

        self.assertEqual(evt.lead_count, 3, "Phải có đúng 3 leads gắn vào event")
        self.assertEqual(evt.won_count, 1, "Phải có 1 deal won")
        self.assertEqual(evt.won_revenue, 250000000.0, "Doanh thu won phải là 250 triệu")
        self.assertEqual(evt.net_profit, 150000000.0, "Lợi nhuận ròng = 250tr - 100tr = 150 triệu")
        self.assertEqual(evt.roi, 150.0, "ROI = (250tr - 100tr) / 100tr * 100 = 150%")
        self.assertAlmostEqual(evt.conversion_rate, 33.3, places=1)

    def test_02_crm_lead_sync_event(self):
        """Kiểm tra việc đồng bộ trường sgt_event_id với text char sgt_event"""
        lead = self.lead_won
        self.assertEqual(lead.sgt_event_id.id, self.test_event.id)
        self.assertEqual(lead.sgt_event, self.test_event.name)
        self.assertEqual(lead.x_event, self.test_event.name)

    def test_03_dashboard_filter_options(self):
        """Kiểm tra API get_filter_options trả về đầy đủ các danh mục bộ lọc"""
        options = self.Dashboard.get_filter_options()
        self.assertIn('events', options)
        self.assertIn('salespersons', options)
        self.assertIn('countries', options)
        self.assertIn('current_user', options)

        self.assertTrue(len(options['events']) >= 1, "Phải có ít nhất 1 sự kiện")
        self.assertTrue(len(options['countries']) >= 1, "Phải có danh mục quốc gia")

    def test_04_dashboard_data_aggregation(self):
        """Kiểm tra tổng hợp dữ liệu KPI và biểu đồ khi xem toàn bộ sự kiện"""
        data = self.Dashboard.get_dashboard_data({'event_id': 'all', 'period': 'all'})

        # Kiểm tra 8 KPI cards
        self.assertEqual(len(data['kpis']), 8, "Phải có đủ 8 KPI Cards")
        kpi_ids = [k['id'] for k in data['kpis']]
        expected_ids = ['kpi_leads', 'kpi_pipeline', 'kpi_won', 'kpi_conversion', 'kpi_cost', 'kpi_net_profit', 'kpi_roi', 'kpi_cpa']
        for exp_id in expected_ids:
            self.assertIn(exp_id, kpi_ids)

        # Kiểm tra bảng so sánh các sự kiện
        self.assertTrue(len(data['event_comparison']) >= 1)
        for comp in data['event_comparison']:
            self.assertIn('name', comp)
            self.assertIn('cost', comp)
            self.assertIn('won_revenue', comp)
            self.assertIn('roi', comp)

        # Kiểm tra biểu đồ so sánh
        chart = data['comparison_chart']
        self.assertTrue(len(chart['labels']) >= 1)
        self.assertEqual(len(chart['labels']), len(chart['revenues']))
        self.assertEqual(len(chart['labels']), len(chart['costs']))
        self.assertEqual(len(chart['labels']), len(chart['rois']))

        # Kiểm tra phân bổ quốc gia
        self.assertTrue(len(data['country_breakdown']) >= 1)

    def test_05_single_event_filter_and_drilldown(self):
        """Kiểm tra lọc theo 1 sự kiện cụ thể và tính hợp lệ của toàn bộ drill-down domain"""
        filters = {
            'event_id': str(self.test_event.id),
            'period': 'all',
        }
        data = self.Dashboard.get_dashboard_data(filters)
        self.assertTrue(data['is_single_event'])
        self.assertEqual(data['event_title'], self.test_event.name)

        # Kiểm tra tính hợp lệ của các drill-down domain
        for kpi in data['kpis']:
            model = kpi.get('drill_model')
            domain = kpi.get('drill_domain')
            self.assertIn(model, ['crm.lead', 'sgt.event'])
            self.assertIsInstance(domain, list)
            # Thực thi search_count để xác thực cú pháp domain ORM 100% hợp lệ
            count = self.env[model].with_context(active_test=False).search_count(domain)
            self.assertGreaterEqual(count, 0)

        # Kiểm tra drill-down quốc gia
        for c in data['country_breakdown']:
            model = c.get('drill_model')
            domain = c.get('drill_domain')
            count = self.env[model].with_context(active_test=False).search_count(domain)
            self.assertGreaterEqual(count, 0)

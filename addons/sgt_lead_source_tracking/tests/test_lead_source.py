# -*- coding: utf-8 -*-
from odoo.tests.common import TransactionCase
from odoo.exceptions import AccessError, UserError


class TestLeadSourceTracking(TransactionCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()

        cls.env = cls.env(context=dict(
            cls.env.context,
            tracking_disable=True,
            no_hubspot_deal_sync=True,
            no_hubspot_sync=True,
            skip_deal_sync=True,
            mail_create_nolog=True,
            mail_notrack=True
        ))
        cls.Stage = cls.env['crm.stage']
        cls.Lead = cls.env['crm.lead']
        cls.Source = cls.env['sgt.lead.source']
        cls.Campaign = cls.env['utm.campaign']
        cls.Goal = cls.env['sgt.campaign.goal']
        cls.Alert = cls.env['sgt.lead.source.alert']
        cls.Analysis = cls.env['sgt.lead.source.analysis']

        # Ensure won stage
        cls.stage_won = cls.Stage.search([('is_won', '=', True)], limit=1)
        if not cls.stage_won:
            cls.stage_won = cls.Stage.create({'name': 'Won Test', 'is_won': True, 'sequence': 100})

        # Ensure new/open stage
        cls.stage_new = cls.Stage.search([('is_won', '=', False)], order='sequence asc', limit=1)
        if not cls.stage_new:
            cls.stage_new = cls.Stage.create({'name': 'New Test', 'is_won': False, 'sequence': 1})

        # Users
        cls.user_salesman = cls.env['res.users'].create({
            'name': 'Test Salesman User',
            'login': 'test_salesman_user@saigontrade.demo',
            'email': 'test_salesman_user@saigontrade.demo',
            'group_ids': [(6, 0, [
                cls.env.ref('base.group_user').id,
                cls.env.ref('sales_team.group_sale_salesman').id,
                cls.env.ref('sgt_lead_source_tracking.group_lead_source_user').id
            ])]
        })

        cls.user_manager = cls.env['res.users'].create({
            'name': 'Test Sales Manager User',
            'login': 'test_sales_manager@saigontrade.demo',
            'email': 'test_sales_manager@saigontrade.demo',
            'group_ids': [(6, 0, [
                cls.env.ref('base.group_user').id,
                cls.env.ref('sales_team.group_sale_manager').id,
                cls.env.ref('sgt_lead_source_tracking.group_lead_source_manager').id
            ])]
        })

        # Master Sources
        cls.source_fb = cls.Source.search([('name', '=ilike', 'Facebook')], limit=1)
        if not cls.source_fb:
            cls.source_fb = cls.Source.create({
                'name': 'Facebook',
                'code': 'FB',
                'description': 'Facebook Lead Source'
            })

        cls.source_web = cls.Source.search([('name', '=ilike', 'Website')], limit=1)
        if not cls.source_web:
            cls.source_web = cls.Source.create({
                'name': 'Website',
                'code': 'WEB',
                'description': 'Website Lead Source'
            })

    # ==============================================================
    # 1. BASIC & FINANCIAL TESTS (Tests 1 - 15)
    # ==============================================================
    def test_01_create_lead_with_source_facebook(self):
        """Test 1: Tạo Lead với Source Facebook."""
        lead = self.Lead.create({
            'name': 'Test Lead Source FB',
            'lead_source_id': self.source_fb.id,
            'user_id': self.user_salesman.id,
        })
        self.assertEqual(lead.lead_source_id.id, self.source_fb.id)
        self.assertEqual(lead.source_name, 'Facebook')
        self.assertTrue(lead.source_id, "Standard source_id should be synced")
        self.assertEqual(lead.source_id.name, 'Facebook')

    def test_02_create_campaign_and_input_cost(self):
        """Test 2: Tạo Campaign và nhập Campaign Cost."""
        campaign = self.Campaign.create({
            'name': 'Test FB Ads Campaign',
            'source_id': self.source_fb.id,
            'campaign_cost': 50000000.0,
            'event': 'FB October Launch',
        })
        self.assertEqual(campaign.campaign_cost, 50000000.0)
        self.assertEqual(campaign.source_id.id, self.source_fb.id)
        self.assertEqual(campaign.event, 'FB October Launch')

    def test_03_calculate_total_leads(self):
        """Test 3: Tính Total Leads."""
        campaign = self.Campaign.create({
            'name': 'Test Total Leads Campaign',
            'source_id': self.source_fb.id,
            'campaign_cost': 10000000.0,
        })
        for i in range(3):
            self.Lead.create({
                'name': f'Lead Test #{i+1}',
                'campaign_id': campaign.id,
                'lead_source_id': self.source_fb.id,
                'stage_id': self.stage_new.id,
            })
        campaign._compute_campaign_metrics()
        self.assertEqual(campaign.lead_count, 3)

    def test_04_calculate_won_deals(self):
        """Test 4: Tính Won Deals."""
        campaign = self.Campaign.create({
            'name': 'Test Won Deals Campaign',
            'source_id': self.source_fb.id,
            'campaign_cost': 10000000.0,
        })
        # 2 open, 2 won
        for i in range(2):
            self.Lead.create({
                'name': f'Lead Open #{i+1}',
                'campaign_id': campaign.id,
                'lead_source_id': self.source_fb.id,
                'stage_id': self.stage_new.id,
            })
        for i in range(2):
            self.Lead.create({
                'name': f'Lead Won #{i+1}',
                'campaign_id': campaign.id,
                'lead_source_id': self.source_fb.id,
                'stage_id': self.stage_won.id,
                'probability': 100.0,
                'expected_revenue': 50000000.0,
            })
        campaign._compute_campaign_metrics()
        self.assertEqual(campaign.lead_count, 4)
        self.assertEqual(campaign.won_count, 2)

    def test_05_calculate_conversion_rate(self):
        """Test 5: Tính Conversion Rate = Won Deals / Total Leads * 100."""
        campaign = self.Campaign.create({
            'name': 'Test Conv Rate Campaign',
            'source_id': self.source_fb.id,
            'campaign_cost': 10000000.0,
        })
        # 1 won out of 4 leads = 25%
        for i in range(3):
            self.Lead.create({
                'name': f'Lead Open #{i+1}',
                'campaign_id': campaign.id,
                'lead_source_id': self.source_fb.id,
                'stage_id': self.stage_new.id,
            })
        self.Lead.create({
            'name': 'Lead Won Single',
            'campaign_id': campaign.id,
            'lead_source_id': self.source_fb.id,
            'stage_id': self.stage_won.id,
            'probability': 100.0,
        })
        campaign._compute_campaign_metrics()
        self.assertEqual(campaign.conversion_rate, 25.0)

    def test_06_calculate_revenue(self):
        """Test 6: Tính Revenue từ các Deal Won."""
        campaign = self.Campaign.create({
            'name': 'Test Revenue Campaign',
            'source_id': self.source_fb.id,
            'campaign_cost': 10000000.0,
        })
        self.Lead.create({
            'name': 'Lead Won 1',
            'campaign_id': campaign.id,
            'lead_source_id': self.source_fb.id,
            'stage_id': self.stage_won.id,
            'probability': 100.0,
            'expected_revenue': 120000000.0,
        })
        self.Lead.create({
            'name': 'Lead Won 2',
            'campaign_id': campaign.id,
            'lead_source_id': self.source_fb.id,
            'stage_id': self.stage_won.id,
            'probability': 100.0,
            'expected_revenue': 180000000.0,
        })
        campaign._compute_campaign_metrics()
        self.assertEqual(campaign.total_revenue, 300000000.0)

    def test_07_calculate_cac(self):
        """Test 7: Tính CAC = Campaign Cost / Won Customers."""
        campaign = self.Campaign.create({
            'name': 'Test CAC Campaign',
            'source_id': self.source_fb.id,
            'campaign_cost': 50000000.0,
        })
        for i in range(15):
            self.Lead.create({
                'name': f'CAC Won #{i+1}',
                'campaign_id': campaign.id,
                'lead_source_id': self.source_fb.id,
                'stage_id': self.stage_won.id,
                'probability': 100.0,
                'expected_revenue': 20000000.0,
            })
        campaign._compute_campaign_metrics()
        self.assertAlmostEqual(campaign.cac, 3333333.33, delta=1.0)

    def test_08_calculate_roi(self):
        """Test 8: Tính ROI = (Revenue - Cost) / Cost * 100."""
        campaign = self.Campaign.create({
            'name': 'Test ROI Campaign',
            'source_id': self.source_fb.id,
            'campaign_cost': 50000000.0,
        })
        self.Lead.create({
            'name': 'ROI Won 1',
            'campaign_id': campaign.id,
            'lead_source_id': self.source_fb.id,
            'stage_id': self.stage_won.id,
            'probability': 100.0,
            'expected_revenue': 300000000.0,
        })
        campaign._compute_campaign_metrics()
        self.assertEqual(campaign.roi, 500.0)

    def test_09_campaign_cost_zero_no_error(self):
        """Test 9: Campaign Cost = 0 không được lỗi chia cho 0."""
        campaign = self.Campaign.create({
            'name': 'Test Zero Cost Campaign',
            'source_id': self.source_fb.id,
            'campaign_cost': 0.0,
        })
        self.Lead.create({
            'name': 'Zero Cost Lead Won',
            'campaign_id': campaign.id,
            'lead_source_id': self.source_fb.id,
            'stage_id': self.stage_won.id,
            'probability': 100.0,
            'expected_revenue': 10000000.0,
        })
        campaign._compute_campaign_metrics()
        self.assertEqual(campaign.roi, 0.0, "ROI must be 0 when cost is 0 without error")
        self.assertEqual(campaign.cac, 0.0, "CAC must be 0 when cost is 0")

    def test_10_won_zero_no_error(self):
        """Test 10: Won = 0 không được lỗi chia cho 0."""
        campaign = self.Campaign.create({
            'name': 'Test Zero Won Campaign',
            'source_id': self.source_fb.id,
            'campaign_cost': 20000000.0,
        })
        self.Lead.create({
            'name': 'Zero Won Lead Open',
            'campaign_id': campaign.id,
            'lead_source_id': self.source_fb.id,
            'stage_id': self.stage_new.id,
            'probability': 0.0,
        })
        campaign._compute_campaign_metrics()
        self.assertEqual(campaign.won_count, 0)
        self.assertEqual(campaign.cac, 0.0, "CAC must be 0 when won is 0 without ZeroDivisionError")

    def test_11_filter_by_date_works(self):
        """Test 11: Filter theo Date hoạt động."""
        data = self.Source.get_dashboard_data({
            'date_from': '2026-01-01',
            'date_to': '2026-12-31',
        })
        self.assertIn('kpi', data)
        self.assertIn('charts', data)
        self.assertIsInstance(data['kpi']['total_leads'], int)

    def test_12_filter_by_salesperson_works(self):
        """Test 12: Filter theo Salesperson hoạt động."""
        data = self.Source.get_dashboard_data({
            'user_id': str(self.user_salesman.id)
        })
        self.assertIn('kpi', data)
        self.assertIn('charts', data)

    def test_13_filter_by_source_works(self):
        """Test 13: Filter theo Source hoạt động."""
        data = self.Source.get_dashboard_data({
            'source_id': str(self.source_fb.id)
        })
        self.assertIn('kpi', data)
        self.assertIn('charts', data)

    def test_14_do_not_double_count_campaign_cost(self):
        """Test 14: Không cộng Campaign Cost nhiều lần khi nhiều lead cùng Campaign."""
        campaign = self.Campaign.create({
            'name': 'Single Cost 10 Leads Campaign',
            'source_id': self.source_fb.id,
            'campaign_cost': 50000000.0,
        })
        for i in range(10):
            self.Lead.create({
                'name': f'Multi Lead #{i+1}',
                'campaign_id': campaign.id,
                'lead_source_id': self.source_fb.id,
                'stage_id': self.stage_new.id,
            })
        data = self.Source.get_dashboard_data({
            'campaign_id': str(campaign.id)
        })
        self.assertEqual(data['kpi']['total_cost'], 50000000.0)

    def test_15_check_sales_user_vs_manager_permissions(self):
        """Test 15: Kiểm tra quyền Sales User / Manager."""
        source_manager = self.source_fb.with_user(self.user_manager)
        source_manager.write({'description': 'Updated by manager'})
        self.assertEqual(self.source_fb.description, 'Updated by manager')

        with self.assertRaises(AccessError):
            self.Source.with_user(self.user_salesman).create({
                'name': 'Unauthorized Source by User'
            })

    # ==============================================================
    # 2. ADVANCED FEATURES TESTS (Tests 16 - 25)
    # ==============================================================
    def test_16_budget_management_and_usage(self):
        """Test 16: Quản lý Budget và tính Budget Usage (%) & Remaining Budget (Section 18)."""
        campaign = self.Campaign.create({
            'name': 'Budget Test Campaign',
            'source_id': self.source_fb.id,
            'budget': 100000000.0,
            'campaign_cost': 85000000.0,
        })
        campaign._compute_budget_metrics()
        self.assertEqual(campaign.remaining_budget, 15000000.0)
        self.assertEqual(campaign.budget_usage, 85.0)
        self.assertEqual(campaign.budget_status, 'near', "Usage >= 80% should flag 'near'")

        # Over budget test
        campaign.write({'campaign_cost': 120000000.0})
        campaign._compute_budget_metrics()
        self.assertEqual(campaign.remaining_budget, -20000000.0)
        self.assertEqual(campaign.budget_status, 'over', "Actual Cost > Budget should flag 'over'")

        # Budget = 0 edge case
        campaign.write({'budget': 0.0, 'campaign_cost': 50000000.0})
        campaign._compute_budget_metrics()
        self.assertEqual(campaign.budget_usage, 0.0, "Zero budget must yield 0% usage safely")

    def test_17_campaign_goals_and_achievements(self):
        """Test 17: Thiết lập Target Goals và tính Achievement % (Section 17)."""
        campaign = self.Campaign.create({
            'name': 'Target Goals Campaign',
            'source_id': self.source_web.id,
            'budget': 100000000.0,
            'campaign_cost': 50000000.0,
            'target_leads': 100,
            'target_won': 20,
            'target_revenue': 200000000.0,
            'target_roi': 300.0,
        })
        # Create 120 leads (120%), 24 won (120%), 300M rev (150%)
        for i in range(96):
            self.Lead.create({
                'name': f'Goal Lead #{i+1}',
                'campaign_id': campaign.id,
                'lead_source_id': self.source_web.id,
                'stage_id': self.stage_new.id,
            })
        for i in range(24):
            self.Lead.create({
                'name': f'Goal Won #{i+1}',
                'campaign_id': campaign.id,
                'lead_source_id': self.source_web.id,
                'stage_id': self.stage_won.id,
                'probability': 100.0,
                'expected_revenue': 12500000.0,
            })
        campaign._compute_campaign_metrics()
        self.assertEqual(campaign.lead_count, 120)
        self.assertEqual(campaign.won_count, 24)
        self.assertEqual(campaign.total_revenue, 300000000.0)
        self.assertEqual(campaign.lead_achievement, 120.0)
        self.assertEqual(campaign.won_achievement, 120.0)
        self.assertEqual(campaign.revenue_achievement, 150.0)

    def test_18_source_performance_score_and_rating(self):
        """Test 18: Tính Performance Score (0-100) và xếp loại (Section 10)."""
        # Excellent case: 25% conv, 600M rev, 500% ROI, 2M CAC
        score_exc, rating_exc, _ = self.Analysis.calculate_performance_score(
            conv_rate=25.0, revenue=600000000.0, roi=500.0, cac=2000000.0, won_deals=20
        )
        self.assertGreaterEqual(score_exc, 80.0)
        self.assertEqual(rating_exc, 'excellent')

        # Poor case: 2% conv, 10M rev, -50% ROI, 15M CAC
        score_poor, rating_poor, _ = self.Analysis.calculate_performance_score(
            conv_rate=2.0, revenue=10000000.0, roi=-50.0, cac=15000000.0, won_deals=1
        )
        self.assertLess(score_poor, 40.0)
        self.assertEqual(rating_poor, 'poor')

    def test_19_source_ranking_engine(self):
        """Test 19: Bảng xếp hạng Source theo nhiều chiều (Section 11)."""
        sources = [
            {'name': 'TikTok', 'revenue': 100000000.0, 'performance_score': 45.0, 'cac': 5000000.0},
            {'name': 'Website', 'revenue': 800000000.0, 'performance_score': 92.0, 'cac': 1000000.0},
            {'name': 'Facebook', 'revenue': 400000000.0, 'performance_score': 75.0, 'cac': 3000000.0},
        ]
        # Rank by score
        ranked_score = self.Analysis.compute_source_ranking(sources, order_by='performance_score')
        self.assertEqual(ranked_score[0]['name'], 'Website')
        self.assertEqual(ranked_score[0]['rank'], 1)
        self.assertEqual(ranked_score[1]['name'], 'Facebook')
        self.assertEqual(ranked_score[2]['name'], 'TikTok')

        # Rank by lowest CAC
        ranked_cac = self.Analysis.compute_source_ranking(sources, order_by='cac')
        self.assertEqual(ranked_cac[0]['name'], 'Website')
        self.assertEqual(ranked_cac[1]['name'], 'Facebook')
        self.assertEqual(ranked_cac[2]['name'], 'TikTok')

    def test_20_recommendation_engine(self):
        """Test 20: Hệ thống gợi ý chiến lược dựa trên dữ liệu (Section 12)."""
        sources = [
            {'name': 'Website', 'conversion_rate': 22.0, 'roi': 450.0, 'total_leads': 80, 'revenue': 500000000.0, 'performance_score': 90.0},
            {'name': 'TikTok', 'conversion_rate': 5.0, 'roi': 20.0, 'total_leads': 50, 'revenue': 80000000.0, 'performance_score': 40.0},
        ]
        campaigns = [
            {'name': 'TikTok Viral Fall', 'source_name': 'TikTok', 'cost': 50000000.0, 'roi': -30.0, 'budget_usage': 120.0}
        ]
        mom = {'cac': {'change_pct': 25.0}}

        recs = self.Analysis.generate_recommendations(sources, campaigns, mom)
        rec_types = [r['type'] for r in recs]
        self.assertIn('high_roi', rec_types, "Website high ROI should trigger high_roi recommendation")
        self.assertIn('low_conversion', rec_types, "TikTok low conversion should trigger low_conversion warning")
        self.assertIn('negative_roi', rec_types, "Campaign with negative ROI should trigger negative_roi warning")
        self.assertIn('budget_exceeded', rec_types, "Campaign budget usage > 100% should trigger budget_exceeded")
        self.assertIn('cac_surge', rec_types, "MoM CAC increase > 20% should trigger cac_surge warning")

    def test_21_month_to_month_comparison(self):
        """Test 21: So sánh hiệu suất MoM (Section 13)."""
        mom = self.Analysis.compute_month_to_month_comparison(self.env)
        self.assertIn('period_current', mom)
        self.assertIn('period_previous', mom)
        self.assertIn('leads', mom)
        self.assertIn('revenue', mom)
        self.assertIn('cac', mom)
        self.assertIn('trend', mom['leads'])
        self.assertIsInstance(mom['leads']['change_pct'], float)

    def test_22_lead_funnel_generation(self):
        """Test 22: Phân tích phễu chuyển đổi 4 tầng (Section 15)."""
        funnel = self.Analysis.compute_lead_funnel(self.env)
        self.assertEqual(len(funnel), 4)
        stages = [s['stage_key'] for s in funnel]
        self.assertEqual(stages, ['total', 'qualified', 'opportunity', 'won'])
        for s in funnel:
            self.assertIn('count', s)
            self.assertIn('conversion_overall', s)
            self.assertIn('drop_rate', s)

    def test_23_automated_alerts_evaluation_and_deduplication(self):
        """Test 23: Tự động đánh giá và cảnh báo không trùng lặp (Section 16)."""
        # Create campaign exceeding budget
        camp_over = self.Campaign.create({
            'name': 'Over Budget Test Camp',
            'source_id': self.source_fb.id,
            'budget': 50000000.0,
            'campaign_cost': 65000000.0,
        })
        self.Alert.cron_evaluate_alerts()

        alerts = self.Alert.search([('campaign_id', '=', camp_over.id), ('alert_type', '=', 'budget_exceeded'), ('is_active', '=', True)])
        self.assertTrue(alerts, "Alert should be generated for over-budget campaign")
        self.assertEqual(alerts[0].alert_type, 'budget_exceeded')

        # Run cron again to verify deduplication
        self.Alert.cron_evaluate_alerts()
        alerts_count = self.Alert.search_count([('campaign_id', '=', camp_over.id), ('alert_type', '=', 'budget_exceeded'), ('is_active', '=', True)])
        self.assertEqual(alerts_count, 1, "Alert must not duplicate for the same condition")

    def test_24_drilldown_tree_generation(self):
        """Test 24: Cấu trúc Drill-down Source -> Campaign -> Team -> Salesperson -> Leads (Section 14)."""
        tree = self.Analysis.compute_drilldown_tree(self.env)
        self.assertIsInstance(tree, list)
        if tree:
            first_src = tree[0]
            self.assertIn('name', first_src)
            self.assertIn('campaigns', first_src)
            if first_src['campaigns']:
                first_camp = first_src['campaigns'][0]
                self.assertIn('teams', first_camp)

    def test_25_export_csv_data(self):
        """Test 25: Xuất báo cáo CSV an toàn không lỗi (Section 24)."""
        result = self.Source.action_export_csv_data()
        self.assertIn('filename', result)
        self.assertIn('content', result)
        self.assertTrue(result['filename'].endswith('.csv'))
        self.assertTrue(len(result['content']) > 0)

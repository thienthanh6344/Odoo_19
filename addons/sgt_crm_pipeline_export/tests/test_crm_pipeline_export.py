# -*- coding: utf-8 -*-
import io
import base64
import zipfile
from datetime import date
from odoo.tests.common import TransactionCase


class TestCrmPipelineExport(TransactionCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.Wizard = cls.env['crm.pipeline.export.wizard']
        cls.Lead = cls.env['crm.lead']
        cls.Stage = cls.env['crm.stage']

        # Đảm bảo có ít nhất 1 cơ hội mẫu
        stage_test = cls.Stage.search([('is_won', '=', False)], limit=1)
        if not stage_test:
            stage_test = cls.Stage.create({'name': 'Đang Đàm Phán Test', 'sequence': 10})

        cls.lead_test = cls.Lead.create({
            'name': 'Dự Án Phần Mềm Quản Trị ERP - TEST',
            'expected_revenue': 150000000.0,
            'probability': 80.0,
            'stage_id': stage_test.id,
        })

    def test_01_wizard_default_values(self):
        """Kiểm thử các giá trị mặc định của Wizard xuất Excel."""
        wizard = self.Wizard.create({})
        self.assertEqual(wizard.state, 'choose')
        self.assertEqual(wizard.date_range_type, 'all')
        self.assertEqual(wizard.deal_status, 'all')
        self.assertTrue(wizard.include_summary_sheet)
        self.assertTrue(wizard.include_charts)

    def test_02_onchange_date_range_types(self):
        """Kiểm thử tính năng tự động gán khoảng ngày theo loại thời gian."""
        wizard = self.Wizard.new({'date_range_type': 'this_month'})
        wizard._onchange_date_range_type()
        self.assertTrue(wizard.date_from)
        self.assertTrue(wizard.date_to)
        self.assertLessEqual(wizard.date_from, wizard.date_to)

        wizard.date_range_type = 'this_quarter'
        wizard._onchange_date_range_type()
        self.assertTrue(wizard.date_from)
        self.assertTrue(wizard.date_to)

        wizard.date_range_type = 'this_year'
        wizard._onchange_date_range_type()
        self.assertEqual(wizard.date_from.month, 1)
        self.assertEqual(wizard.date_from.day, 1)
        self.assertEqual(wizard.date_to.month, 12)
        self.assertEqual(wizard.date_to.day, 31)

        wizard.date_range_type = 'all'
        wizard._onchange_date_range_type()
        self.assertFalse(wizard.date_from)
        self.assertFalse(wizard.date_to)

    def test_03_domain_builder(self):
        """Kiểm thử bộ tạo domain truy vấn cơ hội theo các bộ lọc."""
        wizard = self.Wizard.create({
            'deal_status': 'open',
            'date_range_type': 'custom',
            'date_from': date(2026, 1, 1),
            'date_to': date(2026, 12, 31),
        })
        domain = wizard._build_domain()
        self.assertIn(('active', '=', True), domain)
        self.assertIn(('probability', '>', 0), domain)
        self.assertIn(('probability', '<', 100), domain)

        # Test won status
        wizard_won = self.Wizard.create({'deal_status': 'won'})
        domain_won = wizard_won._build_domain()
        self.assertIn('|', domain_won)

        # Test lost status
        wizard_lost = self.Wizard.create({'deal_status': 'lost'})
        domain_lost = wizard_lost._build_domain()
        self.assertIn('|', domain_lost)

    def test_04_action_export_xlsx(self):
        """Kiểm thử tạo file Excel nhị phân và chuyển state sang 'get'."""
        wizard = self.Wizard.create({
            'date_range_type': 'all',
            'deal_status': 'all',
            'include_summary_sheet': True,
            'include_charts': True,
        })
        res = wizard.action_export_xlsx()

        self.assertEqual(wizard.state, 'get')
        self.assertTrue(wizard.data_file)
        self.assertTrue(wizard.filename.endswith('.xlsx'))
        self.assertIn('SaigonTrade_Pipeline_Export_', wizard.filename)

    def test_05_xlsx_structure_and_sheets_validation(self):
        """Kiểm thử cấu trúc nội bộ của file XLSX: các sheets và drawings (charts)."""
        wizard = self.Wizard.create({
            'date_range_type': 'all',
            'deal_status': 'all',
            'include_summary_sheet': True,
            'include_charts': True,
        })
        wizard.action_export_xlsx()

        # Giải mã tệp binary XLSX
        file_bytes = base64.b64decode(wizard.data_file)
        self.assertGreater(len(file_bytes), 5000, "Tệp Excel sinh ra phải lớn hơn 5KB")

        # Kiểm tra file XLSX là file ZIP hợp lệ
        with zipfile.ZipFile(io.BytesIO(file_bytes), 'r') as z:
            namelist = z.namelist()
            # File workbook.xml chứa định nghĩa sheets
            self.assertIn('xl/workbook.xml', namelist)
            wb_xml = z.read('xl/workbook.xml').decode('utf-8')
            # Kiểm tra sự hiện diện của 2 sheet
            self.assertIn('Summary &amp; Dashboard', wb_xml)
            self.assertIn('Pipeline Details', wb_xml)
            # Kiểm tra thư mục charts/drawings được tạo
            has_charts = any('xl/charts/chart' in name for name in namelist)
            self.assertTrue(has_charts, "Biểu đồ nhúng phải được tạo trong tệp XLSX")

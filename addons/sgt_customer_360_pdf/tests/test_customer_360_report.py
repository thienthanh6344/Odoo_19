# -*- coding: utf-8 -*-
import base64
from odoo.tests.common import TransactionCase, tagged
from odoo.exceptions import AccessError
from odoo import fields
from ..models.customer_360_chart_generator import generate_revenue_trend_svg


@tagged('post_install', '-at_install')
class TestCustomer360Report(TransactionCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        # 1. Tạo Khách hàng kiểm thử
        cls.test_partner = cls.env['res.partner'].create({
            'name': 'Công Ty Cổ Phần Công Nghệ Minh Phát',
            'ref': 'SGT-MP-2026',
            'vat': '0318999888',
            'phone': '028 3822 9999',
            'mobile': '0909 888 777',
            'email': 'contact@minhphat-tech.vn',
            'website': 'https://minhphat-tech.vn',
            'street': '72 Lê Thánh Tôn, Phường Bến Nghé',
            'city': 'TP. Hồ Chí Minh',
            'function': 'Giám Đốc Công Nghệ',
        })

        # 2. Tạo Cơ hội Bán hàng CRM (Deal)
        stage_won = cls.env['crm.stage'].search([('is_won', '=', True)], limit=1)
        if not stage_won:
            stage_won = cls.env['crm.stage'].create({'name': 'Won Stage Test', 'is_won': True, 'sequence': 99})

        cls.lead_won = cls.env['crm.lead'].create({
            'name': 'Dự án Nâng cấp ERP Toàn Diện',
            'partner_id': cls.test_partner.id,
            'expected_revenue': 120000000.0,
            'probability': 100.0,
            'stage_id': stage_won.id,
        })

        # 3. Tạo Đơn hàng bán (Sale Order)
        product = cls.env['product.product'].search([('sale_ok', '=', True)], limit=1)
        if not product:
            product = cls.env['product.product'].create({
                'name': 'Dịch Vụ Tư Vấn Chuyển Đổi Số',
                'type': 'service',
                'list_price': 50000000.0,
            })

        cls.sale_order = cls.env['sale.order'].create({
            'partner_id': cls.test_partner.id,
            'date_order': fields.Datetime.now(),
            'order_line': [(0, 0, {
                'product_id': product.id,
                'product_uom_qty': 2,
                'price_unit': 50000000.0,
            })],
        })
        cls.sale_order.action_confirm()

        # 4. Tạo Hoạt động chăm sóc (Activity)
        cls.activity = cls.test_partner.activity_schedule(
            'mail.mail_activity_data_todo',
            summary='Họp đánh giá tiến độ quý 4',
            date_deadline=fields.Date.today()
        )

        # 5. Tạo Người dùng kiểm thử có quyền và không có quyền
        cls.group_user = cls.env.ref('sgt_customer_360_pdf.group_customer_360_user')
        cls.user_restricted = cls.env['res.users'].create({
            'name': 'Restricted Test User',
            'login': 'restricted_user_test',
            'email': 'restricted@saigontrade.vn',
            'group_ids': [(6, 0, [cls.env.ref('base.group_user').id])],
        })

        cls.user_authorized = cls.env['res.users'].create({
            'name': 'Authorized Test User',
            'login': 'authorized_user_test',
            'email': 'authorized@saigontrade.vn',
            'group_ids': [(6, 0, [cls.env.ref('base.group_user').id, cls.group_user.id])],
        })

    def test_01_customer_360_data_aggregation(self):
        """Kiểm tra phương thức gom dữ liệu đa nguồn get_customer_360_data()"""
        data = self.test_partner.get_customer_360_data()
        self.assertIsInstance(data, dict, "Dữ liệu trả về phải là một dict")
        
        # Kiểm tra các khóa chính bắt buộc
        expected_keys = ['profile', 'kpis', 'revenue_trend_svg', 'deals', 'orders', 'invoices', 'activities', 'saigon_trade_logo', 'report_date']
        for k in expected_keys:
            self.assertIn(k, data, f"Thiếu khóa dữ liệu {k}")

        # Kiểm tra Profile
        self.assertEqual(data['profile']['name'], 'Công Ty Cổ Phần Công Nghệ Minh Phát')
        self.assertEqual(data['profile']['ref'], 'SGT-MP-2026')
        self.assertEqual(data['profile']['vat'], '0318999888')

        # Kiểm tra KPIs
        self.assertGreaterEqual(data['kpis']['total_deals'], 1, "Số lượng deal phải >= 1")
        self.assertEqual(data['kpis']['won_deals'], 1, "Số lượng deal won phải là 1")
        self.assertIn('100', data['kpis']['win_rate'], "Tỷ lệ thắng deal phải là 100%")
        self.assertGreaterEqual(data['kpis']['total_orders'], 1, "Số lượng đơn hàng phải >= 1")

        # Kiểm tra danh sách Deals và Orders
        self.assertGreaterEqual(len(data['deals']), 1)
        self.assertEqual(data['deals'][0]['name'], 'Dự án Nâng cấp ERP Toàn Diện')
        self.assertGreaterEqual(len(data['orders']), 1)
        self.assertEqual(data['orders'][0]['name'], self.sale_order.name)

    def test_02_svg_chart_generation(self):
        """Kiểm tra hàm sinh biểu đồ Vector SVG Base64 (Yêu cầu nâng cao)"""
        sample_monthly = [
            {'month_label': 'T01/26', 'amount': 15000000.0},
            {'month_label': 'T02/26', 'amount': 45000000.0},
            {'month_label': 'T03/26', 'amount': 80000000.0},
        ]
        svg_uri = generate_revenue_trend_svg(sample_monthly)
        self.assertTrue(svg_uri.startswith('data:image/svg+xml;base64,'), "URI phải bắt đầu bằng data:image/svg+xml;base64,")
        
        # Giải mã Base64 và kiểm tra cấu trúc SVG
        b64_content = svg_uri.replace('data:image/svg+xml;base64,', '')
        decoded_svg = base64.b64decode(b64_content).decode('utf-8')
        self.assertIn('<svg', decoded_svg)
        self.assertIn('</svg>', decoded_svg)
        self.assertIn('T01/26', decoded_svg)
        self.assertIn('polyline', decoded_svg, "Phải có đường polyline xu hướng")

    def test_03_formatting_helpers(self):
        """Kiểm tra các hàm tiện ích định dạng VNĐ và ngày tháng"""
        formatted_vnd = self.test_partner._format_vnd(150000000.0)
        self.assertIn('150.000.000', formatted_vnd)
        self.assertTrue(formatted_vnd.endswith('₫'))

        formatted_date = self.test_partner._format_date_vn('2026-11-25')
        self.assertEqual(formatted_date, '25/11/2026')

    def test_04_security_access_control(self):
        """Kiểm tra phân quyền: User không có group Customer 360 User bị từ chối truy cập"""
        # User không có quyền gọi action_print_customer_360 -> raise AccessError
        with self.assertRaises(AccessError):
            self.test_partner.with_user(self.user_restricted).action_print_customer_360()

        # User có quyền gọi action_print_customer_360 -> thành công trả về report action
        action = self.test_partner.with_user(self.user_authorized).action_print_customer_360()
        self.assertEqual(action.get('type'), 'ir.actions.report')
        self.assertEqual(action.get('report_name'), 'sgt_customer_360_pdf.report_customer_360_template')

    def test_05_pdf_report_rendering(self):
        """Kiểm tra render QWeb PDF Report qua Wkhtmltopdf sinh file nhị phân hợp lệ"""
        report_action = self.env.ref('sgt_customer_360_pdf.action_report_customer_360')
        partner_to_test = self.env['res.partner'].search([], limit=1)
        pdf_content, content_type = report_action._render_qweb_pdf(
            'sgt_customer_360_pdf.report_customer_360_template',
            [partner_to_test.id]
        )
        self.assertEqual(content_type, 'pdf', "Loại nội dung phải là pdf")
        self.assertTrue(pdf_content.startswith(b'%PDF'), "Nội dung file phải có magic bytes %PDF")
        self.assertGreater(len(pdf_content), 10000, "Dung lượng file PDF phải lớn hơn 10KB")

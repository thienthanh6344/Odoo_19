# -*- coding: utf-8 -*-
from odoo.tests.common import TransactionCase
from odoo.addons.sgt_sales_quotation_pdf.models.vietnamese_number_to_text import amount_to_vietnamese_words


class TestSalesQuotationAdvanced(TransactionCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.Partner = cls.env['res.partner']
        cls.SaleOrder = cls.env['sale.order']
        cls.Product = cls.env['product.product']

        # Tạo đối tác mẫu
        cls.partner_vip = cls.Partner.create({
            'name': 'Đối Tác VIP Test',
            'customer_segment': 'vip',
            'email': 'vip@test.com',
            'phone': '0988776655',
        })
        cls.partner_tech = cls.Partner.create({
            'name': 'Đối Tác Tech Test',
            'customer_segment': 'tech',
            'email': 'tech@test.com',
            'phone': '0911223344',
        })
        cls.partner_std = cls.Partner.create({
            'name': 'Đối Tác Standard Test',
            'customer_segment': 'standard',
            'email': 'std@test.com',
            'phone': '0900112233',
        })

        # Tạo sản phẩm mẫu
        cls.product_test = cls.Product.create({
            'name': 'Gói Dịch Vụ Test CRM SaigonTrade',
            'list_price': 50000000.0,
            'type': 'service',
        })

    def test_01_vietnamese_number_to_text(self):
        """Kiểm thử thuật toán đọc số thành chữ tiếng Việt chuẩn kế toán."""
        self.assertEqual(amount_to_vietnamese_words(0), 'Không đồng chẵn.')
        self.assertEqual(amount_to_vietnamese_words(143000000), 'Một trăm bốn mươi ba triệu đồng chẵn.')
        self.assertEqual(amount_to_vietnamese_words(825000000), 'Tám trăm hai mươi lăm triệu đồng chẵn.')
        self.assertEqual(amount_to_vietnamese_words(220000000), 'Hai trăm hai mươi triệu đồng chẵn.')
        self.assertEqual(amount_to_vietnamese_words(1005000), 'Một triệu không trăm lẻ năm nghìn đồng chẵn.')
        self.assertEqual(amount_to_vietnamese_words(2500000000), 'Hai tỷ năm trăm triệu đồng chẵn.')

    def test_02_customer_segment_onchange_style(self):
        """Kiểm thử tự động gợi ý template style theo phân khúc khách hàng."""
        # VIP segment
        order_vip = self.SaleOrder.new({'partner_id': self.partner_vip.id})
        order_vip._onchange_partner_id_set_style()
        self.assertEqual(order_vip.quotation_template_style, 'vip')

        # Tech segment
        order_tech = self.SaleOrder.new({'partner_id': self.partner_tech.id})
        order_tech._onchange_partner_id_set_style()
        self.assertEqual(order_tech.quotation_template_style, 'tech')

        # Standard segment
        order_std = self.SaleOrder.new({'partner_id': self.partner_std.id})
        order_std._onchange_partner_id_set_style()
        self.assertEqual(order_std.quotation_template_style, 'standard')

    def test_03_order_creation_and_computed_fields(self):
        """Kiểm thử tính toán mã QR, URL xác thực và đọc số tiền trên đơn hàng."""
        order = self.SaleOrder.create({
            'partner_id': self.partner_vip.id,
            'quotation_template_style': 'vip',
            'order_line': [(0, 0, {
                'product_id': self.product_test.id,
                'name': 'Gói Dịch Vụ Test CRM SaigonTrade',
                'product_uom_qty': 2,
                'price_unit': 50000000.0,
                'tax_ids': [(5, 0, 0)],  # Không tính thuế để kiểm tra tròn 100tr
            })]
        })

        self.assertEqual(order.amount_total, 100000000.0)
        self.assertEqual(order.amount_vietnamese_words, 'Một trăm triệu đồng chẵn.')
        self.assertTrue(order.quotation_qr_url)
        self.assertIn('verify-quote', order.quotation_qr_url)
        self.assertIn(order.name, order.quotation_qr_url)
        self.assertTrue(order.quotation_qr_code)

    def test_04_format_helpers(self):
        """Kiểm thử các hàm helper format tiền tệ và ngày tháng tiếng Việt."""
        order = self.SaleOrder.create({'partner_id': self.partner_std.id})
        formatted_val = order.format_vnd(125000000.0)
        self.assertEqual(formatted_val, '125.000.000 ₫')

        formatted_date = order.format_vietnamese_date('2026-11-10')
        self.assertEqual(formatted_date, 'Ngày 10 tháng 11 năm 2026')

    def test_05_report_action_and_rendering(self):
        """Kiểm thử action report tồn tại và có thể render QWeb HTML / PDF thành công."""
        report = self.env.ref('sgt_sales_quotation_pdf.action_report_sgt_quotation_advanced')
        self.assertTrue(report)
        self.assertEqual(report.report_type, 'qweb-pdf')

        # Lấy đơn hàng thực tế trong database đã được tạo và lưu trữ
        order = self.SaleOrder.search([('name', 'in', ['S00073', 'S00074', 'S00075'])], limit=1)
        if not order:
            order = self.SaleOrder.search([], order='id desc', limit=1)
        self.assertTrue(order, "Phải có ít nhất 1 đơn hàng trong hệ thống")

        html_bytes, _ = report._render_qweb_html(report.report_name, [order.id])
        self.assertGreater(len(html_bytes), 1000, "HTML sinh ra phải có dung lượng lớn hơn 1KB")
        html_str = html_bytes.decode('utf-8')
        self.assertIn('CÔNG TY CỔ PHẦN CÔNG NGHỆ VÀ THƯƠNG MẠI SÀI GÒN', html_str)

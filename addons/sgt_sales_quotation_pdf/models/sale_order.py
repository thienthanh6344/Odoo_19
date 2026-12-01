# -*- coding: utf-8 -*-
import io
import os
import base64
import hashlib
from datetime import datetime
from odoo import models, fields, api, _
from .vietnamese_number_to_text import amount_to_vietnamese_words

try:
    import qrcode
    HAS_QRCODE = True
except ImportError:
    HAS_QRCODE = False


class SaleOrder(models.Model):
    _inherit = 'sale.order'

    quotation_template_style = fields.Selection(
        selection=[
            ('standard', 'SaigonTrade Professional Blue (Tiêu Chuẩn B2B)'),
            ('vip', 'SaigonTrade Luxury Gold (VIP / Tập Đoàn / Key Account)'),
            ('tech', 'SaigonTrade Modern Minimal Tech (Công Nghệ / Chuyển Đổi Số)'),
        ],
        string='Mẫu Thiết Kế Báo Giá',
        default='standard',
        required=True,
        tracking=True,
        help='Phong cách hiển thị và nhận diện thương hiệu trên bản PDF báo giá.'
    )

    quotation_title = fields.Char(
        string='Tiêu Đề Báo Giá',
        default='BÁO GIÁ DỊCH VỤ VÀ GIẢI PHÁP KINH DOANH',
        required=True,
        help='Tiêu đề chính in trên đầu văn bản báo giá PDF.'
    )

    quotation_subtitle = fields.Char(
        string='Mô Tả / Dự Án',
        default='Cung cấp bản quyền, triển khai hệ thống phần mềm quản trị và tối ưu hóa vận hành SaigonTrade',
        help='Dòng phụ đề giải thích gói giải pháp hoặc tên dự án.'
    )

    quotation_validity_days = fields.Integer(
        string='Thời Hạn Hiệu Lực (Ngày)',
        default=30,
        help='Số ngày báo giá có hiệu lực kể từ ngày phát hành.'
    )

    amount_vietnamese_words = fields.Char(
        string='Số Tiền Bằng Chữ (VNĐ)',
        compute='_compute_amount_vietnamese_words',
        store=True,
        help='Số tiền tổng thanh toán được diễn giải thành chữ tiếng Việt chuẩn xác cho kế toán/pháp lý.'
    )

    quotation_qr_code = fields.Binary(
        string='Mã QR Xác Thực (PNG)',
        compute='_compute_quotation_qr_code',
        store=True,
        help='Ảnh mã QR quét để tra cứu báo giá và xác thực chữ ký điện tử SaigonTrade.'
    )

    quotation_qr_url = fields.Char(
        string='Đường Dẫn Xác Thực Báo Giá',
        compute='_compute_quotation_qr_code',
        store=True,
        help='URL được nhúng trong mã QR.'
    )

    quotation_payment_terms_desc = fields.Text(
        string='Tiến Độ & Phương Thức Thanh Toán',
        default=(
            "1. Đợt 1 (Tạm ứng): 50% tổng giá trị ngay sau khi hai bên ký kết hợp đồng thương mại.\n"
            "2. Đợt 2 (Nghiệm thu): 50% còn lại trong vòng 07 (bảy) ngày làm việc kể từ ngày hoàn tất "
            "bàn giao giải pháp và ký Biên bản nghiệm thu kỹ thuật."
        )
    )

    quotation_delivery_terms = fields.Text(
        string='Thời Gian & Địa Điểm Triển Khai',
        default=(
            "1. Thời gian triển khai: 15 – 30 ngày làm việc kể từ ngày nhận đủ tiền tạm ứng Đợt 1.\n"
            "2. Phương thức bàn giao: Trực tiếp tại trụ sở Quý Khách hàng kết hợp kích hoạt tài khoản đám mây SaigonTrade Cloud."
        )
    )

    quotation_warranty_terms = fields.Text(
        string='Chính Sách Bảo Hành & Hỗ Trợ Kỹ Thuật',
        default=(
            "1. Thời hạn bảo hành: 12 tháng liên tục kể từ ngày ký Biên bản nghiệm thu.\n"
            "2. Cam kết dịch vụ SLA: Tiếp nhận sự cố 24/7 qua Hotline 1900 6868 và email support@saigontrade.vn; "
            "phản hồi và xử lý trong vòng 02 giờ đối với sự cố nghiêm trọng."
        )
    )

    quotation_bank_info = fields.Text(
        string='Thông Tin Chuyển Khoản Ngân Hàng',
        default=(
            "• Đơn vị thụ hưởng: CÔNG TY CỔ PHẦN CÔNG NGHỆ VÀ THƯƠNG MẠI SÀI GÒN\n"
            "• Số tài khoản: 0071001688998 (VND)\n"
            "• Ngân hàng: TMCP Ngoại Thương Việt Nam (Vietcombank) - Chi nhánh TP. Hồ Chí Minh\n"
            "• Nội dung chuyển khoản: THANH TOAN BAO GIA [Số Báo Giá]"
        )
    )

    quotation_signer_company = fields.Char(
        string='Tên Đơn Vị Phát Hành',
        default='CÔNG TY CỔ PHẦN CÔNG NGHỆ VÀ THƯƠNG MẠI SÀI GÒN'
    )

    quotation_signer_representative = fields.Char(
        string='Chức Danh Đại Diện SaigonTrade',
        default='ĐẠI DIỆN SAIGONTRADE\n(Ký, ghi rõ họ tên và đóng dấu)'
    )

    quotation_signer_customer = fields.Char(
        string='Chức Danh Đại Diện Khách Hàng',
        default='ĐẠI DIỆN KHÁCH HÀNG\n(Ký, ghi rõ họ tên và đóng dấu)'
    )

    # -------------------------------------------------------------------------
    # ONCHANGE & COMPUTE METHODS
    # -------------------------------------------------------------------------
    @api.onchange('partner_id')
    def _onchange_partner_id_set_style(self):
        """Tự động gợi ý template style dựa trên phân khúc khách hàng."""
        if self.partner_id and hasattr(self.partner_id, 'customer_segment'):
            segment = self.partner_id.customer_segment
            if segment == 'vip':
                self.quotation_template_style = 'vip'
            elif segment == 'tech':
                self.quotation_template_style = 'tech'
            else:
                self.quotation_template_style = 'standard'

    @api.depends('amount_total')
    def _compute_amount_vietnamese_words(self):
        for order in self:
            order.amount_vietnamese_words = amount_to_vietnamese_words(
                order.amount_total, currency_suffix="đồng chẵn."
            )

    @api.depends('name', 'amount_total', 'date_order', 'partner_id')
    def _compute_quotation_qr_code(self):
        base_url = "https://saigontrade.vn"
        for order in self:
            order_name = order.name or 'SO_DRAFT'
            amount_str = f"{int(round(order.amount_total or 0)):,}"
            
            # Tạo hash bảo mật xác thực
            sec_hash = hashlib.sha256(
                f"SGT_{order_name}_{order.amount_total}_{order.id}".encode('utf-8')
            ).hexdigest()[:16]
            
            verify_url = f"{base_url}/verify-quote?quote={order_name}&val={int(order.amount_total)}&auth={sec_hash}"
            order.quotation_qr_url = verify_url

            if HAS_QRCODE:
                try:
                    # Tạo nội dung QR kết hợp URL và thông tin vCard/báo giá
                    qr_content = verify_url
                    qr = qrcode.QRCode(
                        version=1,
                        error_correction=qrcode.constants.ERROR_CORRECT_M,
                        box_size=4,
                        border=1,
                    )
                    qr.add_data(qr_content)
                    qr.make(fit=True)
                    img = qr.make_image(fill_color="black", back_color="white")
                    buf = io.BytesIO()
                    img.save(buf, format='PNG')
                    order.quotation_qr_code = base64.b64encode(buf.getvalue())
                except Exception:
                    order.quotation_qr_code = False
            else:
                order.quotation_qr_code = False

    # -------------------------------------------------------------------------
    # HELPER METHODS FOR QWEB TEMPLATE
    # -------------------------------------------------------------------------
    def format_vnd(self, amount):
        """Format số tiền VND chuẩn: 125.000.000 ₫"""
        try:
            val = int(round(float(amount or 0)))
            formatted = f"{val:,}".replace(',', '.')
            return f"{formatted} ₫"
        except (ValueError, TypeError):
            return "0 ₫"

    def format_vietnamese_date(self, dt=None):
        """Định dạng ngày chuẩn tiếng Việt: Ngày dd tháng mm năm yyyy"""
        if not dt:
            dt = self.date_order or fields.Date.today()
        if isinstance(dt, str):
            try:
                dt = fields.Date.from_string(dt)
            except Exception:
                return dt
        if hasattr(dt, 'strftime'):
            return f"Ngày {dt.strftime('%d')} tháng {dt.strftime('%m')} năm {dt.strftime('%Y')}"
        return str(dt)

    def get_saigontrade_logo_base64(self):
        """Trả về chuỗi base64 của logo SaigonTrade đảm bảo nhúng trực tiếp vào PDF không bị lỗi mạng."""
        curr_dir = os.path.dirname(__file__)
        logo_txt_path = os.path.join(curr_dir, '..', 'static', 'src', 'img', 'logo_base64.txt')
        if os.path.exists(logo_txt_path):
            with open(logo_txt_path, 'r', encoding='utf-8') as f:
                return f.read().strip()
        # Fallback lấy từ company logo
        if self.company_id and self.company_id.logo:
            return self.company_id.logo.decode('utf-8') if isinstance(self.company_id.logo, bytes) else self.company_id.logo
        return ""

    # -------------------------------------------------------------------------
    # PRINT ACTION
    # -------------------------------------------------------------------------
    def action_print_saigontrade_quotation(self):
        """Nút bấm In Báo Giá Chuyên Nghiệp SaigonTrade."""
        self.ensure_one()
        return self.env.ref('sgt_sales_quotation_pdf.action_report_sgt_quotation_advanced').report_action(self)

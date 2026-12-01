# -*- coding: utf-8 -*-
import base64
import os
from datetime import datetime
from dateutil.relativedelta import relativedelta
from odoo import models, fields, api, _
from odoo.exceptions import AccessError
from .customer_360_chart_generator import generate_revenue_trend_svg


class ResPartner(models.Model):
    _inherit = 'res.partner'

    def action_print_customer_360(self):
        """
        Nút bấm trên form Khách hàng (res.partner) để xuất Báo cáo Hồ sơ Customer 360 PDF.
        Kiểm tra phân quyền: Chỉ người dùng thuộc nhóm Customer 360 User mới được xuất.
        """
        self.ensure_one()
        if not self.env.user.has_group('sgt_customer_360_pdf.group_customer_360_user'):
            raise AccessError(_("Bạn không có quyền xuất hoặc xem Báo cáo Customer 360 PDF. Vui lòng liên hệ Quản trị viên."))
        return self.env.ref('sgt_customer_360_pdf.action_report_customer_360').report_action(self)

    def _get_saigontrade_logo_base64(self):
        """Lấy chuỗi Base64 Logo SaigonTrade từ static file"""
        logo_path = os.path.join(
            os.path.dirname(os.path.dirname(__file__)),
            'static', 'src', 'img', 'logo_base64.txt'
        )
        if os.path.exists(logo_path):
            with open(logo_path, 'r', encoding='utf-8') as f:
                return f.read().strip()
        return ""

    @api.model
    def _format_vnd(self, amount):
        """Định dạng số tiền theo chuẩn VNĐ (VD: 15.000.000 ₫)"""
        if amount is None:
            return "0 ₫"
        try:
            return f"{amount:,.0f} ₫".replace(",", ".")
        except Exception:
            return f"{amount} ₫"

    @api.model
    def _format_date_vn(self, date_val):
        """Định dạng ngày DD/MM/YYYY"""
        if not date_val:
            return "---"
        if isinstance(date_val, str):
            try:
                date_val = fields.Date.from_string(date_val[:10])
            except Exception:
                return date_val
        if hasattr(date_val, 'strftime'):
            return date_val.strftime('%d/%m/%Y')
        return str(date_val)

    def get_customer_360_data(self):
        """
        Gom dữ liệu đa chiều (Customer 360) từ res.partner, crm.lead, sale.order,
        account.move, mail.activity và mail.message phục vụ render PDF.
        """
        self.ensure_one()
        partner = self
        commercial_partner = partner.commercial_partner_id or partner
        all_partner_ids = [partner.id]
        if commercial_partner.id != partner.id:
            all_partner_ids.append(commercial_partner.id)
        # Bổ sung các contact con nếu có
        child_ids = partner.child_ids.ids
        if child_ids:
            all_partner_ids.extend(child_ids)

        today = fields.Date.today()

        # 1. THÔNG TIN HỒ SƠ KHÁCH HÀNG (Profile)
        address_parts = [p for p in [partner.street, partner.street2, partner.city,
                                     partner.state_id.name if partner.state_id else '',
                                     partner.country_id.name if partner.country_id else ''] if p]
        full_address = ', '.join(address_parts) if address_parts else '---'

        segment_name = 'Khách hàng Chuẩn'
        if hasattr(partner, 'customer_segment_id') and partner.customer_segment_id:
            segment_name = partner.customer_segment_id.name
        elif partner.category_id:
            segment_name = ' / '.join(partner.category_id.mapped('name'))

        profile = {
            'id': partner.id,
            'name': partner.name or '---',
            'display_name': partner.display_name,
            'company_name': commercial_partner.name if commercial_partner else partner.name,
            'ref': partner.ref or '---',
            'vat': partner.vat or '---',
            'phone': partner.phone or '---',
            'mobile': partner.mobile or '---',
            'email': partner.email or '---',
            'website': partner.website or '---',
            'address': full_address,
            'segment': segment_name,
            'job_title': partner.function or '---',
            'salesperson': partner.user_id.name if partner.user_id else 'Chưa phân công',
        }

        # 2. CRM DEALS & CƠ HỘI BÁN HÀNG
        # Lấy các leads liên quan
        lead_domain = [('partner_id', 'in', all_partner_ids)]
        leads = self.env['crm.lead'].with_context(active_test=False).search(lead_domain, order='create_date desc', limit=50)

        total_deals = len(leads)
        won_leads = leads.filtered(lambda l: l.active and (l.probability == 100 or (l.stage_id and l.stage_id.is_won)))
        lost_leads = leads.filtered(lambda l: not l.active or (l.probability == 0 and not (l.stage_id and l.stage_id.is_won)))
        active_leads = leads.filtered(lambda l: l.active and not (l.stage_id and l.stage_id.is_won))

        total_won_count = len(won_leads)
        total_won_amount = sum(won_leads.mapped('expected_revenue'))
        total_active_pipeline = sum(active_leads.mapped('expected_revenue'))
        closed_count = total_won_count + len(lost_leads)
        win_rate = round((total_won_count / closed_count * 100), 1) if closed_count > 0 else 0.0

        deals_list = []
        for l in leads[:8]:
            if l.active and (l.probability == 100 or (l.stage_id and l.stage_id.is_won)):
                badge = 'Thành công'
                badge_bg = '#dcfce7'
                badge_color = '#15803d'
            elif not l.active:
                badge = 'Thất bại'
                badge_bg = '#fee2e2'
                badge_color = '#b91c1c'
            else:
                badge = l.stage_id.name if l.stage_id else 'Đang xử lý'
                badge_bg = '#dbeafe'
                badge_color = '#1d4ed8'

            deals_list.append({
                'name': l.name or '---',
                'date': self._format_date_vn(l.create_date),
                'stage': l.stage_id.name if l.stage_id else '---',
                'expected_revenue': self._format_vnd(l.expected_revenue),
                'probability': f"{int(l.probability)}%",
                'salesperson': l.user_id.name if l.user_id else '---',
                'deadline': self._format_date_vn(l.date_deadline),
                'badge': badge,
                'badge_bg': badge_bg,
                'badge_color': badge_color,
            })

        # 3. ĐƠN HÀNG BÁN (Sale Orders)
        sale_domain = ['|', ('partner_id', 'in', all_partner_ids), ('partner_invoice_id', 'in', all_partner_ids)]
        orders = self.env['sale.order'].search(sale_domain, order='date_order desc', limit=50)

        confirmed_orders = orders.filtered(lambda o: o.state in ('sale', 'done'))
        total_orders_count = len(orders)
        total_confirmed_orders_count = len(confirmed_orders)
        total_sales_revenue = sum(confirmed_orders.mapped('amount_total'))

        orders_list = []
        for o in orders[:8]:
            if o.state in ('sale', 'done'):
                st_label = 'Đã xác nhận'
                st_bg = '#dcfce7'
                st_color = '#15803d'
            elif o.state in ('draft', 'sent'):
                st_label = 'Báo giá'
                st_bg = '#fef3c7'
                st_color = '#b45309'
            else:
                st_label = 'Đã hủy'
                st_bg = '#f1f5f9'
                st_color = '#64748b'

            orders_list.append({
                'name': o.name,
                'date': self._format_date_vn(o.date_order),
                'salesperson': o.user_id.name if o.user_id else '---',
                'amount_total': self._format_vnd(o.amount_total),
                'state_label': st_label,
                'state_bg': st_bg,
                'state_color': st_color,
            })

        # 4. HÓA ĐƠN & CÔNG NỢ (Invoices & Receivables)
        inv_domain = [
            ('commercial_partner_id', '=', commercial_partner.id),
            ('move_type', '=', 'out_invoice'),
            ('state', '=', 'posted')
        ]
        invoices = self.env['account.move'].search(inv_domain, order='invoice_date desc', limit=50)

        total_invoiced_amount = sum(invoices.mapped('amount_total'))
        total_receivable_amount = sum(invoices.mapped('amount_residual'))
        overdue_invoices = invoices.filtered(lambda i: i.invoice_date_due and i.invoice_date_due < today and i.amount_residual > 0)
        total_overdue_amount = sum(overdue_invoices.mapped('amount_residual'))

        invoices_list = []
        for inv in invoices[:8]:
            if inv.payment_state in ('paid', 'in_payment'):
                p_label = 'Đã thanh toán'
                p_bg = '#dcfce7'
                p_color = '#15803d'
            elif inv.payment_state == 'partial':
                p_label = 'Thanh toán 1 phần'
                p_bg = '#fef3c7'
                p_color = '#b45309'
            else:
                p_label = 'Chưa thanh toán'
                p_bg = '#fee2e2'
                p_color = '#b91c1c'

            is_overdue = bool(inv.invoice_date_due and inv.invoice_date_due < today and inv.amount_residual > 0)

            invoices_list.append({
                'name': inv.name or '---',
                'invoice_date': self._format_date_vn(inv.invoice_date),
                'invoice_date_due': self._format_date_vn(inv.invoice_date_due),
                'amount_total': self._format_vnd(inv.amount_total),
                'amount_residual': self._format_vnd(inv.amount_residual),
                'payment_label': p_label,
                'payment_bg': p_bg,
                'payment_color': p_color,
                'is_overdue': is_overdue,
            })

        # 5. HOẠT ĐỘNG CHĂM SÓC (Activities & Last Contact)
        # Lấy activities liên quan đến partner, CRM leads, sale orders
        act_res_models = ['res.partner', 'crm.lead', 'sale.order']
        act_domain = [
            ('res_model', 'in', act_res_models),
            '|',
            '&', ('res_model', '=', 'res.partner'), ('res_id', 'in', all_partner_ids),
            '|',
            '&', ('res_model', '=', 'crm.lead'), ('res_id', 'in', leads.ids or [-1]),
            '&', ('res_model', '=', 'sale.order'), ('res_id', 'in', orders.ids or [-1]),
        ]
        activities = self.env['mail.activity'].search(act_domain, order='date_deadline asc', limit=15)
        total_open_activities = len(activities)

        activities_list = []
        for act in activities[:8]:
            if act.date_deadline and act.date_deadline < today:
                act_state = 'Quá hạn'
                act_bg = '#fee2e2'
                act_color = '#b91c1c'
            elif act.date_deadline and act.date_deadline == today:
                act_state = 'Hôm nay'
                act_bg = '#fef3c7'
                act_color = '#b45309'
            else:
                act_state = 'Sắp tới'
                act_bg = '#dbeafe'
                act_color = '#1d4ed8'

            activities_list.append({
                'type': act.activity_type_id.name if act.activity_type_id else 'Hoạt động',
                'summary': act.summary or (act.note and act.note[:60]) or 'Chăm sóc định kỳ',
                'deadline': self._format_date_vn(act.date_deadline),
                'user': act.user_id.name if act.user_id else '---',
                'state': act_state,
                'state_bg': act_bg,
                'state_color': act_color,
            })

        # Xác định ngày tương tác gần nhất (Last Contact)
        last_contact_date = None
        # Kiểm tra mail.message gần nhất
        msg_domain = [
            ('model', 'in', ['res.partner', 'crm.lead', 'sale.order']),
            '|',
            '&', ('model', '=', 'res.partner'), ('res_id', 'in', all_partner_ids),
            '|',
            '&', ('model', '=', 'crm.lead'), ('res_id', 'in', leads.ids or [-1]),
            '&', ('model', '=', 'sale.order'), ('res_id', 'in', orders.ids or [-1]),
        ]
        last_msg = self.env['mail.message'].search(msg_domain, order='date desc', limit=1)
        if last_msg and last_msg.date:
            last_contact_date = last_msg.date

        if not last_contact_date and orders:
            last_contact_date = orders[0].date_order
        if not last_contact_date and leads:
            last_contact_date = leads[0].create_date

        last_contact_str = self._format_date_vn(last_contact_date) if last_contact_date else '---'

        # 6. BIỂU ĐỒ DOANH SỐ 12 THÁNG (12-Month Revenue Trend SVG)
        # Tính doanh số 12 tháng gần nhất (từ 11 tháng trước đến tháng hiện tại)
        cur_date = datetime.now()
        monthly_data = []
        for i in range(11, -1, -1):
            target_dt = cur_date - relativedelta(months=i)
            year = target_dt.year
            month = target_dt.month
            start_m = datetime(year, month, 1)
            end_m = start_m + relativedelta(months=1)

            # Doanh thu từ đơn hàng xác nhận trong tháng này
            m_orders = confirmed_orders.filtered(
                lambda o: o.date_order and start_m <= fields.Datetime.to_datetime(o.date_order) < end_m
            )
            m_amount = sum(m_orders.mapped('amount_total'))

            # Nếu không có từ đơn hàng, kiểm tra từ hóa đơn bán
            if m_amount == 0:
                m_invs = invoices.filtered(
                    lambda inv: inv.invoice_date and start_m.date() <= inv.invoice_date < end_m.date()
                )
                m_amount = sum(m_invs.mapped('amount_total'))

            month_label = f"T{month:02d}/{str(year)[2:]}"
            monthly_data.append({
                'month_label': month_label,
                'amount': float(m_amount)
            })

        # Sinh mã SVG Base64
        revenue_trend_svg = generate_revenue_trend_svg(monthly_data)

        # 7. TỔNG HỢP KPIs
        kpis = {
            'total_revenue': self._format_vnd(total_sales_revenue or total_invoiced_amount),
            'total_receivable': self._format_vnd(total_receivable_amount),
            'total_overdue': self._format_vnd(total_overdue_amount),
            'pipeline_value': self._format_vnd(total_active_pipeline),
            'total_deals': total_deals,
            'won_deals': total_won_count,
            'win_rate': f"{win_rate}%",
            'total_orders': total_confirmed_orders_count,
            'open_activities': total_open_activities,
            'last_contact': last_contact_str,
        }

        return {
            'profile': profile,
            'kpis': kpis,
            'revenue_trend_svg': revenue_trend_svg,
            'deals': deals_list,
            'orders': orders_list,
            'invoices': invoices_list,
            'activities': activities_list,
            'saigon_trade_logo': self._get_saigontrade_logo_base64(),
            'report_date': cur_date.strftime('%d/%m/%Y %H:%M'),
        }

# -*- coding: utf-8 -*-
import io
import base64
from datetime import datetime, date
from dateutil.relativedelta import relativedelta
import xlsxwriter

from odoo import models, fields, api, _
from odoo.exceptions import UserError


class CrmPipelineExportWizard(models.TransientModel):
    _name = 'crm.pipeline.export.wizard'
    _description = 'Wizard Xuất CRM Pipeline ra Excel (XLSX)'

    state = fields.Selection(
        selection=[
            ('choose', 'Chọn Tiêu Chí Lọc'),
            ('get', 'Tải Tệp Excel'),
        ],
        default='choose',
        string='Trạng Thái'
    )

    date_range_type = fields.Selection(
        selection=[
            ('all', 'Toàn Bộ Thời Gian'),
            ('this_month', 'Tháng Này'),
            ('this_quarter', 'Quý Này'),
            ('this_year', 'Năm Nay'),
            ('custom', 'Tùy Chỉnh Khoảng Ngày'),
        ],
        default='all',
        string='Khoảng Thời Gian',
        required=True
    )

    date_filter_by = fields.Selection(
        selection=[
            ('create_date', 'Ngày Tạo Cơ Hội (Create Date)'),
            ('date_deadline', 'Ngày Dự Kiến Chốt (Closing Date)'),
        ],
        default='create_date',
        string='Lọc Theo Tiêu Chí Ngày',
        required=True
    )

    date_from = fields.Date(string='Từ Ngày')
    date_to = fields.Date(string='Đến Ngày')

    user_ids = fields.Many2many(
        comodel_name='res.users',
        relation='crm_export_user_rel',
        column1='wizard_id',
        column2='user_id',
        string='Nhân Viên Kinh Doanh',
        help='Để trống nếu muốn xuất dữ liệu của toàn bộ nhân viên.'
    )

    team_ids = fields.Many2many(
        comodel_name='crm.team',
        relation='crm_export_team_rel',
        column1='wizard_id',
        column2='team_id',
        string='Đội Ngũ Kinh Doanh (Sales Team)',
        help='Để trống nếu muốn xuất dữ liệu của toàn bộ phòng/đội ngũ.'
    )

    stage_ids = fields.Many2many(
        comodel_name='crm.stage',
        relation='crm_export_stage_rel',
        column1='wizard_id',
        column2='stage_id',
        string='Giai Đoạn Pipeline (Stages)',
        help='Để trống nếu muốn lấy toàn bộ các giai đoạn trong phễu.'
    )

    deal_status = fields.Selection(
        selection=[
            ('all', 'Tất Cả Trạng Thái (All Deals)'),
            ('open', 'Chỉ Cơ Hội Đang Mở (Active Deals)'),
            ('won', 'Chỉ Cơ Hội Đã Thắng (Won Deals)'),
            ('lost', 'Chỉ Cơ Hội Đã Thua (Lost Deals)'),
        ],
        default='all',
        string='Trạng Thái Cơ Hội',
        required=True
    )

    include_summary_sheet = fields.Boolean(
        string='Tạo Sheet Tổng Quan (Summary Dashboard & KPIs)',
        default=True,
        help='Tạo trang tính tổng hợp các chỉ số KPI, phân bổ giai đoạn và nguồn khách hàng.'
    )

    include_charts = fields.Boolean(
        string='Nhúng Biểu Đồ Động Trong Excel (Embedded Charts)',
        default=True,
        help='Nhúng Biểu đồ Cột và Biểu đồ Tròn phân tích doanh thu trực tiếp vào tệp Excel.'
    )

    data_file = fields.Binary(string='Tệp Excel', readonly=True)
    filename = fields.Char(string='Tên Tệp Excel', readonly=True)

    # -------------------------------------------------------------------------
    # ONCHANGE & COMPUTE
    # -------------------------------------------------------------------------
    @api.onchange('date_range_type')
    def _onchange_date_range_type(self):
        today = date.today()
        if self.date_range_type == 'this_month':
            self.date_from = today.replace(day=1)
            self.date_to = (today.replace(day=1) + relativedelta(months=1)) - relativedelta(days=1)
        elif self.date_range_type == 'this_quarter':
            q_month = ((today.month - 1) // 3) * 3 + 1
            self.date_from = today.replace(month=q_month, day=1)
            self.date_to = (self.date_from + relativedelta(months=3)) - relativedelta(days=1)
        elif self.date_range_type == 'this_year':
            self.date_from = today.replace(month=1, day=1)
            self.date_to = today.replace(month=12, day=31)
        elif self.date_range_type == 'all':
            self.date_from = False
            self.date_to = False

    # -------------------------------------------------------------------------
    # DOMAIN BUILDER
    # -------------------------------------------------------------------------
    def _build_domain(self):
        domain = []

        # 1. Trạng thái deal
        if self.deal_status == 'open':
            domain.extend([('active', '=', True), ('probability', '>', 0), ('probability', '<', 100)])
        elif self.deal_status == 'won':
            domain.extend(['|', ('probability', '=', 100), ('stage_id.is_won', '=', True)])
        elif self.deal_status == 'lost':
            domain.extend(['|', ('active', '=', False), ('probability', '=', 0)])

        # 2. Nhân viên phụ trách
        if self.user_ids:
            domain.append(('user_id', 'in', self.user_ids.ids))

        # 3. Đội ngũ kinh doanh
        if self.team_ids:
            domain.append(('team_id', 'in', self.team_ids.ids))

        # 4. Giai đoạn
        if self.stage_ids:
            domain.append(('stage_id', 'in', self.stage_ids.ids))

        # 5. Khoảng thời gian
        field_date = self.date_filter_by or 'create_date'
        if self.date_from:
            domain.append((field_date, '>=', fields.Datetime.to_datetime(self.date_from)))
        if self.date_to:
            # Lấy đến cuối ngày
            dt_to = datetime.combine(self.date_to, datetime.max.time())
            domain.append((field_date, '<=', dt_to))

        return domain

    # -------------------------------------------------------------------------
    # ACTION EXPORT XLSX
    # -------------------------------------------------------------------------
    def action_export_xlsx(self):
        self.ensure_one()
        domain = self._build_domain()
        leads = self.env['crm.lead'].with_context(active_test=False).search(
            domain, order='create_date desc'
        )

        output = io.BytesIO()
        workbook = xlsxwriter.Workbook(output, {'in_memory': True})

        # Định dạng Formats
        formats = self._get_excel_formats(workbook)

        # 1. Sheet Summary Dashboard (Nếu bật tùy chọn)
        if self.include_summary_sheet:
            self._generate_summary_sheet(workbook, leads, formats)

        # 2. Sheet Chi Tiết Pipeline
        self._generate_pipeline_sheet(workbook, leads, formats)

        workbook.close()
        output.seek(0)
        file_data = base64.b64encode(output.read())
        output.close()

        # Đặt tên tệp
        now_str = fields.Datetime.context_timestamp(self, datetime.now()).strftime('%Y%m%d_%H%M%S')
        filename = f"SaigonTrade_Pipeline_Export_{now_str}.xlsx"

        self.write({
            'state': 'get',
            'data_file': file_data,
            'filename': filename,
        })

        return {
            'type': 'ir.actions.act_window',
            'res_model': 'crm.pipeline.export.wizard',
            'res_id': self.id,
            'view_mode': 'form',
            'target': 'new',
        }

    # -------------------------------------------------------------------------
    # FORMAT DEFINITIONS
    # -------------------------------------------------------------------------
    def _get_excel_formats(self, wb):
        return {
            'company_header': wb.add_format({
                'font_name': 'Arial', 'font_size': 11, 'bold': True, 'font_color': '#1E3A8A'
            }),
            'title': wb.add_format({
                'font_name': 'Arial', 'font_size': 16, 'bold': True, 'font_color': '#1E3A8A'
            }),
            'subtitle': wb.add_format({
                'font_name': 'Arial', 'font_size': 10, 'italic': True, 'font_color': '#4B5563'
            }),
            'meta_label': wb.add_format({
                'font_name': 'Arial', 'font_size': 9, 'bold': True, 'font_color': '#374151'
            }),
            'meta_val': wb.add_format({
                'font_name': 'Arial', 'font_size': 9, 'font_color': '#111827'
            }),
            'kpi_title': wb.add_format({
                'font_name': 'Arial', 'font_size': 9, 'bold': True, 'font_color': '#6B7280',
                'align': 'center', 'valign': 'vcenter', 'bg_color': '#F3F4F6', 'border': 1
            }),
            'kpi_val_num': wb.add_format({
                'font_name': 'Arial', 'font_size': 13, 'bold': True, 'font_color': '#1E3A8A',
                'align': 'center', 'valign': 'vcenter', 'bg_color': '#EFF6FF', 'border': 1,
                'num_format': '#,##0'
            }),
            'kpi_val_curr': wb.add_format({
                'font_name': 'Arial', 'font_size': 12, 'bold': True, 'font_color': '#1E3A8A',
                'align': 'center', 'valign': 'vcenter', 'bg_color': '#EFF6FF', 'border': 1,
                'num_format': '#,##0 "₫"'
            }),
            'kpi_val_pct': wb.add_format({
                'font_name': 'Arial', 'font_size': 13, 'bold': True, 'font_color': '#059669',
                'align': 'center', 'valign': 'vcenter', 'bg_color': '#ECFDF5', 'border': 1,
                'num_format': '0.0%'
            }),
            'col_header': wb.add_format({
                'font_name': 'Arial', 'font_size': 10, 'bold': True, 'font_color': '#FFFFFF',
                'bg_color': '#1E3A8A', 'align': 'center', 'valign': 'vcenter', 'border': 1,
                'text_wrap': True
            }),
            'summary_header': wb.add_format({
                'font_name': 'Arial', 'font_size': 10, 'bold': True, 'font_color': '#FFFFFF',
                'bg_color': '#0D9488', 'align': 'center', 'valign': 'vcenter', 'border': 1
            }),
            'cell_left': wb.add_format({
                'font_name': 'Arial', 'font_size': 9, 'border': 1, 'valign': 'vcenter'
            }),
            'cell_center': wb.add_format({
                'font_name': 'Arial', 'font_size': 9, 'border': 1, 'align': 'center', 'valign': 'vcenter'
            }),
            'cell_right': wb.add_format({
                'font_name': 'Arial', 'font_size': 9, 'border': 1, 'align': 'right', 'valign': 'vcenter'
            }),
            'cell_curr': wb.add_format({
                'font_name': 'Arial', 'font_size': 9, 'border': 1, 'align': 'right', 'valign': 'vcenter',
                'num_format': '#,##0 "₫"'
            }),
            'cell_pct': wb.add_format({
                'font_name': 'Arial', 'font_size': 9, 'border': 1, 'align': 'right', 'valign': 'vcenter',
                'num_format': '0.0%'
            }),
            'cell_date': wb.add_format({
                'font_name': 'Arial', 'font_size': 9, 'border': 1, 'align': 'center', 'valign': 'vcenter',
                'num_format': 'yyyy-mm-dd'
            }),
            'total_label': wb.add_format({
                'font_name': 'Arial', 'font_size': 10, 'bold': True, 'font_color': '#1E3A8A',
                'bg_color': '#EFF6FF', 'align': 'right', 'valign': 'vcenter', 'border': 1
            }),
            'total_num': wb.add_format({
                'font_name': 'Arial', 'font_size': 10, 'bold': True, 'font_color': '#1E3A8A',
                'bg_color': '#EFF6FF', 'align': 'right', 'valign': 'vcenter', 'border': 1,
                'num_format': '#,##0'
            }),
            'total_curr': wb.add_format({
                'font_name': 'Arial', 'font_size': 10, 'bold': True, 'font_color': '#1E3A8A',
                'bg_color': '#EFF6FF', 'align': 'right', 'valign': 'vcenter', 'border': 1,
                'top': 1, 'bottom': 6, 'num_format': '#,##0 "₫"'
            }),
            'total_pct': wb.add_format({
                'font_name': 'Arial', 'font_size': 10, 'bold': True, 'font_color': '#1E3A8A',
                'bg_color': '#EFF6FF', 'align': 'right', 'valign': 'vcenter', 'border': 1,
                'num_format': '0.0%'
            }),
        }

    # -------------------------------------------------------------------------
    # GENERATE SUMMARY SHEET
    # -------------------------------------------------------------------------
    def _generate_summary_sheet(self, wb, leads, fmt):
        ws = wb.add_worksheet('Summary & Dashboard')
        ws.set_tab_color('#0D9488')
        ws.set_column('A:A', 5)
        ws.set_column('B:B', 30)
        ws.set_column('C:C', 15)
        ws.set_column('D:D', 22)
        ws.set_column('E:E', 22)
        ws.set_column('F:F', 15)

        # Title
        ws.write('B2', 'CÔNG TY CỔ PHẦN CÔNG NGHỆ VÀ THƯƠNG MẠI SÀI GÒN (SAIGONTRADE)', fmt['company_header'])
        ws.write('B3', 'BÁO CÁO TỔNG QUAN HIỆU SUẤT CRM PIPELINE', fmt['title'])
        ws.write('B4', 'Trực quan hóa chỉ số KPI, phân bổ phễu bán hàng và cơ cấu doanh thu theo nhân viên / nguồn', fmt['subtitle'])

        # Thống kê nhanh
        total_deals = len(leads)
        total_revenue = sum(l.expected_revenue or 0 for l in leads)
        total_weighted = sum((l.expected_revenue or 0) * (l.probability or 0) / 100.0 for l in leads)
        won_deals = len([l for l in leads if (l.stage_id and l.stage_id.is_won) or l.probability == 100])
        win_rate = (won_deals / total_deals) if total_deals > 0 else 0.0

        # KPI Cards (B6:E7)
        ws.write('B6', 'TỔNG SỐ DEAL', fmt['kpi_title'])
        ws.write('C6', 'TỔNG DOANH THU PIPELINE', fmt['kpi_title'])
        ws.write('D6', 'DOANH THU KỲ VỌNG TRỌNG SỐ', fmt['kpi_title'])
        ws.write('E6', 'TỶ LỆ CHỐT THÀNH CÔNG (WIN RATE)', fmt['kpi_title'])

        ws.write('B7', total_deals, fmt['kpi_val_num'])
        ws.write('C7', total_revenue, fmt['kpi_val_curr'])
        ws.write('D7', total_weighted, fmt['kpi_val_curr'])
        ws.write('E7', win_rate, fmt['kpi_val_pct'])

        # ---------------------------------------------------------------------
        # BẢNG 1: PHÂN BỔ THEO GIAI ĐOẠN (STAGE BREAKDOWN)
        # ---------------------------------------------------------------------
        ws.write('B9', 'I. PHÂN BỔ THEO GIAI ĐOẠN (STAGE BREAKDOWN)', fmt['company_header'])
        headers_stage = ['Giai Đoạn Pipeline', 'Số Lượng Deal', 'Doanh Thu Dự Kiến', 'Doanh Thu Trọng Số', 'Tỷ Trọng %']
        for c_idx, h in enumerate(headers_stage, start=1):
            ws.write(9, c_idx, h, fmt['summary_header'])

        # Gom nhóm theo Stage
        stage_dict = {}
        for l in leads:
            st_name = l.stage_id.name or 'Chưa phân giai đoạn'
            if st_name not in stage_dict:
                stage_dict[st_name] = {'count': 0, 'revenue': 0.0, 'weighted': 0.0}
            stage_dict[st_name]['count'] += 1
            stage_dict[st_name]['revenue'] += (l.expected_revenue or 0)
            stage_dict[st_name]['weighted'] += (l.expected_revenue or 0) * (l.probability or 0) / 100.0

        row = 10
        stage_start_row = row + 1  # 1-indexed for Excel chart
        for st_name, val in stage_dict.items():
            pct = (val['revenue'] / total_revenue) if total_revenue > 0 else 0.0
            ws.write(row, 1, st_name, fmt['cell_left'])
            ws.write(row, 2, val['count'], fmt['cell_right'])
            ws.write(row, 3, val['revenue'], fmt['cell_curr'])
            ws.write(row, 4, val['weighted'], fmt['cell_curr'])
            ws.write(row, 5, pct, fmt['cell_pct'])
            row += 1
        stage_end_row = row

        # Total Stage Row
        ws.write(row, 1, 'TỔNG CỘNG:', fmt['total_label'])
        ws.write_formula(row, 2, f'=SUM(C11:C{row})', fmt['total_num'])
        ws.write_formula(row, 3, f'=SUM(D11:D{row})', fmt['total_curr'])
        ws.write_formula(row, 4, f'=SUM(E11:E{row})', fmt['total_curr'])
        ws.write(row, 5, 1.0 if total_revenue > 0 else 0.0, fmt['total_pct'])
        row += 2

        # ---------------------------------------------------------------------
        # BẢNG 2: HIỆU SUẤT THEO NHÂN VIÊN KINH DOANH
        # ---------------------------------------------------------------------
        ws.write(row, 1, 'II. HIỆU SUẤT THEO NHÂN VIÊN KINH DOANH (SALESPERSON)', fmt['company_header'])
        row += 1
        headers_user = ['Nhân Viên Kinh Doanh', 'Số Lượng Deal', 'Tổng Doanh Thu Phụ Trách', 'Deal Thắng (Won)', 'Doanh Thu Đã Chốt']
        for c_idx, h in enumerate(headers_user, start=1):
            ws.write(row, c_idx, h, fmt['summary_header'])
        row += 1

        user_dict = {}
        for l in leads:
            u_name = l.user_id.name or 'Chưa phân công'
            if u_name not in user_dict:
                user_dict[u_name] = {'count': 0, 'revenue': 0.0, 'won_count': 0, 'won_revenue': 0.0}
            user_dict[u_name]['count'] += 1
            rev = (l.expected_revenue or 0)
            user_dict[u_name]['revenue'] += rev
            if (l.stage_id and l.stage_id.is_won) or l.probability == 100:
                user_dict[u_name]['won_count'] += 1
                user_dict[u_name]['won_revenue'] += rev

        user_start_row = row + 1
        for u_name, val in sorted(user_dict.items(), key=lambda x: x[1]['revenue'], reverse=True):
            ws.write(row, 1, u_name, fmt['cell_left'])
            ws.write(row, 2, val['count'], fmt['cell_right'])
            ws.write(row, 3, val['revenue'], fmt['cell_curr'])
            ws.write(row, 4, val['won_count'], fmt['cell_right'])
            ws.write(row, 5, val['won_revenue'], fmt['cell_curr'])
            row += 1
        user_end_row = row

        # Total User Row
        ws.write(row, 1, 'TỔNG CỘNG:', fmt['total_label'])
        ws.write_formula(row, 2, f'=SUM(C{user_start_row}:C{row})', fmt['total_num'])
        ws.write_formula(row, 3, f'=SUM(D{user_start_row}:D{row})', fmt['total_curr'])
        ws.write_formula(row, 4, f'=SUM(E{user_start_row}:E{row})', fmt['total_num'])
        ws.write_formula(row, 5, f'=SUM(F{user_start_row}:F{row})', fmt['total_curr'])
        row += 2

        # ---------------------------------------------------------------------
        # EMBEDDED CHARTS (YÊU CẦU NÂNG CAO)
        # ---------------------------------------------------------------------
        if self.include_charts and stage_dict:
            # Chart 1: Biểu đồ Cột - Doanh thu theo Giai đoạn
            chart_stage = wb.add_chart({'type': 'column'})
            chart_stage.add_series({
                'name': 'Doanh Thu Dự Kiến (VNĐ)',
                'categories': ['Summary & Dashboard', stage_start_row - 1, 1, stage_end_row - 1, 1],
                'values':     ['Summary & Dashboard', stage_start_row - 1, 3, stage_end_row - 1, 3],
                'fill':       {'color': '#1E3A8A'},
            })
            chart_stage.set_title({'name': 'Biểu Đồ Phân Bổ Doanh Thu Theo Giai Đoạn Pipeline'})
            chart_stage.set_x_axis({'name': 'Giai Đoạn'})
            chart_stage.set_y_axis({'name': 'Doanh Thu (VNĐ)', 'major_gridlines': {'visible': True}})
            chart_stage.set_size({'width': 580, 'height': 320})
            chart_stage.set_legend({'position': 'none'})
            ws.insert_chart('H6', chart_stage)

            # Chart 2: Biểu đồ Donut - Cơ cấu doanh thu theo Nhân viên
            if user_dict:
                chart_user = wb.add_chart({'type': 'doughnut'})
                chart_user.add_series({
                    'name': 'Cơ Cấu Doanh Thu Salesperson',
                    'categories': ['Summary & Dashboard', user_start_row - 1, 1, user_end_row - 1, 1],
                    'values':     ['Summary & Dashboard', user_start_row - 1, 3, user_end_row - 1, 3],
                    'data_labels': {'value': False, 'percentage': True},
                })
                chart_user.set_title({'name': 'Tỷ Trọng Doanh Thu Giữa Các Nhân Viên'})
                chart_user.set_size({'width': 580, 'height': 320})
                chart_user.set_style(10)
                ws.insert_chart('H23', chart_user)

    # -------------------------------------------------------------------------
    # GENERATE PIPELINE DETAILS SHEET
    # -------------------------------------------------------------------------
    def _generate_pipeline_sheet(self, wb, leads, fmt):
        ws = wb.add_worksheet('Pipeline Details')
        ws.set_tab_color('#1E3A8A')

        # Set Column Widths
        col_widths = {
            'A': 6,   # STT
            'B': 14,  # Mã Cơ Hội
            'C': 34,  # Tên Cơ Hội
            'D': 30,  # Khách Hàng
            'E': 22,  # Nhân Viên Phụ Trách
            'F': 20,  # Đội Kinh Doanh
            'G': 20,  # Giai Đoạn
            'H': 18,  # Doanh Thu Dự Kiến
            'I': 13,  # Xác Suất %
            'J': 18,  # Doanh Thu Trọng Số
            'K': 16,  # Nguồn Khách Hàng
            'L': 18,  # Sự Kiện / Expo
            'M': 13,  # Ngày Tạo
            'N': 15,  # Ngày Dự Kiến Đóng
            'O': 14,  # Trạng Thái
        }
        for col, width in col_widths.items():
            ws.set_column(f"{col}:{col}", width)

        # Header Titles
        ws.write('B2', 'CÔNG TY CỔ PHẦN CÔNG NGHỆ VÀ THƯƠNG MẠI SÀI GÒN (SAIGONTRADE GROUP)', fmt['company_header'])
        ws.write('B3', 'BÁO CÁO CHI TIẾT CƠ HỘI KINH DOANH (CRM PIPELINE REPORT)', fmt['title'])

        now_str = fields.Datetime.context_timestamp(self, datetime.now()).strftime('%d/%m/%Y %H:%M:%S')
        ws.write('B4', f"Thời điểm xuất file: {now_str} | Người xuất: {self.env.user.name}", fmt['subtitle'])

        # Filters Metadata
        filter_parts = []
        if self.date_range_type != 'all':
            filter_parts.append(f"Khoảng ngày: {self.date_from or '...'} đến {self.date_to or '...'}")
        if self.team_ids:
            filter_parts.append(f"Đội ngũ: {', '.join(self.team_ids.mapped('name'))}")
        if self.user_ids:
            filter_parts.append(f"Nhân viên: {', '.join(self.user_ids.mapped('name'))}")
        if self.stage_ids:
            filter_parts.append(f"Giai đoạn: {', '.join(self.stage_ids.mapped('name'))}")
        filter_parts.append(f"Trạng thái: {dict(self._fields['deal_status'].selection).get(self.deal_status, 'Tất cả')}")
        
        ws.write('B5', f"Điều kiện lọc: {' | '.join(filter_parts)}", fmt['meta_label'])

        # Column Headers at Row 6 (0-indexed: row 5)
        headers = [
            'STT', 'Mã Cơ Hội', 'Tên Cơ Hội / Dự Án', 'Khách Hàng / Đối Tác',
            'Nhân Viên Phụ Trách', 'Đội Kinh Doanh', 'Giai Đoạn',
            'Doanh Thu Dự Kiến (VNĐ)', 'Xác Suất (%)', 'Doanh Thu Trọng Số (VNĐ)',
            'Nguồn Khách Hàng', 'Sự Kiện / Expo', 'Ngày Tạo', 'Ngày Dự Kiến Đóng', 'Trạng Thái'
        ]
        header_row = 6
        for c_idx, h in enumerate(headers):
            ws.write(header_row, c_idx, h, fmt['col_header'])

        # Data Rows
        row = header_row + 1
        for idx, l in enumerate(leads, start=1):
            # Tên nguồn
            source_name = l.source_id.name if l.source_id else 'Trực tiếp'
            # Sự kiện
            event_name = getattr(l, 'x_event', False) or getattr(l, 'event_location', False) or 'Không'
            # Trạng thái
            if not l.active or l.probability == 0:
                status_str = 'Thất bại (Lost)'
            elif (l.stage_id and l.stage_id.is_won) or l.probability == 100:
                status_str = 'Thành công (Won)'
            else:
                status_str = 'Đang tiến hành'

            c_date = fields.Date.to_string(l.create_date) if l.create_date else ''
            d_date = fields.Date.to_string(l.date_deadline) if l.date_deadline else ''

            exp_rev = l.expected_revenue or 0.0
            prob = (l.probability or 0.0) / 100.0
            weighted_rev = exp_rev * prob

            ws.write(row, 0, idx, fmt['cell_center'])
            ws.write(row, 1, f"LEAD{l.id:04d}", fmt['cell_center'])
            ws.write(row, 2, l.name or '', fmt['cell_left'])
            ws.write(row, 3, l.partner_id.name or l.partner_name or 'Chưa xác định', fmt['cell_left'])
            ws.write(row, 4, l.user_id.name or 'Chưa phân công', fmt['cell_left'])
            ws.write(row, 5, l.team_id.name or 'Chung', fmt['cell_left'])
            ws.write(row, 6, l.stage_id.name or 'Mới', fmt['cell_left'])
            ws.write(row, 7, exp_rev, fmt['cell_curr'])
            ws.write(row, 8, prob, fmt['cell_pct'])
            ws.write(row, 9, weighted_rev, fmt['cell_curr'])
            ws.write(row, 10, source_name, fmt['cell_center'])
            ws.write(row, 11, event_name, fmt['cell_center'])
            ws.write(row, 12, c_date, fmt['cell_date'])
            ws.write(row, 13, d_date, fmt['cell_date'])
            ws.write(row, 14, status_str, fmt['cell_center'])
            row += 1

        data_end_row = row - 1

        # TOTALS ROW AT BOTTOM (YÊU CẦU BẮT BUỘC: TỔNG DOANH SỐ CUỐI FILE)
        ws.write(row, 0, '', fmt['total_label'])
        ws.write(row, 1, '', fmt['total_label'])
        ws.write(row, 2, 'TỔNG CỘNG DOANH SỐ (TOTAL PIPELINE):', fmt['total_label'])
        ws.write(row, 3, '', fmt['total_label'])
        ws.write(row, 4, '', fmt['total_label'])
        ws.write(row, 5, '', fmt['total_label'])
        ws.write(row, 6, f"{len(leads)} cơ hội", fmt['total_label'])

        if data_end_row >= header_row + 1:
            # Excel SUM formulas
            ws.write_formula(row, 7, f'=SUM(H{header_row + 2}:H{data_end_row + 1})', fmt['total_curr'])
            ws.write_formula(row, 8, f'=AVERAGE(I{header_row + 2}:I{data_end_row + 1})', fmt['total_pct'])
            ws.write_formula(row, 9, f'=SUM(J{header_row + 2}:J{data_end_row + 1})', fmt['total_curr'])
        else:
            ws.write(row, 7, 0.0, fmt['total_curr'])
            ws.write(row, 8, 0.0, fmt['total_pct'])
            ws.write(row, 9, 0.0, fmt['total_curr'])

        ws.write(row, 10, '', fmt['total_label'])
        ws.write(row, 11, '', fmt['total_label'])
        ws.write(row, 12, '', fmt['total_label'])
        ws.write(row, 13, '', fmt['total_label'])
        ws.write(row, 14, '', fmt['total_label'])

        # AutoFilter on Table Header (Rows 6 to End)
        ws.autofilter(header_row, 0, row, len(headers) - 1)

        # Freeze Panes at Row 7 (Header row remains sticky)
        ws.freeze_panes(header_row + 1, 0)

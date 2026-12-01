# -*- coding: utf-8 -*-
import base64
import logging
from odoo import api, fields, models, _
from odoo.exceptions import UserError, ValidationError

_logger = logging.getLogger(__name__)

class MeetingEvaluation(models.Model):
    _name = 'meeting.evaluation'
    _inherit = ['mail.thread', 'mail.activity.mixin']
    _description = 'Phiếu Đánh Giá Tác Phong Cuộc Họp (Meeting Compliance Evaluation)'
    _order = 'meeting_date desc, id desc'

    name = fields.Char(string='Mã Đánh Giá', required=True, copy=False, readonly=True, default=lambda self: _('Mới'), index=True)
    meeting_title = fields.Char(string='Tiêu Đề Cuộc Họp', required=True, tracking=True)
    meeting_date = fields.Datetime(string='Thời Gian Họp', default=fields.Datetime.now, required=True, tracking=True)
    meeting_url = fields.Char(string='Link Cuộc Họp / Bản Ghi (YouTube/Meet)', tracking=True, help='URL Google Meet, Zoom, MS Teams hoặc video ghi hình (VD: https://youtu.be/WjeUjwsmKck)')
    meeting_type = fields.Selection([
        ('online', 'Họp trực tuyến (Google Meet / Zoom / Teams)'),
        ('offline', 'Họp trực tiếp (Văn phòng / Sự kiện / Triển lãm)'),
    ], string='Hình Thức Họp', default='online', required=True)

    employee_id = fields.Many2one('hr.employee', string='Nhân Viên Tham Gia / Chủ Trì', required=True, tracking=True, index=True)
    department_id = fields.Many2one('hr.department', string='Phòng Ban', related='employee_id.department_id', store=True, readonly=True)
    partner_id = fields.Many2one('res.partner', string='Đối Tác / Khách Hàng', tracking=True)
    calendar_event_id = fields.Many2one('calendar.event', string='Lịch Họp Liên Kết', index=True)

    evaluator_id = fields.Many2one('res.users', string='Người Đánh Giá / Giám Sát', default=lambda self: self.env.user, required=True, tracking=True)
    evaluation_date = fields.Date(string='Ngày Đánh Giá', default=fields.Date.context_today, required=True)
    evaluation_method = fields.Selection([
        ('ai_vision', 'AI Computer Vision (Tự động phân tích ảnh/video)'),
        ('manual', 'Đánh giá thủ công (Manual Evaluation)'),
        ('hybrid', 'AI gợi ý + Người giám sát xác nhận'),
    ], string='Phương Thức Đánh Giá', default='ai_vision', required=True)

    state = fields.Selection([
        ('draft', 'Dự thảo (Draft)'),
        ('evaluated', 'Đã chấm điểm (Evaluated)'),
        ('confirmed', 'Đã duyệt (Confirmed)'),
        ('appealed', 'Đang khiếu nại (Appealed)'),
        ('closed', 'Hoàn tất (Closed)'),
    ], string='Trạng Thái', default='draft', tracking=True, index=True)

    # 4 Quick Criteria Summary Fields
    has_uniform = fields.Selection([
        ('compliant', 'Đạt chuẩn (Áo polo đỏ Saigon Trade) [25đ]'),
        ('partial', 'Một phần (Áo có cổ khác màu / Áo khoác ngoài) [10đ]'),
        ('non_compliant', 'Không đạt (Không áo đồng phục) [0đ]'),
    ], string='Tiêu chí Đồng Phục', default='non_compliant', tracking=True)
    uniform_score = fields.Float(string='Điểm Đồng Phục', default=0.0)
    uniform_notes = fields.Text(string='Nhận xét Đồng phục')

    has_badge = fields.Selection([
        ('compliant', 'Đạt chuẩn (Có đeo dây thẻ và bảng tên SGT) [25đ]'),
        ('non_compliant', 'Không đạt (Không đeo thẻ nhân viên) [0đ]'),
    ], string='Tiêu chí Thẻ Đeo', default='non_compliant', tracking=True)
    badge_score = fields.Float(string='Điểm Thẻ Đeo', default=0.0)
    badge_notes = fields.Text(string='Nhận xét Thẻ đeo')

    has_logo = fields.Selection([
        ('compliant', 'Đạt chuẩn (Logo SGT rõ nét trên áo / nền / slide) [25đ]'),
        ('partial', 'Một phần (Logo nhỏ / mờ / bị che khuất) [15đ]'),
        ('non_compliant', 'Không đạt (Không nhận diện được logo SGT) [0đ]'),
    ], string='Tiêu chí Logo SGT', default='non_compliant', tracking=True)
    logo_score = fields.Float(string='Điểm Logo SGT', default=0.0)
    logo_notes = fields.Text(string='Nhận xét Logo')

    has_background = fields.Selection([
        ('compliant', 'Đạt chuẩn (Virtual Background SGT chuẩn màu đỏ) [25đ]'),
        ('partial', 'Một phần (Background làm mờ hoặc phòng họp trung tính) [10đ]'),
        ('non_compliant', 'Không đạt (Khung cảnh riêng tư bừa bãi / không chuẩn) [0đ]'),
    ], string='Tiêu chí Background', default='non_compliant', tracking=True)
    background_score = fields.Float(string='Điểm Background', default=0.0)
    background_notes = fields.Text(string='Nhận xét Background')

    # Aggregated Scores & Rating
    total_score = fields.Float(string='Tổng Điểm', compute='_compute_scores', store=True, tracking=True)
    max_score = fields.Float(string='Điểm Tối Đa', default=100.0)
    compliance_rate = fields.Float(string='Tỷ Lệ Tuân Thủ (%)', compute='_compute_scores', store=True)
    
    rating = fields.Selection([
        ('excellent', 'Xuất sắc (90 - 100đ): Chuẩn tác phong SGT'),
        ('pass', 'Đạt chuẩn (70 - 89đ): Đạt yêu cầu quy chế'),
        ('warning', 'Cần cải thiện (50 - 69đ): Nhắc nhở vi phạm'),
        ('fail', 'Không đạt (< 50đ): Vi phạm nghiêm trọng tác phong'),
    ], string='Xếp Loại Tác Phong', compute='_compute_scores', store=True, tracking=True)

    rating_badge_color = fields.Char(string='Màu Badge Xếp Loại', compute='_compute_scores')

    # Screenshots & Detail lines
    screenshot_ids = fields.One2many('meeting.evaluation.screenshot', 'evaluation_id', string='Ảnh Bằng Chứng Cuộc Họp')
    screenshot_count = fields.Integer(string='Số Lượng Ảnh Bằng Chứng', compute='_compute_screenshot_count')
    representative_image = fields.Binary(string='Ảnh Đại Diện Bằng Chứng', compute='_compute_representative_image', store=True)

    line_ids = fields.One2many('meeting.evaluation.line', 'evaluation_id', string='Chi Tiết Bảng Điểm 4 Tiêu Chí')

    ai_summary = fields.Text(string='Tóm Tắt Phân Tích Của AI / Giám Sát')
    recommendations = fields.Text(string='Khuyến Nghị Cải Thiện Cho Nhân Viên')
    appeal_reason = fields.Text(string='Lý Do Khiếu Nại (Nếu có)', tracking=True)
    notes = fields.Html(string='Ghi Chú Bổ Sung')

    def action_view_screenshots(self):
        self.ensure_one()
        return {
            'name': _('Ảnh Bằng Chứng Cuộc Họp'),
            'type': 'ir.actions.act_window',
            'res_model': 'meeting.evaluation.screenshot',
            'view_mode': 'kanban,list,form',
            'domain': [('evaluation_id', '=', self.id)],
            'context': {'default_evaluation_id': self.id},
        }

    def action_open_scoring_details(self):
        self.ensure_one()
        return {
            'name': _('Chi Tiết Bảng Điểm 4 Tiêu Chí'),
            'type': 'ir.actions.act_window',
            'res_model': 'meeting.evaluation.line',
            'view_mode': 'list,form',
            'domain': [('evaluation_id', '=', self.id)],
            'context': {'default_evaluation_id': self.id},
        }

    @api.model
    def default_get(self, fields_list):
        res = super(MeetingEvaluation, self).default_get(fields_list)
        if 'employee_id' in fields_list and not res.get('employee_id'):
            emp = self.env['hr.employee'].search([('user_id', '=', self.env.uid)], limit=1)
            if emp:
                res['employee_id'] = emp.id
        if 'meeting_title' in fields_list and not res.get('meeting_title'):
            res['meeting_title'] = _('Buổi họp B2B - Tiếp đón đối tác')
        if 'line_ids' in fields_list and not res.get('line_ids'):
            res['line_ids'] = [
                (0, 0, {
                    'criterion_type': 'uniform',
                    'name': '1. Đồng phục công ty (Company Uniform)',
                    'standard_requirement': 'Áo polo đỏ đồng phục chuẩn Saigon Trade có cổ bẻ, logo thêu ngực trái.',
                    'status': 'non_compliant',
                    'score': 0.0,
                    'max_score': 25.0,
                    'sequence': 10,
                }),
                (0, 0, {
                    'criterion_type': 'badge',
                    'name': '2. Thẻ đeo nhân viên (Employee Badge / Lanyard)',
                    'standard_requirement': 'Dây đeo cổ và bảng tên định danh nhân viên SGT trước ngực.',
                    'status': 'non_compliant',
                    'score': 0.0,
                    'max_score': 25.0,
                    'sequence': 20,
                }),
                (0, 0, {
                    'criterion_type': 'logo',
                    'name': '3. Logo công ty (Company Logo Presence)',
                    'standard_requirement': 'Biểu tượng logo Saigon Trade xuất hiện rõ ràng trên áo, phông nền hoặc slide.',
                    'status': 'non_compliant',
                    'score': 0.0,
                    'max_score': 25.0,
                    'sequence': 30,
                }),
                (0, 0, {
                    'criterion_type': 'background',
                    'name': '4. Background công ty (Company Background)',
                    'standard_requirement': 'Virtual Background màu đỏ chuẩn Saigon Trade hoặc phòng họp chuyên nghiệp.',
                    'status': 'non_compliant',
                    'score': 0.0,
                    'max_score': 25.0,
                    'sequence': 40,
                }),
            ]
        return res

    @api.model_create_multi
    def create(self, vals_list):
        if isinstance(vals_list, dict):
            vals_list = [vals_list]
        for vals in vals_list:
            if isinstance(vals, dict) and vals.get('name', _('Mới')) == _('Mới'):
                vals['name'] = self.env['ir.sequence'].next_by_code('meeting.evaluation') or _('Mới')
        res = super(MeetingEvaluation, self).create(vals_list)
        res._sync_quick_fields_to_lines()
        return res

    def write(self, vals):
        res = super(MeetingEvaluation, self).write(vals)
        # Avoid recursion when lines themselves trigger write
        if not self.env.context.get('skip_sync_lines'):
            quick_keys = {'has_uniform', 'uniform_score', 'has_badge', 'badge_score', 
                          'has_logo', 'logo_score', 'has_background', 'background_score'}
            if quick_keys.intersection(vals.keys()):
                self._sync_quick_fields_to_lines()
        return res

    @api.depends('line_ids.score', 'line_ids.max_score', 'uniform_score', 'badge_score', 'logo_score', 'background_score')
    def _compute_scores(self):
        for rec in self:
            if rec.line_ids:
                total = sum(rec.line_ids.mapped('score'))
                max_s = sum(rec.line_ids.mapped('max_score')) or 100.0
            else:
                total = rec.uniform_score + rec.badge_score + rec.logo_score + rec.background_score
                max_s = 100.0

            rec.total_score = round(total, 1)
            rec.max_score = max_s
            rate = (total / max_s * 100.0) if max_s > 0 else 0.0
            rec.compliance_rate = round(rate, 1)

            if rate >= 90.0:
                rec.rating = 'excellent'
                rec.rating_badge_color = 'success'
            elif rate >= 70.0:
                rec.rating = 'pass'
                rec.rating_badge_color = 'info'
            elif rate >= 50.0:
                rec.rating = 'warning'
                rec.rating_badge_color = 'warning'
            else:
                rec.rating = 'fail'
                rec.rating_badge_color = 'danger'

    @api.depends('screenshot_ids.image')
    def _compute_representative_image(self):
        for rec in self:
            if rec.screenshot_ids:
                rec.representative_image = rec.screenshot_ids[0].image
            else:
                rec.representative_image = False

    @api.depends('screenshot_ids')
    def _compute_screenshot_count(self):
        for rec in self:
            rec.screenshot_count = len(rec.screenshot_ids)

    def _sync_quick_fields_to_lines(self):
        """Ensures that the 4 standardized evaluation lines stay synchronized."""
        for rec in self:
            if not rec.id:
                continue
            criteria_defs = [
                ('uniform', '1. Đồng phục công ty (Company Uniform)', rec.has_uniform, rec.uniform_score, rec.uniform_notes,
                 'Áo polo đỏ đồng phục chuẩn Saigon Trade có cổ bẻ, logo thêu ngực trái.'),
                ('badge', '2. Thẻ đeo nhân viên (Employee Badge / Lanyard)', rec.has_badge, rec.badge_score, rec.badge_notes,
                 'Dây đeo cổ và bảng tên định danh nhân viên SGT trước ngực.'),
                ('logo', '3. Logo công ty (Company Logo Presence)', rec.has_logo, rec.logo_score, rec.logo_notes,
                 'Biểu tượng logo Saigon Trade xuất hiện rõ ràng trên áo, phông nền hoặc slide.'),
                ('background', '4. Background công ty (Company Background)', rec.has_background, rec.background_score, rec.background_notes,
                 'Virtual Background màu đỏ chuẩn Saigon Trade hoặc phòng họp chuyên nghiệp.')
            ]
            existing_lines = {l.criterion_type: l for l in rec.line_ids}
            for code, name, status, score, notes, req in criteria_defs:
                status_map = {
                    'compliant': 'compliant',
                    'partial': 'partial',
                    'non_compliant': 'non_compliant'
                }
                mapped_status = status_map.get(status, 'non_compliant')
                if code in existing_lines:
                    existing_lines[code].with_context(skip_sync_lines=True).write({
                        'status': mapped_status,
                        'score': score,
                        'notes': notes or '',
                        'standard_requirement': req,
                    })
                else:
                    self.env['meeting.evaluation.line'].with_context(skip_sync_lines=True).create({
                        'evaluation_id': rec.id,
                        'criterion_type': code,
                        'name': name,
                        'standard_requirement': req,
                        'status': mapped_status,
                        'max_score': 25.0,
                        'score': score,
                        'notes': notes or '',
                    })

    @api.onchange('has_uniform')
    def _onchange_has_uniform(self):
        if self.has_uniform == 'compliant':
            self.uniform_score = 25.0
            self.uniform_notes = _('Đạt chuẩn: Nhân viên mặc đúng áo Polo đồng phục đỏ Saigon Trade, cổ bẻ lịch sự.')
        elif self.has_uniform == 'partial':
            self.uniform_score = 10.0
            self.uniform_notes = _('Đạt một phần: Mặc áo có cổ nhưng không phải áo đồng phục đỏ SGT (áo trắng/xám).')
        else:
            self.uniform_score = 0.0
            self.uniform_notes = _('Không đạt: Không mặc áo đồng phục công ty theo quy định.')

    @api.onchange('has_badge')
    def _onchange_has_badge(self):
        if self.has_badge == 'compliant':
            self.badge_score = 25.0
            self.badge_notes = _('Đạt chuẩn: Có đeo dây thẻ nhân viên và bảng tên chức danh Saigon Trade trước ngực.')
        else:
            self.badge_score = 0.0
            self.badge_notes = _('Không đạt: Không đeo thẻ nhân viên trong suốt thời gian diễn ra cuộc họp.')

    @api.onchange('has_logo')
    def _onchange_has_logo(self):
        if self.has_logo == 'compliant':
            self.logo_score = 25.0
            self.logo_notes = _('Đạt chuẩn: Logo Saigon Trade hiển thị sắc nét trên áo, virtual background và slide thuyết trình.')
        elif self.has_logo == 'partial':
            self.logo_score = 15.0
            self.logo_notes = _('Đạt một phần: Có logo công ty nhưng bị che khuất hoặc độ phân giải thấp.')
        else:
            self.logo_score = 0.0
            self.logo_notes = _('Không đạt: Hoàn toàn không nhận diện được logo Saigon Trade.')

    @api.onchange('has_background')
    def _onchange_has_background(self):
        if self.has_background == 'compliant':
            self.background_score = 25.0
            self.background_notes = _('Đạt chuẩn: Sử dụng đúng Virtual Background đỏ thương hiệu Saigon Trade (Landmark 81 & Bitexco).')
        elif self.has_background == 'partial':
            self.background_score = 10.0
            self.background_notes = _('Đạt một phần: Sử dụng phông nền làm mờ (blur) hoặc phòng họp trung tính, thiếu nhận diện thương hiệu.')
        else:
            self.background_score = 0.0
            self.background_notes = _('Không đạt: Background riêng tư, lộn xộn hoặc vi phạm quy định hình ảnh công ty.')

    # Workflow Actions
    def action_extract_video_frames(self):
        """Extracts representative frames from meeting_url (YouTube / direct link) and classifies participants."""
        self.ensure_one()
        if not self.meeting_url:
            raise UserError(_("Vui lòng nhập Link Cuộc Họp / Bản Ghi (YouTube/Meet) trước khi trích xuất ảnh."))
        from ..utils.video_processor import extract_frames_from_url
        frames = extract_frames_from_url(self.meeting_url)
        if not frames:
            raise UserError(_("Không thể trích xuất khung hình từ link video này. Vui lòng kiểm tra lại URL."))
        
        # 1. Update Meeting Info if detected from metadata
        meta = frames[0].get('metadata', {}) if frames else {}
        vals_to_update = {}
        
        # Update meeting title if default or generic
        video_title = meta.get('title')
        if video_title and (not self.meeting_title or 'tiếp đón đối tác' in self.meeting_title.lower() or 'bản ghi' in self.meeting_title.lower() or self.meeting_title == _('Mới')):
            vals_to_update['meeting_title'] = f"Bản ghi Google Meet: {video_title}"
            
        # Auto-detect Employee name
        emp_hint = meta.get('employee_hint')
        if emp_hint:
            emp = self.env['hr.employee'].search([('name', 'ilike', emp_hint)], limit=1)
            if emp:
                vals_to_update['employee_id'] = emp.id

        # Auto-detect Partner
        company_name = meta.get('company_name')
        partner_hint = meta.get('partner_hint') or company_name
        if partner_hint:
            partner = False
            if company_name:
                partner = self.env['res.partner'].search([('name', 'ilike', company_name)], limit=1)
            if not partner:
                partner = self.env['res.partner'].search([('name', 'ilike', partner_hint)], limit=1)
            if not partner and (company_name or partner_hint):
                partner = self.env['res.partner'].create({
                    'name': partner_hint,
                    'is_company': True,
                    'comment': f"Đối tác quốc tế tham gia phiên kết nối B2B với Saigon Trade: {video_title or ''}",
                })
            if partner:
                vals_to_update['partner_id'] = partner.id

        if vals_to_update:
            self.write(vals_to_update)

        # 2. Clear old screenshots to prevent duplication
        if self.screenshot_ids:
            self.screenshot_ids.unlink()

        # 3. Create classified screenshots (Employee vs Partner)
        emp_count = 0
        partner_count = 0
        for f in frames:
            b64_img = base64.b64encode(f['image_bytes']).decode('utf-8')
            ptype = f.get('participant_type', 'employee')
            pname = f.get('person_name', '')
            if ptype == 'employee':
                emp_count += 1
                if self.employee_id and not pname:
                    pname = self.employee_id.name
            else:
                partner_count += 1
                if self.partner_id and not pname:
                    pname = self.partner_id.name

            self.env['meeting.evaluation.screenshot'].create({
                'evaluation_id': self.id,
                'name': f['name'],
                'timestamp_sec': f['timestamp_sec'],
                'image': b64_img,
                'image_filename': f"frame_{f['timestamp_sec']}s.jpg",
                'participant_type': ptype,
                'person_name': pname,
                'is_evaluated': f.get('is_evaluated', ptype == 'employee'),
                'detected_uniform': f.get('detected_uniform', False),
                'detected_badge': f.get('detected_badge', False),
                'detected_logo': f.get('detected_logo', False),
                'detected_background': f.get('detected_background', False),
                'ai_detection_notes': f.get('ai_detection_notes', ''),
            })

        self.message_post(body=_(
            "<b>🎬 Đã trích xuất &amp; phân tách đối tượng từ video:</b> %s<br/>"
            "• 👤 <b>Nhân viên Saigon Trade:</b> %s (%d ảnh chụp tác phong)<br/>"
            "• 🤝 <b>Khách hàng / Đối tác:</b> %s (%d ảnh tham dự)"
        ) % (
            self.meeting_url,
            self.employee_id.name if self.employee_id else 'Chưa xác định',
            emp_count,
            self.partner_id.name if self.partner_id else 'Khách hàng',
            partner_count
        ))
        return True

    def action_split_grid_tiles(self):
        """
        Decomposes multi-participant Google Meet / Zoom grid screenshots into individual
        attendee tiles, categorizing employees vs guests/customers.
        """
        self.ensure_one()
        from ..utils.grid_decomposer import is_meet_grid_image, decompose_meet_grid
        
        grid_screenshots = []
        for sc in self.screenshot_ids:
            if sc.image:
                raw_bytes = base64.b64decode(sc.image)
                if is_meet_grid_image(raw_bytes):
                    grid_screenshots.append((sc, raw_bytes))

        if not grid_screenshots:
            raise UserError(_("Không tìm thấy ảnh lưới cuộc họp nhiều người trong danh sách ảnh bằng chứng."))

        total_extracted = 0
        emp_names = []
        partner_names = []
        for old_sc, raw_bytes in grid_screenshots:
            tiles = decompose_meet_grid(raw_bytes)
            if tiles:
                # Remove the combined raw screenshot
                old_sc.unlink()
                for t in tiles:
                    b64_img = base64.b64encode(t['image_bytes']).decode('utf-8')
                    if t['participant_type'] == 'employee':
                        emp_names.append(t['person_name'])
                    elif t['participant_type'] == 'partner':
                        partner_names.append(t['person_name'])
                    self.env['meeting.evaluation.screenshot'].create({
                        'evaluation_id': self.id,
                        'name': t['name'],
                        'timestamp_sec': t.get('timestamp_sec', 0),
                        'image': b64_img,
                        'image_filename': f"tile_{t['person_name'][:15]}.jpg",
                        'participant_type': t['participant_type'],
                        'person_name': t['person_name'],
                        'is_evaluated': t['is_evaluated'],
                        'detected_uniform': t['detected_uniform'],
                        'detected_badge': t['detected_badge'],
                        'detected_logo': t['detected_logo'],
                        'detected_background': t['detected_background'],
                        'ai_detection_notes': t['ai_detection_notes'],
                    })
                    total_extracted += 1

        # Auto-link employee & partner if found
        vals = {}
        thuong_tan = self.env['hr.employee'].search([('name', 'ilike', 'Thương Tần')], limit=1)
        if thuong_tan:
            vals['employee_id'] = thuong_tan.id
        heyo = self.env['res.partner'].search([('name', 'ilike', 'HEYO')], limit=1)
        if heyo:
            vals['partner_id'] = heyo.id
        if vals:
            self.write(vals)

        self.message_post(body=_(
            "<b>🔍 Đã tự động bóc tách lưới cuộc họp thành %d ô người tham gia:</b><br/>"
            "• 👤 <b>Nhân viên SGT:</b> %s<br/>"
            "• 🤝 <b>Khách hàng / Đối tác:</b> %s"
        ) % (
            total_extracted,
            ", ".join(set(emp_names)) or 'Đã phân tách',
            ", ".join(set(partner_names)) or 'Đã phân tách'
        ))
        return True

    def action_ai_evaluate(self):
        """Trigger AI Vision analysis on attached screenshots or video frames."""
        self.ensure_one()
        # If no screenshots attached yet, attempt to auto-extract from meeting_url!
        if not self.screenshot_ids and self.meeting_url:
            self.action_extract_video_frames()

        # Check if any screenshot is a grid view, if so auto-decompose it first!
        from ..utils.grid_decomposer import is_meet_grid_image
        has_grid = any(sc.image and is_meet_grid_image(base64.b64decode(sc.image)) for sc in self.screenshot_ids)
        if has_grid:
            self.action_split_grid_tiles()

        from ..utils.ai_vision_evaluator import evaluate_meeting_record
        result = evaluate_meeting_record(self)
        
        self.write({
            'state': 'evaluated',
            'has_uniform': result.get('has_uniform', self.has_uniform),
            'uniform_score': result.get('uniform_score', self.uniform_score),
            'uniform_notes': result.get('uniform_notes', self.uniform_notes),

            'has_badge': result.get('has_badge', self.has_badge),
            'badge_score': result.get('badge_score', self.badge_score),
            'badge_notes': result.get('badge_notes', self.badge_notes),

            'has_logo': result.get('has_logo', self.has_logo),
            'logo_score': result.get('logo_score', self.logo_score),
            'logo_notes': result.get('logo_notes', self.logo_notes),

            'has_background': result.get('has_background', self.has_background),
            'background_score': result.get('background_score', self.background_score),
            'background_notes': result.get('background_notes', self.background_notes),

            'ai_summary': result.get('ai_summary', self.ai_summary),
            'recommendations': result.get('recommendations', self.recommendations),
        })

        self.message_post(
            body=_("<b>Đã hoàn thành Chấm điểm AI Vision!</b><br/>"
                   "Tổng điểm: <b>%s/100</b> (Xếp loại: <b>%s</b>)<br/>"
                   "Ghi chú AI: %s") % (self.total_score, self.rating, self.ai_summary or 'Chấm điểm tự động hoàn tất.'),
            message_type='notification'
        )
        return True

    def action_confirm(self):
        self.ensure_one()
        self.write({'state': 'confirmed'})
        self.message_post(body=_("Phiếu đánh giá tác phong cuộc họp đã được Ban Giám sát phê duyệt chính thức."))
        return True

    def action_appeal(self):
        self.ensure_one()
        self.write({'state': 'appealed'})
        return True

    def action_reset_draft(self):
        self.ensure_one()
        self.write({'state': 'draft'})
        return True

    def action_close(self):
        self.ensure_one()
        self.write({'state': 'closed'})
        return True

    def action_print_pdf(self):
        self.ensure_one()
        return self.env.ref('sgt_meeting_evaluation.action_report_meeting_evaluation').report_action(self)

# -*- coding: utf-8 -*-
from odoo import models, fields, api
from odoo.exceptions import ValidationError
from datetime import date
import json

MARITAL_SELECTION = [
    ('single', 'Single'),
    ('married', 'Married'),
    ('cohabitant', 'Legal Cohabitant'),
    ('widower', 'Widower'),
    ('divorced', 'Divorced'),
]

CERTIFICATE_SELECTION = [
    ('graduate', 'Graduate'),
    ('bachelor', 'Bachelor'),
    ('master', 'Master'),
    ('doctor', 'Doctor'),
    ('other', 'Other'),
]

CURRENT_STATUS_SELECTION = [
    ('active', 'Active'), ('nghiviec', 'Nghỉ việc'), ('fail', 'Fail'),
    ('khongnhanviec', 'Không nhận việc'), ('hdctv', 'HĐCTV'), ('hdld', 'HĐLĐ'),
    ('choreview', 'Chờ review'), ('done', 'Done'), ('taikihdld', 'Tái kí HĐLĐ')
]

HEADCOUNT_SELECTION = [
    ('fulltime', 'Fulltime'), ('parttime', 'Parttime'), ('tts_fulltime', 'TTS - Fulltime'),
    ('tts_parttime', 'TTS - Parttime'), ('partnership', 'Partnership'), ('ctv', 'CTV')
]

CTV_LP_SELECTION = [
    ('cv', '1.CV'), ('training', '2.Training'), ('phongvan', '3.Phỏng vấn'),
    ('hocviec', '4.Học việc (2 ca)'), ('ready', '5.Ready'), ('activefirst', '6.Tham gia meeting')
]

CONTACT_STATUS_SELECTION = [
    ('dalienhe', 'Đã liên hệ'), ('chualienhe', 'Chưa liên hệ'), ('kolienlacdc', 'Không liên lạc được')
]

RELATIONSHIP_SELECTION = [
    ('bo', 'Bố'), ('me', 'Mẹ'), ('ong', 'Ông'), ('ba', 'Bà'), ('anh', 'Anh'), ('chi', 'Chị'), ('khac', 'Khác')
]


class HrmEmployee(models.Model):
    _name = 'hrm.employee'
    _inherit = ['mail.thread', 'mail.activity.mixin']
    _description = 'HRM Employee'
    _order = 'id desc'

    name = fields.Char(string='Full Name', required=True, tracking=True)
    employee_code = fields.Char(string='Employee Code', tracking=True)
    birthday = fields.Date(string='Date of Birth', tracking=True)
    phone = fields.Char(string='Phone', tracking=True)
    email = fields.Char(string='Email', tracking=True)
    gender = fields.Selection([
        ('male', 'Male'),
        ('female', 'Female'),
        ('other', 'Other')
    ], string='Gender', tracking=True)
    department = fields.Char(string='Department', tracking=True)
    job_position = fields.Char(string='Job Position', tracking=True)
    job_title = fields.Char(string='Job Title', tracking=True)
    probation_date = fields.Date(string='Probation Date', tracking=True)
    temporary_address = fields.Char(string='Temporary Address')
    permanent_address = fields.Char(string='Permanent Address')
    address = fields.Char(string='Address (Deprecated)')
    identification_id = fields.Char(string='Citizen ID', tracking=True)
    id_issue_date = fields.Date(string='ID Issue Date')
    id_issue_place = fields.Char(string='ID Issue Place')
    resignation_date = fields.Date(string='Resignation Date', tracking=True)
    applied_date = fields.Date(
        string='Applied Date',
        default=fields.Date.today,
        tracking=True,
        help='The date this candidate was registered.'
    )
    stage_change_date = fields.Date(
        string='Stage Change Date',
        default=fields.Date.today,
        tracking=True,
        help='The date when the candidate entered the current stage.'
    )
    days_elapsed = fields.Integer(
        string='Days Elapsed',
        compute='_compute_days_elapsed',
        store=False,
        help='Number of days since entering the current stage.'
    )
    urgency_color = fields.Char(
        string='Urgency Color',
        compute='_compute_urgency_color',
        store=False,
        help='Kanban card border color based on deadline config thresholds.'
    )

    stage_id = fields.Many2one(
        comodel_name='hrm.stage',
        string='Stage',
        default=lambda self: self._default_stage_id(),
        group_expand='_read_group_stage_ids',
        tracking=True,
        index=True
    )

    is_loss = fields.Boolean(string='Is Loss Stage', compute='_compute_is_loss', store=True)
    stage_color = fields.Char(string='Stage Color', compute='_compute_stage_color', store=True)
    active = fields.Boolean(string='Active', default=True)
    loss_reason = fields.Text(string='Loss Reason', help='Reason for transitioning to the Loss stage')

    hr_employee_id = fields.Many2one('hr.employee', string='Related HR Employee', readonly=True)
    show_create_employee_btn = fields.Boolean(compute='_compute_show_create_employee_btn')
    employee_id_num = fields.Integer(string='Employee ID', readonly=True)
    school = fields.Char(string='School / University', tracking=True)
    stage_history = fields.Text(string='Stage History JSON', default='{}')

    # ==================== Legal & Personal (Employee Standard) ====================
    legal_name = fields.Char(string='Legal Name', tracking=True)
    place_of_birth = fields.Char(string='Place of Birth')
    country_of_birth = fields.Many2one('res.country', string='Country of Birth')
    country_id = fields.Many2one('res.country', string='Nationality (Country)')
    nationality = fields.Many2one(
        'res.country',
        string='Nationality (Country)',
        compute='_compute_nationality',
        inverse='_inverse_nationality',
        store=True
    )
    passport_id = fields.Char(string='Passport No')
    passport_no = fields.Char(
        string='Passport No',
        compute='_compute_passport_no',
        inverse='_inverse_passport_no',
        store=True
    )
    ssnid = fields.Char(
        string='SSN No',
        compute='_compute_ssnid',
        inverse='_inverse_ssnid',
        store=True
    )

    # ==================== Family & Education (Employee Standard) ====================
    marital = fields.Selection(MARITAL_SELECTION, string='Marital Status')
    marital_status = fields.Selection(
        MARITAL_SELECTION,
        string='Marital Status',
        compute='_compute_marital_status',
        inverse='_inverse_marital_status',
        store=True
    )
    spouse_complete_name = fields.Char(string='Spouse Complete Name')
    spouse_birthdate = fields.Date(string='Spouse Birthdate')
    children = fields.Integer(string='Dependent Children', default=0)
    dependent_children = fields.Integer(
        string='Dependent Children',
        compute='_compute_dependent_children',
        inverse='_inverse_dependent_children',
        store=True
    )
    certificate = fields.Selection(CERTIFICATE_SELECTION, string='Certificate Level')
    certificate_level = fields.Selection(
        CERTIFICATE_SELECTION,
        string='Certificate Level',
        compute='_compute_certificate_level',
        inverse='_inverse_certificate_level',
        store=True
    )
    field_of_study = fields.Char(string='Field of Study')
    study_field = fields.Char(
        string='Field of Study',
        compute='_compute_study_field',
        inverse='_inverse_study_field',
        store=True
    )
    skills = fields.Text(string='Skills')
    experience = fields.Text(string='Work Experience')

    # ==================== Emergency & Work Permit (Employee Standard) ====================
    emergency_contact = fields.Char(string='Emergency Contact')
    emergency_phone = fields.Char(string='Emergency Phone')
    visa_no = fields.Char(string='Visa No')
    permit_no = fields.Char(string='Work Permit No')
    visa_expire = fields.Date(string='Visa Expiration Date')
    work_permit_expiration_date = fields.Date(string='Work Permit Expiration Date')

    # ==================== Private Address & Distance (Employee Standard) ====================
    private_email = fields.Char(string='Private Email')
    private_phone = fields.Char(string='Private Phone')
    private_street = fields.Char(string='Private Street')
    private_street2 = fields.Char(string='Private Street 2')
    private_city = fields.Char(string='Private City')
    private_state_id = fields.Many2one('res.country.state', string='Private State')
    private_zip = fields.Char(string='Private ZIP')
    private_country_id = fields.Many2one('res.country', string='Private Country')
    km_home_work = fields.Integer(string='Home-Work Distance', default=0)
    home_work_distance = fields.Integer(
        string='Home-Work Distance',
        compute='_compute_home_work_distance',
        inverse='_inverse_home_work_distance',
        store=True
    )

    # ==================== SGT HR ====================
    x_emp_code = fields.Char(string='Mã NV')
    x_join_date = fields.Date(string='Ngày vào')
    x_probation_pass_date = fields.Date(string='Ngày pass thử việc')
    x_leave_date = fields.Date(string='Ngày thôi việc (SGT)')
    x_current_status = fields.Char(string='Current Status (raw)')
    x_current_status_list = fields.Selection(CURRENT_STATUS_SELECTION, string='Trạng thái hiện tại')
    x_headcount = fields.Char(string='Headcount (raw)')
    x_headcount_list = fields.Selection(HEADCOUNT_SELECTION, string='Headcount')
    x_ctv_lp_status = fields.Selection(CTV_LP_SELECTION, string='Trạng thái CTV LP')
    x_hrd_responsible = fields.Char(string='HR phụ trách')
    x_private_email = fields.Char(string='Email cá nhân (SGT)')
    x_hometown = fields.Char(string='Quê quán (SGT)')
    x_id_issue_place = fields.Char(string='Nơi cấp CMND/CCCD (SGT)')
    x_permanent_address = fields.Text(string='Địa chỉ thường trú (SGT)')
    x_temporary_address = fields.Text(string='Địa chỉ tạm trú (SGT)')
    x_household_book_no = fields.Char(string='Sổ hộ khẩu (SGT)')
    x_household_head_name = fields.Char(string='Chủ hộ (SGT)')
    x_household_head_birthday = fields.Date(string='Sinh nhật chủ hộ (SGT)')
    x_tncn_tax_code = fields.Char(string='Mã số thuế TNCN (SGT)')
    x_disc = fields.Char(string='DISC (SGT)')
    x_eq = fields.Float(string='EQ (SGT)')

    # ==================== Family / TTS ====================
    x_tts_contact_status = fields.Selection(CONTACT_STATUS_SELECTION, string='TTS trạng thái liên hệ phụ huynh')
    x_tts_contact1_name = fields.Char(string='Người liên hệ 1')
    x_tts_contact1_relationship = fields.Selection(RELATIONSHIP_SELECTION, string='Mối quan hệ 1')
    x_tts_contact1_sdt = fields.Char(string='SĐT 1')
    x_tts_contact2_name = fields.Char(string='Người liên hệ 2')
    x_tts_contact2_relationship = fields.Selection(RELATIONSHIP_SELECTION, string='Mối quan hệ 2')
    x_tts_contact2_sdt = fields.Char(string='SĐT 2')

    # ==================== Documents & Attachments (HR Documents) ====================
    doc_asset_grant_files = fields.Many2many(
        'ir.attachment', 'hrm_emp_doc_asset_grant_rel', 'emp_id', 'attachment_id',
        string='Phiếu cấp tài sản'
    )
    doc_asset_request_files = fields.Many2many(
        'ir.attachment', 'hrm_emp_doc_asset_req_rel', 'emp_id', 'attachment_id',
        string='Phiếu yêu cầu tài sản'
    )
    doc_cccd_files = fields.Many2many(
        'ir.attachment', 'hrm_emp_doc_cccd_rel', 'emp_id', 'attachment_id',
        string='CCCD (2 mặt)'
    )
    doc_cv_files = fields.Many2many(
        'ir.attachment', 'hrm_emp_doc_cv_rel', 'emp_id', 'attachment_id',
        string='CV'
    )
    doc_employee_info_files = fields.Many2many(
        'ir.attachment', 'hrm_emp_doc_emp_info_rel', 'emp_id', 'attachment_id',
        string='Phiếu thông tin nhân viên (2 mặt)'
    )
    doc_handover_minutes_files = fields.Many2many(
        'ir.attachment', 'hrm_emp_doc_handover_rel', 'emp_id', 'attachment_id',
        string='Biên Bản bàn giao hồ sơ'
    )
    doc_intern_contract_files = fields.Many2many(
        'ir.attachment', 'hrm_emp_doc_intern_rel', 'emp_id', 'attachment_id',
        string='Hợp đồng học việc (2 mặt)'
    )
    doc_nda_files = fields.Many2many(
        'ir.attachment', 'hrm_emp_doc_nda_rel', 'emp_id', 'attachment_id',
        string='Thỏa thuận bảo mật thông tin (2 mặt)'
    )
    doc_student_card_files = fields.Many2many(
        'ir.attachment', 'hrm_emp_doc_student_rel', 'emp_id', 'attachment_id',
        string='Thẻ sinh viên'
    )
    doc_syll_files = fields.Many2many(
        'ir.attachment', 'hrm_emp_doc_syll_rel', 'emp_id', 'attachment_id',
        string='Sơ yếu lý lịch (2 mặt)'
    )
    portrait_photos = fields.Many2many(
        'ir.attachment', 'hrm_emp_portrait_photos_rel', 'emp_id', 'attachment_id',
        string='Hình chân dung (nhiều ảnh)'
    )
    portrait_image = fields.Binary(string='Hình chân dung', attachment=True)
    portrait_image_name = fields.Char(string='Tên file hình chân dung')

    # ==================== Alias Computes & Inverses ====================
    @api.depends('country_id')
    def _compute_nationality(self):
        for r in self:
            r.nationality = r.country_id

    def _inverse_nationality(self):
        for r in self:
            r.country_id = r.nationality

    @api.depends('passport_id')
    def _compute_passport_no(self):
        for r in self:
            r.passport_no = r.passport_id

    def _inverse_passport_no(self):
        for r in self:
            r.passport_id = r.passport_no

    @api.depends('identification_id')
    def _compute_ssnid(self):
        for r in self:
            r.ssnid = r.identification_id

    def _inverse_ssnid(self):
        for r in self:
            r.identification_id = r.ssnid

    @api.depends('marital')
    def _compute_marital_status(self):
        for r in self:
            r.marital_status = r.marital

    def _inverse_marital_status(self):
        for r in self:
            r.marital = r.marital_status

    @api.depends('children')
    def _compute_dependent_children(self):
        for r in self:
            r.dependent_children = r.children

    def _inverse_dependent_children(self):
        for r in self:
            r.children = r.dependent_children

    @api.depends('certificate')
    def _compute_certificate_level(self):
        for r in self:
            r.certificate_level = r.certificate

    def _inverse_certificate_level(self):
        for r in self:
            r.certificate = r.certificate_level

    @api.depends('field_of_study')
    def _compute_study_field(self):
        for r in self:
            r.study_field = r.field_of_study

    def _inverse_study_field(self):
        for r in self:
            r.field_of_study = r.study_field

    @api.depends('km_home_work')
    def _compute_home_work_distance(self):
        for r in self:
            r.home_work_distance = r.km_home_work

    def _inverse_home_work_distance(self):
        for r in self:
            r.km_home_work = r.home_work_distance

    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            if vals.get('name') and not vals.get('legal_name'):
                vals['legal_name'] = vals['name']
            elif vals.get('legal_name') and not vals.get('name'):
                vals['name'] = vals['legal_name']
        return super().create(vals_list)

    @api.depends('stage_change_date')
    def _compute_days_elapsed(self):
        today = date.today()
        for record in self:
            if record.stage_change_date:
                record.days_elapsed = (today - record.stage_change_date).days
            else:
                record.days_elapsed = 0

    def _compute_urgency_color(self):
        config = self.env['hrm.deadline.config'].search([], limit=1)
        if config:
            warn_days = config.warn_days
            danger_days = config.danger_days
            color_ok = config.color_ok or '#22c55e'
            color_warn = config.color_warn or '#f59e0b'
            color_danger = config.color_danger or '#ef4444'
        else:
            warn_days, danger_days = 3, 5
            color_ok, color_warn, color_danger = '#22c55e', '#f59e0b', '#ef4444'

        for record in self:
            elapsed = record.days_elapsed
            if elapsed >= danger_days:
                record.urgency_color = color_danger
            elif elapsed >= warn_days:
                record.urgency_color = color_warn
            else:
                record.urgency_color = color_ok

    @api.depends('stage_id')
    def _compute_is_loss(self):
        for record in self:
            record.is_loss = record.stage_id.is_loss if record.stage_id else False

    @api.depends('stage_id.color_hex')
    def _compute_stage_color(self):
        for record in self:
            record.stage_color = record.stage_id.color_hex if record.stage_id and record.stage_id.color_hex else '#cbd5e1'

    @api.depends('stage_id', 'hr_employee_id')
    def _compute_show_create_employee_btn(self):
        pass_interview_stage = self.env.ref('sgt_hrm.hrm_stage_pass_interview', raise_if_not_found=False)
        for record in self:
            record.show_create_employee_btn = bool(
                pass_interview_stage
                and record.stage_id == pass_interview_stage
                and not record.hr_employee_id
            )

    def action_create_hr_employee(self):
        self.ensure_one()
        if self.hr_employee_id:
            raise ValidationError("This candidate already has a related Employee ID.")

        vals = {
            'name': self.name,
            'work_phone': self.phone,
            'work_email': self.email,
            'job_title': self.job_position or self.job_title,
            'birthday': self.birthday,
            'gender': self.gender,
            'identification_id': self.identification_id,
            'passport_id': self.passport_id,
            'marital': self.marital,
            'children': self.children,
            'certificate': self.certificate,
            'study_field': self.field_of_study or self.study_field,
            'study_school': self.school,
            'emergency_contact': self.emergency_contact,
            'emergency_phone': self.emergency_phone,
            'private_street': self.private_street,
            'private_city': self.private_city,
            'country_id': self.country_id.id if self.country_id else False,
            'country_of_birth': self.country_of_birth.id if self.country_of_birth else False,
            'place_of_birth': self.place_of_birth,
            'x_emp_code': self.x_emp_code,
            'x_join_date': self.x_join_date,
            'x_probation_pass_date': self.x_probation_pass_date,
            'x_current_status_list': self.x_current_status_list,
            'x_headcount_list': self.x_headcount_list,
            'x_leave_date': self.x_leave_date,
            'x_ctv_lp_status': self.x_ctv_lp_status,
            'x_hrd_responsible': self.x_hrd_responsible,
            'x_private_email': self.x_private_email,
            'x_hometown': self.x_hometown,
            'x_id_issue_place': self.x_id_issue_place,
            'x_permanent_address': self.x_permanent_address,
            'x_temporary_address': self.x_temporary_address,
            'x_household_book_no': self.x_household_book_no,
            'x_household_head_name': self.x_household_head_name,
            'x_household_head_birthday': self.x_household_head_birthday,
            'x_tncn_tax_code': self.x_tncn_tax_code,
            'x_disc': self.x_disc,
            'x_eq': self.x_eq,
            'x_tts_contact_status': self.x_tts_contact_status,
            'x_tts_contact1_name': self.x_tts_contact1_name,
            'x_tts_contact1_relationship': self.x_tts_contact1_relationship,
            'x_tts_contact1_sdt': self.x_tts_contact1_sdt,
            'x_tts_contact2_name': self.x_tts_contact2_name,
            'x_tts_contact2_relationship': self.x_tts_contact2_relationship,
            'x_tts_contact2_sdt': self.x_tts_contact2_sdt,
        }
        filtered_vals = {k: v for k, v in vals.items() if k in self.env['hr.employee']._fields and v}
        hr_employee = self.env['hr.employee'].create(filtered_vals)
        self.hr_employee_id = hr_employee.id
        self.employee_id_num = hr_employee.id

        return {
            'name': 'Employee Profile',
            'type': 'ir.actions.act_window',
            'res_model': 'hr.employee',
            'res_id': hr_employee.id,
            'view_mode': 'form',
            'target': 'current',
        }

    @api.model
    def _default_stage_id(self):
        """Default to the first stage with the lowest sequence"""
        stage = self.env['hrm.stage'].search([], order='sequence, id', limit=1)
        return stage.id if stage else False

    @api.model
    def _read_group_stage_ids(self, stages, domain):
        """Ensure all stages are shown as columns in Kanban view even if they have no records"""
        return self.env['hrm.stage'].search([], order='sequence, id')

    def write(self, vals):
        if vals.get('name') and 'legal_name' not in vals:
            vals['legal_name'] = vals['name']
        elif vals.get('legal_name') and 'name' not in vals:
            vals['name'] = vals['legal_name']

        if 'stage_id' in vals:
            new_stage_id = vals.get('stage_id')
            new_stage = self.env['hrm.stage'].browse(new_stage_id)

            for record in self:
                history = {}
                if record.stage_history:
                    try:
                        history = json.loads(record.stage_history)
                    except Exception:
                        history = {}

                old_stage_id_str = str(record.stage_id.id) if record.stage_id else False
                new_stage_id_str = str(new_stage_id)

                restored_date = False
                if new_stage_id_str in history:
                    restored_date = history[new_stage_id_str]

                if old_stage_id_str and record.stage_change_date:
                    history[old_stage_id_str] = fields.Date.to_string(record.stage_change_date)

                record_vals = vals.copy()
                record_vals['stage_history'] = json.dumps(history)

                if restored_date:
                    record_vals['stage_change_date'] = fields.Date.to_date(restored_date)
                else:
                    record_vals['stage_change_date'] = fields.Date.today()

                super(HrmEmployee, record).write(record_vals)

            return True

        return super(HrmEmployee, self).write(vals)

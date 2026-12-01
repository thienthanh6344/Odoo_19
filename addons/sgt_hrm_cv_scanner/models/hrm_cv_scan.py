# -*- coding: utf-8 -*-
import base64
import hashlib
import json
import logging
import re

from odoo import fields, models, _
from odoo.exceptions import UserError

from ..utils import get_scan_field_names, parse_cv_file_via_vision, parse_date
from .hrm_cv_scan_document import DOCUMENT_TYPES

_logger = logging.getLogger(__name__)

CURRENT_STATUS_SELECTION = [
    ('active', 'Active'), ('nghiviec', 'Nghỉ việc'), ('fail', 'Fail'),
    ('khongnhanviec', 'Không nhận việc'), ('hdctv', 'HĐCTV'), ('hdld', 'HĐLĐ'),
    ('choreview', 'Chờ review'), ('done', 'Done'), ('taikihdld', 'Tái kí HĐLĐ')]
HEADCOUNT_SELECTION = [
    ('fulltime', 'Fulltime'), ('parttime', 'Parttime'), ('tts_fulltime', 'TTS - Fulltime'),
    ('tts_parttime', 'TTS - Parttime'), ('partnership', 'Partnership'), ('ctv', 'CTV')]
CTV_LP_SELECTION = [
    ('cv', '1.CV'), ('training', '2.Training'), ('phongvan', '3.Phỏng vấn'),
    ('hocviec', '4.Học việc (2 ca)'), ('ready', '5.Ready'), ('activefirst', '6.Tham gia meeting')]
CONTACT_STATUS_SELECTION = [('dalienhe', 'Đã liên hệ'), ('chualienhe', 'Chưa liên hệ'), ('kolienlacdc', 'Không liên lạc được')]
RELATIONSHIP_SELECTION = [('bo', 'Bố'), ('me', 'Mẹ'), ('ong', 'Ông'), ('ba', 'Bà'), ('anh', 'Anh'), ('chi', 'Chị'), ('khac', 'Khác')]
MARITAL_SELECTION = [('single','Single'),('married','Married'),('cohabitant','Legal Cohabitant'),('widower','Widower'),('divorced','Divorced')]
CERTIFICATE_SELECTION = [('graduate','Graduate'),('bachelor','Bachelor'),('master','Master'),('doctor','Doctor'),('other','Other')]

DOC_TO_HRM_FIELD_CANDIDATES = {
    'employee_info': ['doc_employee_info_files', 'x_doc_employee_info_files'],
    'cv': ['doc_cv_files', 'x_doc_cv_files'],
    'cccd': ['doc_cccd_files', 'x_doc_cccd_files'],
    'student_card': ['doc_student_card_files', 'x_doc_student_card_files'],
    'personal_history': ['doc_syll_files', 'x_doc_syll_files'],
    'handover': ['doc_handover_minutes_files', 'x_doc_handover_minutes_files'],
    'contract': ['doc_intern_contract_files', 'x_doc_intern_contract_files'],
    'asset_request': ['doc_asset_request_files', 'x_doc_asset_request_files'],
    'asset_grant': ['doc_asset_grant_files', 'x_doc_asset_grant_files'],
    'nda': ['doc_nda_files', 'x_doc_nda_files'],
    'portrait': ['portrait_photos', 'x_portrait_photos'],
}
DOC_TO_HRM_FIELD = {k: v[0] for k, v in DOC_TO_HRM_FIELD_CANDIDATES.items()}



class HrmCvScan(models.Model):
    _name = 'hrm.cv.scan'
    _inherit = ['mail.thread', 'mail.activity.mixin']
    _description = 'HRM CV Scan'
    _order = 'id desc'

    # Legacy/core scan fields retained for compatibility.
    name = fields.Char(string='Candidate Name', tracking=True)
    employee_code = fields.Char(string='Employee Code', tracking=True)
    birthday = fields.Date(string='Date of Birth', tracking=True)
    phone = fields.Char(string='Phone Number', tracking=True)
    email = fields.Char(string='Email Address', tracking=True)
    gender = fields.Selection([('male','Male'),('female','Female'),('other','Other')], string='Gender', tracking=True)
    department = fields.Char(string='Department', tracking=True)
    job_position = fields.Char(string='Job Position', tracking=True)
    job_title = fields.Char(string='Job Title', tracking=True)
    probation_date = fields.Date(string='Probation Date', tracking=True)
    temporary_address = fields.Char(string='Temporary Address')
    permanent_address = fields.Char(string='Permanent Address')
    identification_id = fields.Char(string='Citizen ID', tracking=True)
    id_issue_date = fields.Date(string='ID Issue Date')
    id_issue_place = fields.Char(string='ID Issue Place')
    resignation_date = fields.Date(string='Resignation Date', tracking=True)
    skills = fields.Text(string='Skills')
    experience = fields.Text(string='Work Experience')
    school = fields.Char(string='School / University', tracking=True)

    cv_file = fields.Binary(string='Primary / Legacy CV File')
    cv_filename = fields.Char(string='CV File Name')
    attachment_ids = fields.Many2many('ir.attachment', string='Legacy Additional Documents')
    document_ids = fields.One2many('hrm.cv.scan.document', 'scan_id', string='Source Documents')

    state = fields.Selection([('draft','Draft'),('scanned','Scanned'),('imported','Imported')], default='draft', readonly=True, index=True)
    hrm_employee_id = fields.Many2one('hrm.employee', string='Linked HRM Candidate', readonly=True)

    # Scan audit / explainability
    scan_engine = fields.Char(string='Scan Engine', readonly=True)
    scan_summary = fields.Text(string='Scan Summary', readonly=True)
    scan_conflicts = fields.Text(string='Detected Conflicts', readonly=True)
    scan_evidence = fields.Text(string='Field Evidence JSON', readonly=True)
    scan_raw_json = fields.Text(string='Raw Scan JSON', readonly=True)
    scan_value_fields = fields.Text(string='Fields Found JSON', readonly=True)

    # Standard Employee mirrors
    private_email = fields.Char(string='Private Email')
    private_phone = fields.Char(string='Private Phone')
    legal_name = fields.Char(string='Legal Name')
    place_of_birth = fields.Char(string='Place of Birth')
    country_of_birth = fields.Many2one('res.country', string='Country of Birth')
    country_id = fields.Many2one('res.country', string='Nationality (Country)')
    nationality = fields.Many2one('res.country', string='Nationality (Country)', related='country_id', readonly=False)
    ssnid = fields.Char(string='SSN No')
    passport_id = fields.Char(string='Passport No')
    passport_no = fields.Char(string='Passport No', related='passport_id', readonly=False)
    marital = fields.Selection(MARITAL_SELECTION, string='Marital Status')
    marital_status = fields.Selection(MARITAL_SELECTION, string='Marital Status', related='marital', readonly=False)
    spouse_complete_name = fields.Char(string='Spouse Complete Name')
    spouse_birthdate = fields.Date(string='Spouse Birthdate')
    children = fields.Integer(string='Dependent Children')
    dependent_children = fields.Integer(string='Dependent Children', related='children', readonly=False)
    certificate = fields.Selection(CERTIFICATE_SELECTION, string='Certificate Level')
    certificate_level = fields.Selection(CERTIFICATE_SELECTION, string='Certificate Level', related='certificate', readonly=False)
    study_field = fields.Char(string='Field of Study')
    field_of_study = fields.Char(string='Field of Study', related='study_field', readonly=False)
    study_school = fields.Char(string='School')
    emergency_contact = fields.Char(string='Emergency Contact')
    emergency_phone = fields.Char(string='Emergency Phone')
    visa_no = fields.Char(string='Visa No')
    permit_no = fields.Char(string='Work Permit No')
    visa_expire = fields.Date(string='Visa Expiration Date')
    work_permit_expiration_date = fields.Date(string='Work Permit Expiration Date')
    private_street = fields.Char(string='Private Street')
    private_street2 = fields.Char(string='Private Street 2')
    private_city = fields.Char(string='Private City')
    private_state_id = fields.Many2one('res.country.state', string='Private State')
    private_zip = fields.Char(string='Private ZIP')
    private_country_id = fields.Many2one('res.country', string='Private Country')
    km_home_work = fields.Integer(string='Home-Work Distance')
    home_work_distance = fields.Integer(string='Home-Work Distance', related='km_home_work', readonly=False)

    # SGT custom mirrors
    x_emp_code = fields.Char(string='Mã NV')
    x_join_date = fields.Date(string='Ngày vào')
    x_probation_pass_date = fields.Date(string='Ngày pass thử việc')
    x_leave_date = fields.Date(string='Ngày thôi việc (SGT)')
    x_current_status = fields.Char(string='Current Status (raw)')
    x_current_status_list = fields.Selection(CURRENT_STATUS_SELECTION, string='Trạng thái hiện tại')
    x_headcount = fields.Char(string='Headcount (raw)')
    x_headcount_list = fields.Selection(HEADCOUNT_SELECTION, string='Headcount')
    x_ctv_lp_status = fields.Selection(CTV_LP_SELECTION, string='Trạng thái CTV LP')
    x_hrd_responsible = fields.Char(string='HRD Responsible')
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
    x_tts_contact_status = fields.Selection(CONTACT_STATUS_SELECTION, string='TTS trạng thái liên hệ phụ huynh')
    x_tts_contact1_name = fields.Char(string='Người liên hệ 1')
    x_tts_contact1_relationship = fields.Selection(RELATIONSHIP_SELECTION, string='Mối quan hệ 1')
    x_tts_contact1_sdt = fields.Char(string='SĐT 1')
    x_tts_contact2_name = fields.Char(string='Người liên hệ 2')
    x_tts_contact2_relationship = fields.Selection(RELATIONSHIP_SELECTION, string='Mối quan hệ 2')
    x_tts_contact2_sdt = fields.Char(string='SĐT 2')

    def _param_bool(self, key, default=False):
        raw = self.env['ir.config_parameter'].sudo().get_param(key)
        if raw is None:
            return default
        return str(raw).strip().lower() in ('1','true','yes','y','on')

    def _build_sources(self):
        self.ensure_one()
        sources = []
        seq = 1
        if self.cv_file:
            sources.append({
                'source_id': f'source_{seq:03d}', 'source_type': 'cv', 'source_label': 'CV / Resume',
                'priority': 75, 'filename': self.cv_filename or 'cv.pdf',
                'data': base64.b64decode(self.cv_file), 'note': 'Legacy primary CV field'})
            seq += 1

        labels = dict(DOCUMENT_TYPES)
        for doc in self.document_ids.filtered('active').sorted(key=lambda d: (-d.priority, d.sequence, d.id)):
            sources.append({
                'source_id': f'source_{seq:03d}', 'source_type': doc.document_type,
                'source_label': labels.get(doc.document_type, doc.document_type), 'priority': doc.priority,
                'filename': doc.filename, 'data': base64.b64decode(doc.file_data), 'note': doc.note or ''})
            seq += 1

        for att in self.attachment_ids:
            if not att.datas:
                continue
            sources.append({
                'source_id': f'source_{seq:03d}', 'source_type': 'other', 'source_label': 'Legacy Additional Document',
                'priority': 20, 'filename': att.name or f'attachment_{att.id}',
                'data': base64.b64decode(att.datas), 'note': ''})
            seq += 1

        # Avoid paying Gemini twice for identical files accidentally uploaded in two places.
        deduped = []
        seen = set()
        for src in sources:
            digest = hashlib.sha1(src['data']).hexdigest()
            if digest in seen:
                continue
            seen.add(digest)
            deduped.append(src)
        return deduped

    def _selection_key(self, field, value):
        if value in (None, False, ''):
            return False
        value_s = str(value).strip()
        try:
            options = field._description_selection(self.env)
        except Exception:
            options = field.selection if isinstance(field.selection, (list, tuple)) else []
        keys = {str(k): k for k, _ in options}
        if value_s in keys:
            return keys[value_s]
        norm = lambda s: re.sub(r'\s+', ' ', str(s or '').strip().casefold())
        by_label = {norm(label): key for key, label in options}
        return by_label.get(norm(value_s), False)

    def _resolve_many2one(self, field, value):
        if value in (None, False, ''):
            return False
        if isinstance(value, int):
            rec = self.env[field.comodel_name].browse(value).exists()
            return rec.id if rec else False
        if isinstance(value, dict):
            value = value.get('name') or value.get('code') or value.get('value')
        text = str(value or '').strip()
        if not text:
            return False
        model = self.env[field.comodel_name]
        domain = [('name', '=ilike', text)] if 'name' in model._fields else []
        rec = model.search(domain, limit=1) if domain else model.browse()
        if not rec and 'code' in model._fields:
            rec = model.search([('code', '=ilike', text)], limit=1)
        if not rec and 'name' in model._fields:
            rec = model.search([('name', 'ilike', text)], limit=1)
        return rec.id if rec else False

    def _coerce_value(self, field_name, value):
        field = self._fields.get(field_name)
        if not field or value is None:
            return None
        if field.type == 'selection':
            return self._selection_key(field, value) or None
        if field.type == 'date':
            if hasattr(value, 'isoformat') and not isinstance(value, str):
                return value
            return parse_date(str(value)) or None
        if field.type == 'datetime':
            return value
        if field.type == 'many2one':
            return self._resolve_many2one(field, value) or None
        if field.type == 'integer':
            try:
                return int(float(value))
            except Exception:
                return None
        if field.type == 'float':
            try:
                return float(value)
            except Exception:
                return None
        if field.type == 'boolean':
            if isinstance(value, bool):
                return value
            return str(value).strip().lower() in ('1','true','yes','y','có','co')
        if field.type in ('char','text'):
            if isinstance(value, (dict, list)):
                return json.dumps(value, ensure_ascii=False)
            return str(value).strip()
        return value

    def action_scan_cv(self):
        self.ensure_one()
        sources = self._build_sources()
        if not sources:
            raise UserError(_('Please upload at least one source document.'))

        result = parse_cv_file_via_vision(sources=sources, env=self.env)
        values = result.get('values') or {}
        overwrite = self._param_bool('sgt_hrm_cv_scanner.overwrite_existing', False)

        present_fields = [name for name, raw in values.items() if raw not in (None, False, '') or isinstance(raw, (int, float))]
        vals = {
            'state': 'scanned',
            'scan_engine': result.get('parser_method') or 'Unknown',
            'scan_summary': result.get('summary') or '',
            'scan_conflicts': json.dumps(result.get('conflicts') or [], ensure_ascii=False, indent=2),
            'scan_evidence': json.dumps(result.get('evidence') or {}, ensure_ascii=False, indent=2),
            'scan_raw_json': json.dumps(result, ensure_ascii=False, indent=2, default=str),
            'scan_value_fields': json.dumps(present_fields, ensure_ascii=False),
        }

        allowed = set(get_scan_field_names(self.env, 'hrm.employee'))
        for field_name, raw_value in values.items():
            if raw_value is None:
                continue
            if field_name not in allowed or field_name not in self._fields:
                continue
            field = self._fields[field_name]
            if field.type not in ('char','text','date','datetime','integer','float','boolean','selection','many2one'):
                continue
            new_value = self._coerce_value(field_name, raw_value)
            current = self[field_name]
            current_empty = not current if field.type not in ('integer','float') else current in (False, None, 0, 0.0)
            new_nonempty = new_value not in (False, None, '') or (field.type in ('integer','float') and new_value == 0)
            if overwrite:
                if new_nonempty:
                    vals[field_name] = new_value
            elif current_empty and new_nonempty:
                vals[field_name] = new_value

        if not vals.get('name') and not self.name:
            # Friendly fallback, but only if Gemini/local parser found no name.
            first = sources[0].get('filename') or 'New Candidate'
            fallback = re.sub(r'(?i)\.(pdf|png|jpg|jpeg|webp|txt)$', '', first)
            fallback = re.sub(r'[_-]+', ' ', fallback).strip()
            vals['name'] = fallback or 'New Candidate'

        self.write(vals)
        self.message_post(body=_(
            '<b>[CV Scanner] Multi-source scan completed</b><br/>'
            '<b>Engine:</b> %s<br/>'
            '<b>Sources:</b> %s<br/>'
            '<b>Conflicts:</b> %s'
        ) % (vals['scan_engine'], len(sources), len(result.get('conflicts') or [])))
        return True

    def _scan_field_values_for_hrm(self):
        self.ensure_one()
        target = self.env['hrm.employee']
        vals = {}
        try:
            present_fields = set(json.loads(self.scan_value_fields or '[]'))
        except Exception:
            present_fields = set()
        for name in get_scan_field_names(self.env, 'hrm.employee'):
            if name not in self._fields or name not in target._fields:
                continue
            source_field = self._fields[name]
            target_field = target._fields[name]
            value = self[name]
            if source_field.type == 'many2one':
                if value:
                    vals[name] = value.id
            elif source_field.type in ('many2many','one2many'):
                if value:
                    vals[name] = [(6,0,value.ids)]
            elif source_field.type in ('integer','float'):
                # Numeric zero is allowed only when it was actually present in scan/raw data.
                if value or name in present_fields:
                    vals[name] = value
            elif value not in (False, None, ''):
                vals[name] = value
        vals['name'] = self.name or vals.get('name') or 'New Candidate'
        return vals

    def _attach_sources_to_hrm(self, hrm_employee):
        grouped = {}

        def create_attachment(name, datas, doc_type=None):
            att = self.env['ir.attachment'].create({
                'name': name or 'HR Document', 'type': 'binary', 'datas': datas,
                'res_model': 'hrm.employee', 'res_id': hrm_employee.id,
            })
            if doc_type in DOC_TO_HRM_FIELD_CANDIDATES:
                for cand in DOC_TO_HRM_FIELD_CANDIDATES[doc_type]:
                    if cand in hrm_employee._fields:
                        grouped.setdefault(cand, []).append(att.id)
                        break
            return att

        if self.cv_file:
            create_attachment(self.cv_filename or 'CV_File', self.cv_file, 'cv')

        for doc in self.document_ids.filtered('active'):
            att = create_attachment(doc.filename, doc.file_data, doc.document_type)
            if doc.document_type == 'portrait':
                if 'portrait_image' in hrm_employee._fields and not hrm_employee.portrait_image:
                    hrm_employee.write({'portrait_image': doc.file_data, 'portrait_image_name': doc.filename})
                elif 'x_portrait_image' in hrm_employee._fields and not hrm_employee.x_portrait_image:
                    hrm_employee.write({'x_portrait_image': doc.file_data, 'x_portrait_image_name': doc.filename})

        for att in self.attachment_ids:
            if att.datas:
                att.copy({'res_model': 'hrm.employee', 'res_id': hrm_employee.id})

        doc_vals = {}
        for field_name, ids in grouped.items():
            if field_name in hrm_employee._fields and ids:
                doc_vals[field_name] = [(6, 0, ids)]
        if doc_vals:
            hrm_employee.write(doc_vals)

    def action_import_to_hrm(self):
        self.ensure_one()
        if self.state != 'scanned':
            raise UserError(_('You can only import scanned records.'))
        if self.hrm_employee_id:
            raise UserError(_('This scan has already been imported into HRM.'))

        hrm_employee = self.env['hrm.employee'].create(self._scan_field_values_for_hrm())
        self._attach_sources_to_hrm(hrm_employee)
        self.write({'hrm_employee_id': hrm_employee.id, 'state': 'imported'})
        return {
            'name': _('Imported Candidate'),
            'type': 'ir.actions.act_window',
            'res_model': 'hrm.employee',
            'res_id': hrm_employee.id,
            'view_mode': 'form',
            'target': 'current',
        }

    def write(self, vals):
        source_fields = {'cv_file', 'cv_filename', 'attachment_ids', 'document_ids'}
        if source_fields.intersection(vals) and vals.get('state') != 'imported':
            vals['state'] = 'draft'
        return super().write(vals)

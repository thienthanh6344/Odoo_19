# -*- coding: utf-8 -*-
import base64
import json
import logging
import re
from datetime import datetime

import odoo
from odoo import http
from odoo.http import Response, request

_logger = logging.getLogger(__name__)

CORS_HEADERS = {
    "Access-Control-Allow-Origin": "*",
    "Access-Control-Allow-Methods": "GET, POST, OPTIONS",
    "Access-Control-Allow-Headers": "Content-Type, X-API-Key, Authorization, X-Requested-With",
}


def _json_response(data, status=200):
    headers = dict(CORS_HEADERS)
    headers["Content-Type"] = "application/json; charset=utf-8"
    return Response(
        json.dumps(data, ensure_ascii=False),
        status=status,
        headers=headers,
    )


def _parse_date(date_str):
    if not date_str:
        return False
    date_str = str(date_str).strip()
    # YYYY-MM-DD
    if re.match(r"^\d{4}-\d{1,2}-\d{1,2}$", date_str):
        parts = date_str.split("-")
        return f"{int(parts[0]):04d}-{int(parts[1]):02d}-{int(parts[2]):02d}"
    # DD/MM/YYYY
    if re.match(r"^\d{1,2}/\d{1,2}/\d{4}$", date_str):
        parts = date_str.split("/")
        return f"{int(parts[2]):04d}-{int(parts[1]):02d}-{int(parts[0]):02d}"
    # DD-MM-YYYY
    if re.match(r"^\d{1,2}-\d{1,2}-\d{4}$", date_str):
        parts = date_str.split("-")
        return f"{int(parts[2]):04d}-{int(parts[1]):02d}-{int(parts[0]):02d}"
    return False


def _parse_int(val):
    if val in (None, False, ""):
        return 0
    try:
        digits = re.sub(r"\D", "", str(val))
        return int(digits) if digits else 0
    except Exception:
        return 0


def _find_country(term, env):
    if not term:
        return False
    if isinstance(term, int):
        return term
    term = str(term).strip()
    c = env["res.country"].search([("name", "=ilike", term)], limit=1)
    if not c:
        c = env["res.country"].search([("code", "=ilike", term)], limit=1)
    return c.id if c else False


MARITAL_MAP = {
    "single": "single", "độc thân": "single", "doc than": "single", "chưa kết hôn": "single",
    "married": "married", "đã kết hôn": "married", "da ket hon": "married",
    "cohabitant": "cohabitant",
    "widower": "widower", "góa": "widower", "goa": "widower",
    "divorced": "divorced", "ly hôn": "divorced", "ly hon": "divorced"
}

CERTIFICATE_MAP = {
    "graduate": "graduate", "sau đại học": "graduate",
    "bachelor": "bachelor", "cử nhân": "bachelor", "đại học": "bachelor", "dai hoc": "bachelor",
    "master": "master", "thạc sĩ": "master", "thac si": "master",
    "doctor": "doctor", "tiến sĩ": "doctor", "tien si": "doctor",
    "other": "other", "khác": "other", "cao đẳng": "other", "trung cấp": "other"
}


def _find_duplicate_record(target_model, ident, email, phone, req):
    try:
        Model = req.env[target_model].sudo()
        conditions = []
        if ident and len(str(ident).strip()) >= 8:
            conditions.append(("identification_id", "=", str(ident).strip()))
        if email and "@" in str(email):
            email_field = "private_email" if target_model == "hrm.employee" else "email"
            if email_field in Model._fields:
                conditions.append((email_field, "=ilike", str(email).strip()))
        if phone:
            digits = re.sub(r"\D", "", str(phone))
            if len(digits) >= 9:
                phone_field = "private_phone" if target_model == "hrm.employee" else "phone"
                if phone_field in Model._fields:
                    conditions.append((phone_field, "ilike", digits[-9:]))

        for cond in conditions:
            rec = Model.search([cond], limit=1)
            if rec:
                reason = "CCCD/CMND" if cond[0] == "identification_id" else ("Email" if "email" in cond[0] else "SĐT")
                return rec, reason
    except Exception as e:
        _logger.warning("Error checking duplicate: %s", e)
    return None, None


def _create_single_candidate(payload, req):
    candidate_name = (
        payload.get("name")
        or payload.get("legal_name")
        or payload.get("legalName")
        or ""
    ).strip()
    if not candidate_name:
        candidate_name = payload.get("filename") or "Ứng viên mới"

    target_model = payload.get("target_model") or "hrm.cv.scan"
    if target_model not in ("hrm.cv.scan", "hrm.employee", "hr.employee"):
        target_model = "hrm.cv.scan"

    birthday = _parse_date(payload.get("birthday"))
    id_issue_date = _parse_date(payload.get("id_issue_date") or payload.get("idIssueDate"))
    probation_date = _parse_date(payload.get("probation_date") or payload.get("probationDate"))

    gender_val = str(payload.get("gender") or "").strip().lower()
    if gender_val in ("nam", "male"):
        gender_val = "male"
    elif gender_val in ("nữ", "nu", "female"):
        gender_val = "female"
    elif gender_val in ("khác", "khac", "other"):
        gender_val = "other"
    else:
        gender_val = False

    marital_raw = str(payload.get("marital") or payload.get("maritalStatus") or "").strip().lower()
    marital_val = MARITAL_MAP.get(marital_raw, False)

    cert_raw = str(payload.get("certificate") or payload.get("certificateLevel") or "").strip().lower()
    cert_val = CERTIFICATE_MAP.get(cert_raw, False)

    country_id = _find_country(payload.get("nationality") or payload.get("country_id"), req.env)
    country_of_birth = _find_country(payload.get("countryOfBirth") or payload.get("country_of_birth"), req.env)

    cv_file_b64 = (
        payload.get("cv_file")
        or payload.get("file_base64")
        or payload.get("fileData")
        or ""
    )
    if cv_file_b64 and "," in cv_file_b64:
        cv_file_b64 = cv_file_b64.split(",", 1)[1]

    cv_filename = payload.get("cv_filename") or payload.get("filename") or "CV_Candidate.pdf"

    # Anti-Duplication Check
    ident_val = payload.get("identification_id") or payload.get("ssnNo")
    email_val = payload.get("email") or payload.get("privateEmail")
    phone_val = payload.get("phone") or payload.get("privatePhone")
    dup_action = payload.get("duplicate_action") or "skip"

    if dup_action != "force":
        existing_rec, dup_reason = _find_duplicate_record(target_model, ident_val, email_val, phone_val, req)
        if existing_rec:
            if dup_action == "update":
                up_vals = {}
                if payload.get("skills"):
                    up_vals["skills"] = payload["skills"]
                if payload.get("experience"):
                    up_vals["experience"] = payload["experience"]
                if payload.get("job_position"):
                    up_vals["job_position"] = payload["job_position"]
                if cv_file_b64:
                    if target_model == "hrm.cv.scan":
                        up_vals["cv_file"] = cv_file_b64
                        up_vals["cv_filename"] = cv_filename
                filtered_up = {k: v for k, v in up_vals.items() if k in req.env[target_model]._fields}
                if filtered_up:
                    existing_rec.sudo().write(filtered_up)
                return {
                    "status": "updated",
                    "is_duplicate": True,
                    "model": target_model,
                    "record_id": existing_rec.id,
                    "name": existing_rec.name,
                    "match_reason": dup_reason,
                    "view_url": f"/web#id={existing_rec.id}&model={target_model}&view_type=form",
                    "message": f"Đã cập nhật hồ sơ cũ #{existing_rec.id} ({existing_rec.name}) do trùng {dup_reason}!",
                }
            else:
                return {
                    "status": "skipped",
                    "is_duplicate": True,
                    "model": target_model,
                    "record_id": existing_rec.id,
                    "name": existing_rec.name,
                    "match_reason": dup_reason,
                    "view_url": f"/web#id={existing_rec.id}&model={target_model}&view_type=form",
                    "message": f"Phát hiện trùng lặp ({dup_reason}) với hồ sơ #{existing_rec.id} ({existing_rec.name}). Đã bỏ qua!",
                }

    if target_model == "hrm.cv.scan":
        vals = {
            "name": candidate_name,
            "phone": payload.get("phone") or payload.get("privatePhone") or False,
            "email": payload.get("email") or payload.get("privateEmail") or False,
            "birthday": birthday,
            "gender": gender_val,
            "identification_id": payload.get("identification_id") or payload.get("ssnNo") or False,
            "id_issue_date": id_issue_date,
            "id_issue_place": payload.get("id_issue_place") or payload.get("idIssuePlace") or payload.get("placeOfBirth") or False,
            "school": payload.get("school") or False,
            "department": payload.get("department") or False,
            "job_position": payload.get("job_position") or payload.get("jobPosition") or False,
            "job_title": payload.get("job_title") or payload.get("jobTitle") or False,
            "temporary_address": payload.get("temporary_address") or payload.get("privateAddressRaw") or False,
            "permanent_address": payload.get("permanent_address") or payload.get("placeOfBirth") or False,
            "skills": payload.get("skills") or False,
            "experience": payload.get("experience") or payload.get("workExperience") or False,
            "state": "scanned",
            "scan_engine": payload.get("scan_engine") or "CV Scanner Extension (Offline)",
            # Mirrors for compatibility
            "legal_name": candidate_name,
            "private_email": payload.get("email") or payload.get("privateEmail") or False,
            "private_phone": payload.get("phone") or payload.get("privatePhone") or False,
            "place_of_birth": payload.get("placeOfBirth") or False,
            "country_id": country_id,
            "country_of_birth": country_of_birth,
            "passport_id": payload.get("passportNo") or payload.get("passport_id") or False,
            "ssnid": payload.get("identification_id") or payload.get("ssnNo") or False,
            "marital": marital_val,
            "spouse_complete_name": payload.get("spouseName") or payload.get("spouse_complete_name") or False,
            "spouse_birthdate": _parse_date(payload.get("spouseBirthdate") or payload.get("spouse_birthdate")),
            "children": _parse_int(payload.get("children") or payload.get("dependentChildren")),
            "certificate": cert_val,
            "study_school": payload.get("school") or False,
            "study_field": payload.get("fieldOfStudy") or payload.get("field_of_study") or False,
            "emergency_contact": payload.get("emergencyContact") or payload.get("emergency_contact") or False,
            "emergency_phone": payload.get("emergencyPhone") or payload.get("emergency_phone") or False,
            "visa_no": payload.get("visaNo") or payload.get("visa_no") or False,
            "permit_no": payload.get("workPermitNo") or payload.get("permit_no") or False,
            "visa_expire": _parse_date(payload.get("visaExpirationDate") or payload.get("visa_expire")),
            "work_permit_expiration_date": _parse_date(payload.get("workPermitExpirationDate") or payload.get("work_permit_expiration_date")),
            "private_street": payload.get("privateStreet") or payload.get("private_street") or False,
            "private_street2": payload.get("privateStreet2") or payload.get("private_street2") or False,
            "private_city": payload.get("privateCity") or payload.get("private_city") or False,
            "private_zip": payload.get("privateZip") or payload.get("private_zip") or False,
            "km_home_work": _parse_int(payload.get("homeWorkDistance") or payload.get("km_home_work")),
        }
        if cv_file_b64:
            vals["cv_file"] = cv_file_b64
            vals["cv_filename"] = cv_filename

        filtered_vals = {k: v for k, v in vals.items() if k in req.env["hrm.cv.scan"]._fields}
        record = req.env["hrm.cv.scan"].create(filtered_vals)
        view_url = f"/web#id={record.id}&model=hrm.cv.scan&view_type=form"

        return {
            "status": "success",
            "model": "hrm.cv.scan",
            "record_id": record.id,
            "name": record.name,
            "view_url": view_url,
            "message": f"Đã lưu hồ sơ '{record.name}' vào HRM CV Scanner thành công!",
        }

    elif target_model == "hrm.employee":
        vals = {
            "name": candidate_name,
            "legal_name": candidate_name,
            "phone": payload.get("phone") or payload.get("privatePhone") or False,
            "email": payload.get("email") or payload.get("privateEmail") or False,
            "birthday": birthday,
            "gender": gender_val,
            "identification_id": payload.get("identification_id") or payload.get("ssnNo") or False,
            "id_issue_date": id_issue_date,
            "id_issue_place": payload.get("id_issue_place") or payload.get("idIssuePlace") or payload.get("placeOfBirth") or False,
            "place_of_birth": payload.get("placeOfBirth") or payload.get("place_of_birth") or False,
            "country_id": country_id,
            "country_of_birth": country_of_birth,
            "passport_id": payload.get("passportNo") or payload.get("passport_id") or False,
            "school": payload.get("school") or False,
            "department": payload.get("department") or False,
            "job_position": payload.get("job_position") or payload.get("jobPosition") or False,
            "job_title": payload.get("job_title") or payload.get("jobTitle") or payload.get("job_position") or False,
            "probation_date": probation_date,
            "temporary_address": payload.get("temporary_address") or payload.get("privateAddressRaw") or False,
            "permanent_address": payload.get("permanent_address") or payload.get("placeOfBirth") or False,
            "skills": payload.get("skills") or False,
            "experience": payload.get("experience") or payload.get("workExperience") or False,
            "marital": marital_val,
            "spouse_complete_name": payload.get("spouseName") or payload.get("spouse_complete_name") or False,
            "spouse_birthdate": _parse_date(payload.get("spouseBirthdate") or payload.get("spouse_birthdate")),
            "children": _parse_int(payload.get("children") or payload.get("dependentChildren")),
            "certificate": cert_val,
            "field_of_study": payload.get("fieldOfStudy") or payload.get("field_of_study") or payload.get("study_field") or False,
            "emergency_contact": payload.get("emergencyContact") or payload.get("emergency_contact") or False,
            "emergency_phone": payload.get("emergencyPhone") or payload.get("emergency_phone") or False,
            "visa_no": payload.get("visaNo") or payload.get("visa_no") or False,
            "permit_no": payload.get("workPermitNo") or payload.get("permit_no") or False,
            "visa_expire": _parse_date(payload.get("visaExpirationDate") or payload.get("visa_expire")),
            "work_permit_expiration_date": _parse_date(payload.get("workPermitExpirationDate") or payload.get("work_permit_expiration_date")),
            "private_street": payload.get("privateStreet") or payload.get("private_street") or False,
            "private_street2": payload.get("privateStreet2") or payload.get("private_street2") or False,
            "private_city": payload.get("privateCity") or payload.get("private_city") or False,
            "private_zip": payload.get("privateZip") or payload.get("private_zip") or False,
            "km_home_work": _parse_int(payload.get("homeWorkDistance") or payload.get("km_home_work")),
            "x_tncn_tax_code": payload.get("x_tncn_tax_code") or payload.get("taxCode") or False,
        }
        filtered_vals = {k: v for k, v in vals.items() if k in req.env["hrm.employee"]._fields}
        record = req.env["hrm.employee"].create(filtered_vals)

        if cv_file_b64:
            att = req.env["ir.attachment"].create({
                "name": cv_filename,
                "type": "binary",
                "datas": cv_file_b64,
                "res_model": "hrm.employee",
                "res_id": record.id,
            })
            if "doc_cv_files" in record._fields:
                record.write({"doc_cv_files": [(4, att.id)]})
            elif "x_doc_cv_files" in record._fields:
                record.write({"x_doc_cv_files": [(4, att.id)]})

        view_url = f"/web#id={record.id}&model=hrm.employee&view_type=form"
        return {
            "status": "success",
            "model": "hrm.employee",
            "record_id": record.id,
            "name": record.name,
            "view_url": view_url,
            "message": f"Đã tạo ứng viên '{record.name}' trong HRM Employee thành công!",
        }

    elif target_model == "hr.employee":
        vals = {
            "name": candidate_name,
            "work_email": payload.get("email") or payload.get("privateEmail") or False,
            "work_phone": payload.get("phone") or payload.get("privatePhone") or False,
            "private_email": payload.get("email") or payload.get("privateEmail") or False,
            "private_phone": payload.get("phone") or payload.get("privatePhone") or False,
            "birthday": birthday,
            "gender": gender_val,
            "identification_id": payload.get("identification_id") or payload.get("ssnNo") or False,
            "ssnid": payload.get("identification_id") or payload.get("ssnNo") or False,
            "passport_id": payload.get("passportNo") or False,
            "place_of_birth": payload.get("placeOfBirth") or False,
            "country_id": country_id,
            "country_of_birth": country_of_birth,
            "marital": marital_val,
            "children": _parse_int(payload.get("children") or payload.get("dependentChildren")),
            "certificate": cert_val,
            "study_school": payload.get("school") or False,
            "study_field": payload.get("fieldOfStudy") or False,
            "emergency_contact": payload.get("emergencyContact") or False,
            "emergency_phone": payload.get("emergencyPhone") or False,
            "private_street": payload.get("privateStreet") or False,
            "private_city": payload.get("privateCity") or False,
        }
        filtered_vals = {k: v for k, v in vals.items() if k in req.env["hr.employee"]._fields}
        record = req.env["hr.employee"].create(filtered_vals)

        if cv_file_b64:
            req.env["ir.attachment"].create({
                "name": cv_filename,
                "type": "binary",
                "datas": cv_file_b64,
                "res_model": "hr.employee",
                "res_id": record.id,
            })

        view_url = f"/web#id={record.id}&model=hr.employee&view_type=form"
        return {
            "status": "success",
            "model": "hr.employee",
            "record_id": record.id,
            "name": record.name,
            "view_url": view_url,
            "message": f"Đã tạo nhân viên '{record.name}' trong Odoo HR thành công!",
        }


class CvScannerApiController(http.Controller):

    @http.route(
        ["/api/hrm/cv/ping", "/api/cv/ping"],
        type="http",
        auth="public",
        methods=["GET", "OPTIONS"],
        csrf=False,
        cors="*",
    )
    def ping(self, **kwargs):
        if request.httprequest.method == "OPTIONS":
            return Response("", status=204, headers=CORS_HEADERS)
        return _json_response({
            "status": "ok",
            "message": "SGT HRM CV Scanner API is active",
            "models": ["hrm.cv.scan", "hrm.employee", "hr.employee"],
            "version": "19.0",
        })

    @http.route(
        ["/api/hrm/cv/push", "/api/cv/push", "/api/cv/scan", "/api/hrm/cv/batch_push"],
        type="http",
        auth="public",
        methods=["POST", "OPTIONS"],
        csrf=False,
        cors="*",
    )
    def push_cv_data(self, **kwargs):
        if request.httprequest.method == "OPTIONS":
            return Response("", status=204, headers=CORS_HEADERS)

        request.update_env(user=odoo.SUPERUSER_ID)

        # 1. API Key Authentication
        auth_header = (
            request.httprequest.headers.get("X-API-Key")
            or request.httprequest.headers.get("Authorization")
            or request.httprequest.args.get("api_key")
            or ""
        ).strip()

        if auth_header.startswith("Bearer "):
            token = auth_header[7:].strip()
        else:
            token = auth_header

        expected_key = (
            request.env["ir.config_parameter"]
            .sudo()
            .get_param("sgt_attachment_api.api_key")
            or request.env["ir.config_parameter"]
            .sudo()
            .get_param("sgt_social_deal.api_key", "sgt_secret_api_key_2026")
        ).strip()

        is_logged_in = bool(request.session.uid)
        if expected_key and not is_logged_in and token != expected_key:
            _logger.warning("CV Scanner API: Unauthorized attempt with token '%s'", token)
            return _json_response(
                {
                    "status": "error",
                    "code": "UNAUTHORIZED",
                    "message": "API Key không hợp lệ hoặc thiếu. Vui lòng cung cấp Header X-API-Key hoặc api_key.",
                },
                status=401,
            )

        # 2. Parse JSON body
        try:
            raw_body = request.httprequest.get_data()
            payload = json.loads(raw_body.decode("utf-8")) if raw_body else kwargs
        except Exception as e:
            return _json_response(
                {
                    "status": "error",
                    "code": "INVALID_JSON",
                    "message": f"Dữ liệu gửi lên không đúng định dạng JSON: {e}",
                },
                status=400,
            )

        # Handle Batch Push if candidates array is present
        candidates = payload.get("candidates") if isinstance(payload, dict) else (payload if isinstance(payload, list) else None)
        if isinstance(candidates, list):
            results = []
            default_model = payload.get("target_model") if isinstance(payload, dict) else "hrm.cv.scan"
            for c in candidates:
                if not isinstance(c, dict):
                    continue
                if not c.get("target_model"):
                    c["target_model"] = default_model
                try:
                    res = _create_single_candidate(c, request)
                    results.append(res)
                except Exception as err:
                    _logger.exception("Batch push item error: %s", err)
                    results.append({
                        "status": "error",
                        "name": c.get("name") or c.get("legalName") or "Unknown",
                        "message": str(err),
                    })

            success_cnt = sum(1 for r in results if r.get("status") == "success")
            return _json_response(
                {
                    "status": "success",
                    "total": len(results),
                    "success_count": success_cnt,
                    "results": results,
                    "message": f"Đã lưu thành công {success_cnt}/{len(results)} hồ sơ vào Odoo!",
                },
                status=201,
            )

        # Handle Single Push
        try:
            single_res = _create_single_candidate(payload, request)
            return _json_response(single_res, status=201)
        except Exception as e:
            _logger.exception("Error creating candidate record via CV Scanner API: %s", e)
            return _json_response(
                {
                    "status": "error",
                    "code": "CREATE_FAILED",
                    "message": f"Lỗi khi lưu dữ liệu vào Odoo: {str(e)}",
                },
                status=500,
            )

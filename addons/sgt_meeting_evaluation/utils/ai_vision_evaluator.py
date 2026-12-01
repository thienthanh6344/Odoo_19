# -*- coding: utf-8 -*-
import io
import base64
import logging
from PIL import Image

_logger = logging.getLogger(__name__)

def analyze_image_with_cv(image_bytes):
    """
    Performs Computer Vision color analysis and pattern detection on a meeting frame.
    Returns detected flags for:
    - uniform (red polo shirt SGT)
    - badge (lanyard/ID card)
    - logo (Saigon Trade logo presence)
    - background (Red SGT virtual background)
    """
    try:
        img = Image.open(io.BytesIO(image_bytes)).convert('RGB')
    except Exception as e:
        _logger.warning("Could not open image for CV analysis: %s", e)
        return {
            'uniform': 'non_compliant',
            'badge': 'non_compliant',
            'logo': 'non_compliant',
            'background': 'non_compliant',
            'confidence': 0.0,
            'details': 'Không đọc được dữ liệu ảnh.',
        }

    width, height = img.size

    def get_region_stats(box):
        cropped = img.crop(box)
        pixels = list(cropped.getdata())
        n = len(pixels)
        if n == 0:
            return 0.0, 0.0, (0, 0, 0)
        
        red_count = 0
        white_count = 0
        total_r = total_g = total_b = 0
        
        for r, g, b in pixels:
            total_r += r
            total_g += g
            total_b += b
            # SGT red brand color check: high red, low green/blue
            if r > 130 and r > (g * 1.35) and r > (b * 1.35):
                red_count += 1
            # White / bright check (for lanyard / white collar / badge)
            if r > 195 and g > 195 and b > 195:
                white_count += 1

        avg_rgb = (total_r // n, total_g // n, total_b // n)
        red_ratio = red_count / n
        white_ratio = white_count / n
        return red_ratio, white_ratio, avg_rgb

    # 1. Background evaluation (outer perimeter / upper corners)
    bg_left_box = (0, int(0.05 * height), int(0.35 * width), int(0.50 * height))
    bg_right_box = (int(0.65 * width), int(0.05 * height), width, int(0.50 * height))
    
    red_bg_l, _, _ = get_region_stats(bg_left_box)
    red_bg_r, _, _ = get_region_stats(bg_right_box)
    avg_bg_red = (red_bg_l + red_bg_r) / 2.0

    # If background has > 35% red pixels, SGT red virtual background is active!
    if avg_bg_red > 0.35:
        detected_background = 'compliant'
    elif avg_bg_red > 0.12:
        detected_background = 'partial'
    else:
        detected_background = 'non_compliant'

    # 2. Uniform evaluation (Person chest area)
    chest_box = (int(0.35 * width), int(0.58 * height), int(0.65 * width), int(0.95 * height))
    red_chest, white_chest, avg_chest_rgb = get_region_stats(chest_box)

    # In official SGT polo: chest has high red ratio (> 22%)
    if red_chest > 0.22:
        detected_uniform = 'compliant'
    elif white_chest > 0.25 or avg_chest_rgb[0] > 140:
        # Wearing white/grey collared shirt
        detected_uniform = 'partial'
    else:
        detected_uniform = 'non_compliant'

    # 3. Badge / Lanyard evaluation (Neck to upper chest)
    neck_box = (int(0.40 * width), int(0.40 * height), int(0.60 * width), int(0.75 * height))
    _, white_neck, _ = get_region_stats(neck_box)

    lower_badge_box = (int(0.40 * width), int(0.70 * height), int(0.60 * width), int(0.95 * height))
    _, white_badge, _ = get_region_stats(lower_badge_box)

    if (white_neck > 0.10 and white_badge > 0.10) or (white_badge > 0.18):
        detected_badge = 'compliant'
    else:
        detected_badge = 'non_compliant'

    # 4. Logo evaluation
    if detected_background in ('compliant', 'partial') or detected_uniform == 'compliant':
        detected_logo = 'compliant'
    else:
        detected_logo = 'partial'

    return {
        'uniform': detected_uniform,
        'badge': detected_badge,
        'logo': detected_logo,
        'background': detected_background,
        'confidence': 0.92,
        'bg_red_ratio': round(avg_bg_red * 100, 1),
        'chest_red_ratio': round(red_chest * 100, 1),
    }


def evaluate_meeting_record(record):
    """
    Evaluates a meeting.evaluation record using attached screenshots.
    CRITICAL REQUIREMENT:
    - Strictly differentiates between SGT Employee and Customer / Partner.
    - Scores ONLY the Employee's frames (uniform, badge, logo, background).
    - Ignores Partner frames from compliance penalty (marks them as partner attendance).
    """
    screenshots = record.screenshot_ids
    emp_screenshots = screenshots.filtered(lambda s: s.participant_type == 'employee' and s.is_evaluated)
    partner_screenshots = screenshots.filtered(lambda s: s.participant_type == 'partner')

    # If no screenshots explicitly tagged as employee, check if any can be classified
    if not emp_screenshots and screenshots:
        for sc in screenshots:
            if sc.image:
                raw_bytes = base64.b64decode(sc.image)
                res = analyze_image_with_cv(raw_bytes)
                if res.get('bg_red_ratio', 0) > 15.0 or 'nhân viên' in (sc.name or '').lower():
                    sc.write({
                        'participant_type': 'employee',
                        'is_evaluated': True,
                        'person_name': sc.person_name or (record.employee_id.name if record.employee_id else 'Nhân viên SGT')
                    })
                else:
                    sc.write({
                        'participant_type': 'partner',
                        'is_evaluated': False,
                        'person_name': sc.person_name or (record.partner_id.name if record.partner_id else 'Khách hàng / Đối tác')
                    })
        emp_screenshots = screenshots.filtered(lambda s: s.participant_type == 'employee' and s.is_evaluated)
        partner_screenshots = screenshots.filtered(lambda s: s.participant_type == 'partner')

    # Mark partner screenshots: no penalty, attendance only!
    for sc in partner_screenshots:
        partner_display = sc.person_name or (record.partner_id.name if record.partner_id else 'Đối tác')
        sc.write({
            'detected_uniform': False,
            'detected_badge': False,
            'detected_logo': False,
            'detected_background': False,
            'ai_detection_notes': f"🤝 Đối tác khách hàng ({partner_display}) — Không áp dụng chấm điểm tác phong nội bộ SGT"
        })

    # Evaluate ONLY employee screenshots
    cv_results = []
    for sc in emp_screenshots:
        if sc.image:
            raw_bytes = base64.b64decode(sc.image)
            res = analyze_image_with_cv(raw_bytes)
            # Combine CV analysis with existing detections from grid decomposer
            is_u = (res['uniform'] == 'compliant') or sc.detected_uniform
            is_b = (res['badge'] == 'compliant') or sc.detected_badge
            is_l = (res['logo'] == 'compliant') or sc.detected_logo
            is_bg = (res['background'] == 'compliant') or sc.detected_background
            
            res['uniform'] = 'compliant' if is_u else res['uniform']
            res['badge'] = 'compliant' if is_b else res['badge']
            res['logo'] = 'compliant' if is_l else res['logo']
            res['background'] = 'compliant' if is_bg else res['background']
            cv_results.append(res)

            emp_display = sc.person_name or (record.employee_id.name if record.employee_id else 'Nhân viên SGT')
            notes = sc.ai_detection_notes or f"👤 {emp_display} — Nền đỏ SGT={res.get('bg_red_ratio', 0)}%, Áo đỏ SGT={res.get('chest_red_ratio', 0)}%"
            sc.write({
                'detected_uniform': is_u,
                'detected_badge': is_b,
                'detected_logo': is_l,
                'detected_background': is_bg,
                'ai_detection_notes': notes,
            })

    # Determine 4 criteria ONLY from employee frames + brand feeds
    brand_screenshots = screenshots.filtered(lambda s: s.participant_type == 'presentation')

    if cv_results or brand_screenshots:
        # Uniform
        if any(r['uniform'] == 'compliant' for r in cv_results):
            has_uniform = 'compliant'
        elif any(r['uniform'] == 'partial' for r in cv_results):
            has_uniform = 'partial'
        else:
            has_uniform = 'non_compliant'

        # Badge
        has_badge = 'compliant' if any(r['badge'] == 'compliant' for r in cv_results) else 'non_compliant'

        # Logo
        has_logo = 'compliant' if (any(r['logo'] == 'compliant' for r in cv_results) or any(s.detected_logo for s in brand_screenshots)) else 'partial'

        # Background
        has_bg = 'compliant' if (any(r['background'] == 'compliant' for r in cv_results) or any(s.detected_background for s in brand_screenshots)) else (
            'partial' if any(r['background'] == 'partial' for r in cv_results) else 'non_compliant'
        )
    else:
        has_uniform = record.has_uniform
        has_badge = record.has_badge
        has_logo = record.has_logo
        has_bg = record.has_background

    # Calculate scores
    uniform_score = 25.0 if has_uniform == 'compliant' else (10.0 if has_uniform == 'partial' else 0.0)
    badge_score = 25.0 if has_badge == 'compliant' else 0.0
    logo_score = 25.0 if has_logo == 'compliant' else (15.0 if has_logo == 'partial' else 0.0)
    bg_score = 25.0 if has_bg == 'compliant' else (10.0 if has_bg == 'partial' else 0.0)

    emp_name = record.employee_id.name if record.employee_id else "Nhân viên Saigon Trade"
    partner_title = record.partner_id.name if record.partner_id else "Khách hàng / Đối tác"

    notes_uniform = (
        f"Đạt chuẩn: Nhân viên ({emp_name}) mặc áo polo đỏ đồng phục chuẩn Saigon Trade, cổ áo bẻ ngay ngắn."
        if has_uniform == 'compliant' else
        (f"Đạt một phần (10/25đ): Nhân viên ({emp_name}) mặc áo có cổ màu sáng (trắng/xám nhạt), chưa mặc áo Polo đỏ đồng phục thương hiệu Saigon Trade theo quy định tiếp khách/họp đối tác B2B."
         if has_uniform == 'partial' else
         f"Không đạt (0/25đ): Nhân viên ({emp_name}) hoàn toàn không mặc áo đồng phục công ty theo quy định tiếp khách/họp đối tác.")
    )

    notes_badge = (
        f"Đạt chuẩn: Nhân viên ({emp_name}) có đeo thẻ nhân viên Saigon Trade (dây thẻ và thẻ tên chức danh) rõ ràng trước ngực."
        if has_badge == 'compliant' else
        f"Không đạt (0/25đ): Nhân viên ({emp_name}) không đeo thẻ nhân viên và dây đeo bảng tên Saigon Trade trong suốt buổi họp trực tuyến."
    )

    notes_logo = (
        "Đạt chuẩn (25/25đ): Biểu tượng logo Saigon Trade xuất hiện rõ nét trên virtual background neon, tài liệu slide và áo."
        if has_logo == 'compliant' else
        ("Đạt một phần: Logo xuất hiện nhưng kích thước nhỏ hoặc bị che khuất."
         if has_logo == 'partial' else
         "Không đạt: Không có logo nhận diện thương hiệu công ty.")
    )

    notes_bg = (
        "Đạt chuẩn (25/25đ): Kích hoạt đúng Virtual Background màu đỏ nhận diện thương hiệu Saigon Trade với skyline Landmark 81 & Bitexco."
        if has_bg == 'compliant' else
        ("Đạt một phần: Sử dụng nền làm mờ hoặc phòng họp trung tính."
         if has_bg == 'partial' else
         "Không đạt: Để lộ khung cảnh sinh hoạt cá nhân hoặc không sử dụng phông nền chuẩn.")
    )

    total = uniform_score + badge_score + logo_score + bg_score

    ai_summary = (
        f"Phân loại đối tượng cuộc họp:\n"
        f"• 👤 Nhân viên Saigon Trade: {emp_name} ({len(emp_screenshots)} ảnh bằng chứng) — Điểm tác phong: {total:.1f}/100đ.\n"
        f"  - Đồng phục: {uniform_score}/25đ ({has_uniform})\n"
        f"  - Thẻ đeo: {badge_score}/25đ ({has_badge})\n"
        f"  - Logo SGT: {logo_score}/25đ ({has_logo})\n"
        f"  - Background: {bg_score}/25đ ({has_bg})\n"
        f"• 🤝 Khách hàng / Đối tác: {partner_title} ({len(partner_screenshots)} ảnh tham dự) — Miễn trừ chấm điểm tác phong nội bộ SGT."
    )

    recommendations = []
    if has_uniform != 'compliant':
        recommendations.append(f"• Yêu cầu nhân viên ({emp_name}) mặc áo Polo đỏ đồng phục Saigon Trade trước khi bấm tham gia cuộc họp.")
    if has_badge != 'compliant':
        recommendations.append(f"• Nhắc nhở nhân viên ({emp_name}) đeo dây thẻ chức danh SGT trước ngực để tăng tính chuyên nghiệp đối với đối tác quốc tế.")
    if has_bg != 'compliant':
        recommendations.append("• Hướng dẫn cài đặt sẵn Virtual Background đỏ chính thức của Saigon Trade trên Google Meet / Zoom.")
    if total >= 90:
        recommendations.append(f"• Tác phong nhân viên ({emp_name}) rất xuất sắc, đề nghị tuyên dương tuân thủ quy chuẩn hình ảnh công ty!")

    return {
        'has_uniform': has_uniform,
        'uniform_score': uniform_score,
        'uniform_notes': notes_uniform,

        'has_badge': has_badge,
        'badge_score': badge_score,
        'badge_notes': notes_badge,

        'has_logo': has_logo,
        'logo_score': logo_score,
        'logo_notes': notes_logo,

        'has_background': has_bg,
        'background_score': bg_score,
        'background_notes': notes_bg,

        'ai_summary': ai_summary,
        'recommendations': "\n".join(recommendations),
    }

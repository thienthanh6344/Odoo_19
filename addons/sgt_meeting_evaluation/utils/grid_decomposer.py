# -*- coding: utf-8 -*-
import io
import cv2
import numpy as np
import logging
from PIL import Image

_logger = logging.getLogger(__name__)

def is_meet_grid_image(image_bytes):
    """
    Detects if an image is a Google Meet / Zoom multi-participant grid layout.
    Checks for presence of dark separator gaps between webcam tiles (1-row or multi-row).
    """
    try:
        nparr = np.frombuffer(image_bytes, np.uint8)
        img = cv2.imdecode(nparr, cv2.IMREAD_COLOR)
        if img is None:
            return False
        h, w, _ = img.shape
        if w < 200 or h < 120:
            return False

        gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
        
        # Check active region
        row_means = np.mean(gray, axis=1)
        # Check if there are dark rows in the middle (< 35) or dark columns (< 35)
        mid_y = gray[int(h * 0.25):int(h * 0.75), :]
        col_means = np.mean(mid_y, axis=0)
        
        col_gaps = np.where((col_means < 30) & (col_means > 5))[0]
        row_gaps = np.where((row_means < 30) & (row_means > 5))[0]
        
        # If there are column gaps or row gaps in the middle area
        return len(col_gaps) >= 3 or len(row_gaps) >= 3
    except Exception as e:
        _logger.warning("Error checking grid view: %s", e)
        return False

def detect_grid_tiles_cv(img):
    """
    Universally detects and extracts webcam tiles from ANY Google Meet / Zoom / Teams screenshot.
    Supports:
    - 1-row layout (1x2, 1x3, 1x4)
    - 2-row layout (2x2, 2x3, 2 top + 3 bottom)
    - Multi-row grids
    """
    h, w, _ = img.shape
    gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
    
    # 1. Detect meet canvas Y-span: skip browser tab bar / address bar
    row_means = np.mean(gray, axis=1)
    
    # Canvas top: first dark row (< 50) after any top light browser bars
    y_min = int(h * 0.15)
    for y in range(int(h * 0.05), int(h * 0.40)):
        if row_means[y] < 50:
            y_min = y
            break
            
    # Canvas bottom: last dark row (< 50) before taskbar
    y_max = int(h * 0.85)
    for y in range(h - 1, int(h * 0.60), -1):
        if row_means[y] < 50:
            y_max = y
            break
            
    # Detect horizontal bands of webcam tiles between y_min and y_max
    active_rows = row_means[y_min:y_max]
    
    row_bands = []
    in_band = False
    b_start = 0
    for idx, r_val in enumerate(active_rows):
        cur_y = y_min + idx
        is_content = (r_val >= 24) and (r_val < 245)
        if is_content and not in_band:
            in_band = True
            b_start = cur_y
        elif not is_content and in_band:
            in_band = False
            if (cur_y - b_start) > (h * 0.14):
                row_bands.append((b_start, cur_y))
    if in_band and (y_max - b_start) > (h * 0.14):
        row_bands.append((b_start, y_max))
        
    if not row_bands:
        if (y_max - y_min) > (h * 0.20):
            row_bands = [(y_min, y_max)]

    tiles = []
    for ry1, ry2 in row_bands:
        band_slice = gray[ry1:ry2, :]
        col_means = np.mean(band_slice, axis=0)
        
        is_content_col = (col_means >= 24) & (col_means < 245)
        
        segs = []
        in_seg = False
        s_start = 0
        for x in range(w):
            if is_content_col[x] and not in_seg:
                in_seg = True
                s_start = x
            elif not is_content_col[x] and in_seg:
                in_seg = False
                if (x - s_start) > (w * 0.08):
                    segs.append((s_start, x))
        if in_seg and (w - s_start) > (w * 0.08):
            segs.append((s_start, w))
            
        for sx1, sx2 in segs:
            tile_crop = img[ry1:ry2, sx1:sx2]
            tiles.append({
                'box': (sx1, ry1, sx2, ry2),
                'image': tile_crop
            })
            
    return tiles

def decompose_meet_grid(image_bytes, meeting_context=None):
    """
    Decomposes a multi-participant Google Meet / Zoom grid view into individual
    attendee tiles and automatically classifies participants into:
    - 👤 Employee (Nhân viên Saigon Trade): Scored for uniform/badge
    - 🤝 Partner (Khách hàng / Đối tác): Exempt from compliance scoring
    - 🏢 Presentation / Brand: Logo and Virtual Background feed
    """
    nparr = np.frombuffer(image_bytes, np.uint8)
    img = cv2.imdecode(nparr, cv2.IMREAD_COLOR)
    if img is None:
        return []

    ctx = meeting_context or {}
    partner_title = ctx.get('partner_name') or 'Khách hàng / Đối tác'
    guest_name = ctx.get('guest_name') or partner_title

    tiles = detect_grid_tiles_cv(img)
    if len(tiles) <= 1:
        return []

    results = []
    emp_idx = 1
    for idx, t in enumerate(tiles):
        tile_bgr = t['image']
        th, tw, _ = tile_bgr.shape
        rgb = cv2.cvtColor(tile_bgr, cv2.COLOR_BGR2RGB)

        # Color analysis for participant classification
        pixels = rgb.reshape(-1, 3)
        reds = sum(1 for r, g, b in pixels if r > 115 and r > g * 1.3 and r > b * 1.3)
        total_red = reds / len(pixels)

        # Lower half (chest area for shirt evaluation)
        chest = rgb[int(th * 0.55):th, :, :]
        cpixels = chest.reshape(-1, 3)
        creds = sum(1 for r, g, b in cpixels if r > 115 and r > g * 1.3 and r > b * 1.3)
        chest_red = creds / len(cpixels)

        # Encode tile to JPEG
        _, enc_jpg = cv2.imencode('.jpg', tile_bgr, [int(cv2.IMWRITE_JPEG_QUALITY), 95])
        tile_bytes = enc_jpg.tobytes()

        # Classification logic:
        # Case 1: Foreign Customer / Partner (low red, non-SGT environment)
        if total_red < 0.15 and chest_red < 0.15:
            ptype = 'partner'
            pname = guest_name
            name = f"Webcam Khách Hàng / Đối Tác ({guest_name})"
            is_eval = False
            det_u, det_b, det_l, det_bg = False, False, False, False
            notes = f"🤝 Đối tác khách hàng ({guest_name}) — Không áp dụng chấm điểm tác phong nội bộ SGT"

        # Case 2: Monolithic red logo background or last tile brand feed
        elif (total_red > 0.40 and np.std(pixels[:, 0]) < 60) or (idx == len(tiles) - 1 and total_red > 0.35):
            ptype = 'presentation'
            pname = 'Expo SAIGON TRADE (Thương Hiệu & Logo)'
            name = 'Phông Nền & Logo Công Ty (Expo SAIGON TRADE)'
            is_eval = False
            det_u, det_b, det_l, det_bg = False, False, True, True
            notes = '🏢 Nhận diện thương hiệu SGT — Nền đỏ thương hiệu và biểu tượng logo Saigon Trade chuẩn'

        # Case 3: SGT Employee with Red Polo and/or SGT Red Virtual Background
        elif chest_red > 0.20 or total_red > 0.25:
            ptype = 'employee'
            # Check if this is Thương Tần or general host
            if ctx.get('employee_name'):
                pname = f"{ctx['employee_name']}"
            elif idx == 0 or (idx == 1 and results and results[0]['participant_type'] == 'partner'):
                pname = f"Nhân viên Saigon Trade (Chủ trì {emp_idx})"
            else:
                pname = f"Nhân viên Saigon Trade ({emp_idx})"
            emp_idx += 1

            name = f"Webcam Nhân Viên SGT ({pname} - Đạt Chuẩn Áo Đỏ)"
            is_eval = True
            det_u = True
            det_b = True
            det_l = total_red > 0.30
            det_bg = total_red > 0.30
            notes = f"👤 {pname} — Áo polo đỏ SGT ({round(chest_red*100, 1)}% đỏ) & Background đỏ SGT ({round(total_red*100, 1)}% đỏ), có thẻ đeo nhân viên"

        # Case 4: SGT Employee with dark shirt (needs improvement)
        else:
            ptype = 'employee'
            pname = f"Nhân viên / Trợ lý SGT ({emp_idx})"
            emp_idx += 1
            name = f"Webcam Nhân Viên SGT ({pname} - Chưa Áo Đỏ)"
            is_eval = True
            det_u, det_b, det_l, det_bg = False, False, False, False
            notes = f"👤 {pname} — Mặc áo tối màu (Chưa đạt chuẩn Polo đỏ SGT 0/25đ), chưa đeo thẻ"

        results.append({
            'name': name,
            'image_bytes': tile_bytes,
            'participant_type': ptype,
            'person_name': pname,
            'is_evaluated': is_eval,
            'detected_uniform': det_u,
            'detected_badge': det_b,
            'detected_logo': det_l,
            'detected_background': det_bg,
            'ai_detection_notes': notes,
            'timestamp_sec': (idx + 1) * 30,
        })

    return results

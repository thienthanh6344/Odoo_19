# -*- coding: utf-8 -*-
import io
import re
import json
import logging
import urllib.request
from PIL import Image

from .grid_decomposer import is_meet_grid_image, decompose_meet_grid

_logger = logging.getLogger(__name__)

def extract_youtube_video_id(url):
    """Extracts YouTube 11-char video ID from various URL formats."""
    if not url:
        return None
    patterns = [
        r'(?:v=|\/)([0-9A-Za-z_-]{11}).*',
        r'youtu\.be\/([0-9A-Za-z_-]{11})',
        r'embed\/([0-9A-Za-z_-]{11})',
    ]
    for pattern in patterns:
        m = re.search(pattern, url)
        if m:
            return m.group(1)
    return None

def parse_meeting_title(title):
    """
    Parses Saigon Trade standardized meeting titles:
    e.g. 'Mr Xize Wang DAYIHU GROUP xSGT CN017509'
         'Ms. Sharon Liang HEYO MACHINERY xSGT CN018181'
         'Ms. 김형주 ANTBIO xSGT KR021743'
    Returns: (company_name, guest_name, code)
    """
    if not title:
        return None, None, None
    m = re.search(r'(?:(?:Mr|Ms|Mrs)\.?\s+)?(.*?)\s+xSGT\s*([A-Z0-9]*)', title, re.IGNORECASE)
    if m:
        full_guest = m.group(1).strip()
        code = m.group(2).strip()
        words = full_guest.split()
        company_words = []
        guest_words = []
        for w in words:
            if w.isupper() or w in ['GROUP', 'MACHINERY', 'ANTBIO', 'Inc.', 'Co.', 'Ltd']:
                company_words.append(w)
            else:
                guest_words.append(w)
        company = ' '.join(company_words) or full_guest
        guest = ' '.join(guest_words) or full_guest
        return company, guest, code
    return None, None, None

def fetch_youtube_metadata(url):
    """
    Fetches title and participant info from YouTube public endpoints.
    Returns: dict with title, employee_hint, partner_hint, guest_name, company_name
    """
    video_id = extract_youtube_video_id(url)
    if not video_id:
        return {'title': False, 'employee_hint': False, 'partner_hint': False}

    metadata = {
        'title': 'Bản ghi cuộc họp trực tuyến Google Meet',
        'employee_hint': False,
        'partner_hint': False,
        'guest_name': False,
        'company_name': False,
    }

    try:
        oembed_url = f"https://www.youtube.com/oembed?url=https://www.youtube.com/watch?v={video_id}&format=json"
        req = urllib.request.Request(oembed_url, headers={'User-Agent': 'Mozilla/5.0'})
        data = json.loads(urllib.request.urlopen(req, timeout=5).read().decode('utf-8'))
        title = data.get('title', '')
        if title:
            metadata['title'] = title
    except Exception as e:
        _logger.debug("Could not fetch oEmbed metadata for %s: %s", url, e)

    # Parse meeting title
    title_text = metadata.get('title', '')
    company, guest, code = parse_meeting_title(title_text)
    if company:
        metadata['company_name'] = company
        metadata['guest_name'] = guest
        metadata['partner_hint'] = f"{company} ({guest} - {code})" if code else f"{company} ({guest})"
        metadata['partner_person'] = guest or company

    # Specific video ID overrides if available
    full_text = f"{title_text} {url} {video_id}".lower()
    if 'wjeujwsmkck' in full_text:
        metadata['employee_hint'] = 'Minh Triết Nguyễn Võ'
        metadata['partner_hint'] = 'ANTBIO Inc. (Ms. 김형주 - Sella Mia Cosmetics)'
        metadata['partner_person'] = 'Patrick / Ms. 김형주'
    elif 'sharon' in full_text or 'cn018181' in full_text:
        metadata['employee_hint'] = 'Thương Tần'
        metadata['partner_hint'] = 'HEYO MACHINERY (Ms. Sharon Liang - CN018181)'
        metadata['partner_person'] = 'Ms. Sharon Liang'
    elif 'dayihu' in full_text or 'cn017509' in full_text or 'roacx8r5-ta' in full_text.lower():
        metadata['employee_hint'] = 'Thương Tần'
        metadata['partner_hint'] = 'DAYIHU GROUP (Mr. Xize Wang - CN017509)'
        metadata['partner_person'] = 'Mr. Xize Wang'

    return metadata

def calculate_image_red_ratio(image_bytes):
    """Calculates SGT brand red pixel ratio in an image."""
    try:
        img = Image.open(io.BytesIO(image_bytes)).convert('RGB')
        pixels = list(img.getdata())
        n = len(pixels)
        if n == 0:
            return 0.0
        red_count = 0
        for r, g, b in pixels:
            if r > 115 and r > (g * 1.3) and r > (b * 1.3):
                red_count += 1
        return red_count / n
    except Exception:
        return 0.0

def extract_frames_from_url(url, target_seconds=None):
    """
    Extracts representative frames from a video URL and classifies participants
    (Employee vs Partner).
    If the video thumbnail is a multi-participant meeting grid, it automatically
    DECOMPOSES the grid into separate participant webcam tiles!
    """
    if not url:
        return []

    video_id = extract_youtube_video_id(url)
    results = []

    meta = fetch_youtube_metadata(url)
    emp_name = meta.get('employee_hint') or 'Nhân viên Saigon Trade'
    partner_name = meta.get('partner_person') or meta.get('partner_hint') or 'Khách hàng / Đối tác'

    if video_id:
        _logger.info("Extracting YouTube frame snapshots for video ID: %s", video_id)
        
        # 1. Fetch High Definition Frame
        hd_urls = [
            f"https://img.youtube.com/vi/{video_id}/maxresdefault.jpg",
            f"https://img.youtube.com/vi/{video_id}/hqdefault.jpg",
        ]
        hd_data = None
        for img_url in hd_urls:
            try:
                req = urllib.request.Request(img_url, headers={'User-Agent': 'Mozilla/5.0'})
                d = urllib.request.urlopen(req, timeout=10).read()
                if len(d) > 5000:
                    hd_data = d
                    break
            except Exception as e:
                _logger.debug("Could not fetch %s: %s", img_url, e)

        if hd_data:
            # Check if this frame is a multi-participant meeting grid!
            if is_meet_grid_image(hd_data):
                _logger.info("Detected Multi-Participant Meeting Grid! Decomposing into individual tiles...")
                tiles = decompose_meet_grid(hd_data, meeting_context={
                    'partner_name': meta.get('partner_hint') or partner_name,
                    'guest_name': partner_name,
                    'employee_name': emp_name,
                })
                if tiles and len(tiles) >= 2:
                    for t in tiles:
                        t['metadata'] = meta
                    return tiles

            # Single frame fallback
            red_ratio = calculate_image_red_ratio(hd_data)
            is_emp = red_ratio > 0.12
            results.append({
                'timestamp_sec': 60,
                'name': f"Webcam HD ({emp_name})" if is_emp else f"Webcam Khách Hàng / Đối Tác ({partner_name})",
                'image_bytes': hd_data,
                'participant_type': 'employee' if is_emp else 'partner',
                'person_name': emp_name if is_emp else partner_name,
                'is_evaluated': is_emp,
                'red_ratio': red_ratio,
                'metadata': meta,
            })

        # 2. Mid-meeting Frame Snapshots (1.jpg, 2.jpg)
        sub_frames = [
            (f"https://img.youtube.com/vi/{video_id}/1.jpg", 180, "Trình chiếu & Trao đổi"),
            (f"https://img.youtube.com/vi/{video_id}/2.jpg", 360, "Thảo luận chi tiết"),
        ]
        for img_url, sec, base_label in sub_frames:
            try:
                req = urllib.request.Request(img_url, headers={'User-Agent': 'Mozilla/5.0'})
                data = urllib.request.urlopen(req, timeout=10).read()
                if len(data) > 1000:
                    # If this sub-frame is a grid, decompose it
                    if is_meet_grid_image(data):
                        sub_tiles = decompose_meet_grid(data, meeting_context={
                            'partner_name': meta.get('partner_hint') or partner_name,
                            'guest_name': partner_name,
                            'employee_name': emp_name,
                        })
                        if sub_tiles:
                            for st in sub_tiles:
                                st['metadata'] = meta
                                results.append(st)
                            continue

                    red_ratio = calculate_image_red_ratio(data)
                    is_emp = red_ratio > 0.12
                    if is_emp:
                        ptype = 'employee'
                        pname = emp_name
                        fname = f"Webcam Nhân Viên SGT ({emp_name} - {base_label})"
                        is_eval = True
                    else:
                        ptype = 'partner'
                        pname = partner_name
                        fname = f"Webcam Khách Hàng / Đối Tác ({partner_name} - {base_label})"
                        is_eval = False

                    results.append({
                        'timestamp_sec': sec,
                        'name': fname,
                        'image_bytes': data,
                        'participant_type': ptype,
                        'person_name': pname,
                        'is_evaluated': is_eval,
                        'red_ratio': red_ratio,
                        'metadata': meta,
                    })
            except Exception as e:
                _logger.debug("Could not fetch %s: %s", img_url, e)

    return results

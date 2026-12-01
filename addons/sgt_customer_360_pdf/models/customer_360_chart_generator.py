# -*- coding: utf-8 -*-
import base64


def generate_revenue_trend_svg(monthly_data):
    """
    Sinh mã SVG Vector biểu đồ cột kết hợp đường xu hướng doanh thu 12 tháng.
    Không phụ thuộc vào thư viện ngoài (matplotlib/numpy), tương thích hoàn hảo
    với Wkhtmltopdf và hiển thị sắc nét ở mọi độ phân giải.
    :param monthly_data: Danh sách dict [{'month_label': 'T12/25', 'amount': 15000000.0}, ...]
    :return: Chuỗi Base64 Data URI của ảnh SVG: data:image/svg+xml;base64,...
    """
    width = 720
    height = 200
    margin_top = 28
    margin_bottom = 32
    margin_left = 60
    margin_right = 20

    chart_w = width - margin_left - margin_right
    chart_h = height - margin_top - margin_bottom

    amounts = [d.get('amount', 0.0) for d in monthly_data]
    max_val = max(amounts + [1000000.0])
    scale_max = max_val * 1.25

    svg_lines = []
    svg_lines.append(f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} {height}" width="{width}" height="{height}">')
    svg_lines.append('<defs>')
    svg_lines.append('  <linearGradient id="barGrad" x1="0%" y1="0%" x2="0%" y2="100%">')
    svg_lines.append('    <stop offset="0%" stop-color="#2563eb"/>')
    svg_lines.append('    <stop offset="100%" stop-color="#1e3a8a"/>')
    svg_lines.append('  </linearGradient>')
    svg_lines.append('</defs>')

    # Nền biểu đồ
    svg_lines.append(f'<rect width="{width}" height="{height}" fill="#f8fafc" rx="6" stroke="#e2e8f0" stroke-width="1"/>')

    # Đường lưới ngang và nhãn trục Y
    grid_steps = 4
    for i in range(grid_steps + 1):
        y = margin_top + chart_h - (i * chart_h / grid_steps)
        val = i * scale_max / grid_steps
        if val >= 1e9:
            val_str = f"{val / 1e9:.1f} tỷ"
        elif val >= 1e6:
            val_str = f"{int(val / 1e6)} tr"
        elif val > 0:
            val_str = f"{int(val / 1e3)}k"
        else:
            val_str = "0 ₫"
        svg_lines.append(f'<line x1="{margin_left}" y1="{y:.1f}" x2="{width - margin_right}" y2="{y:.1f}" stroke="#e2e8f0" stroke-width="1" stroke-dasharray="3,3"/>')
        svg_lines.append(f'<text x="{margin_left - 8}" y="{y + 4:.1f}" font-family="Arial, sans-serif" font-size="9" fill="#64748b" text-anchor="end">{val_str}</text>')

    # Cột và Điểm biểu đồ
    n = len(monthly_data)
    slot_w = chart_w / n if n > 0 else chart_w
    bar_w = slot_w * 0.55

    points = []
    for idx, d in enumerate(monthly_data):
        cx = margin_left + idx * slot_w + slot_w / 2
        bx = cx - bar_w / 2
        amt = d.get('amount', 0.0)
        bh = (amt / scale_max) * chart_h if scale_max > 0 else 0
        by = margin_top + chart_h - bh

        points.append((cx, by))

        # Cột doanh thu
        if bh > 0:
            svg_lines.append(f'<rect x="{bx:.1f}" y="{by:.1f}" width="{bar_w:.1f}" height="{bh:.1f}" fill="url(#barGrad)" rx="3"/>')
        else:
            svg_lines.append(f'<rect x="{bx:.1f}" y="{margin_top + chart_h - 2:.1f}" width="{bar_w:.1f}" height="2" fill="#cbd5e1" rx="1"/>')

        # Nhãn giá trị trên đầu cột
        if amt > 0:
            if amt >= 1e9:
                lbl = f"{amt / 1e9:.1f}B"
            elif amt >= 1e6:
                lbl = f"{int(amt / 1e6)}M"
            else:
                lbl = f"{int(amt / 1e3)}k"
            svg_lines.append(f'<text x="{cx:.1f}" y="{by - 4:.1f}" font-family="Arial, sans-serif" font-size="8" font-weight="bold" fill="#1e3a8a" text-anchor="middle">{lbl}</text>')

        # Nhãn tháng trục X
        svg_lines.append(f'<text x="{cx:.1f}" y="{height - 11}" font-family="Arial, sans-serif" font-size="8.5" fill="#475569" text-anchor="middle">{d.get("month_label", "")}</text>')

    # Đường xu hướng (Trend line)
    if len(points) > 1:
        polyline_pts = ' '.join([f'{x:.1f},{y:.1f}' for x, y in points])
        svg_lines.append(f'<polyline points="{polyline_pts}" fill="none" stroke="#f59e0b" stroke-width="2.5" stroke-linecap="round" stroke-linejoin="round"/>')
        for x, y in points:
            svg_lines.append(f'<circle cx="{x:.1f}" cy="{y:.1f}" r="3.5" fill="#f59e0b" stroke="#ffffff" stroke-width="1.5"/>')

    svg_lines.append('</svg>')
    full_svg = '\n'.join(svg_lines)

    # Đóng gói thành Base64 Data URI
    b64_svg = base64.b64encode(full_svg.encode('utf-8')).decode('utf-8')
    return f"data:image/svg+xml;base64,{b64_svg}"

# -*- coding: utf-8 -*-
"""
Thuật toán chuyển đổi số tiền thành chữ Tiếng Việt chuẩn mực cho Báo giá & Hợp đồng thương mại SaigonTrade.
Tuân thủ quy tắc chính tả tiếng Việt trong kế toán và tài chính:
- Số 1 ở hàng đơn vị khi hàng chục > 1 đọc là 'mốt' (ví dụ: 21 -> hai mươi mốt).
- Số 5 ở hàng đơn vị khi hàng chục > 0 đọc là 'lăm' (ví dụ: 15 -> mười lăm, 25 -> hai mươi lăm).
- Hàng chục = 0 và hàng đơn vị > 0 đọc là 'lẻ' (ví dụ: 105 -> một trăm lẻ năm).
- Hàng trăm = 0 khi có hàng cao hơn đọc là 'không trăm' (ví dụ: 1.005.000 -> một triệu không trăm lẻ năm nghìn).
"""

DIGITS = ['', 'một', 'hai', 'ba', 'bốn', 'năm', 'sáu', 'bảy', 'tám', 'chín']
SCALES = ['', 'nghìn', 'triệu', 'tỷ', 'nghìn tỷ', 'triệu tỷ']


def _read_three_digits(n, has_higher):
    """Đọc nhóm 3 chữ số."""
    h = n // 100
    t = (n % 100) // 10
    u = n % 10
    res = []

    if h > 0:
        res.append(DIGITS[h] + ' trăm')
    elif has_higher:
        res.append('không trăm')

    if t > 1:
        res.append(DIGITS[t] + ' mươi')
        if u == 1:
            res.append('mốt')
        elif u == 5:
            res.append('lăm')
        elif u > 0:
            res.append(DIGITS[u])
    elif t == 1:
        res.append('mười')
        if u == 5:
            res.append('lăm')
        elif u > 0:
            res.append(DIGITS[u])
    elif t == 0:
        if u > 0:
            if h > 0 or has_higher:
                res.append('lẻ ' + DIGITS[u])
            else:
                res.append(DIGITS[u])

    return ' '.join(res)


def amount_to_vietnamese_words(number, currency_suffix="đồng chẵn."):
    """
    Chuyển đổi số tiền thành chữ tiếng Việt chuẩn.
    :param number: Số tiền nguyên hoặc float
    :param currency_suffix: Hậu tố tiền tệ (mặc định: 'đồng chẵn.')
    :return: Chuỗi chữ tiếng Việt viết hoa chữ cái đầu tiên
    """
    try:
        num = int(round(float(number or 0)))
    except (ValueError, TypeError):
        return "Không " + currency_suffix

    if num == 0:
        return "Không " + currency_suffix

    is_negative = num < 0
    num = abs(num)

    groups = []
    temp = num
    while temp > 0:
        groups.append(temp % 1000)
        temp //= 1000

    parts = []
    for i in range(len(groups) - 1, -1, -1):
        g = groups[i]
        if g > 0:
            has_higher = (i < len(groups) - 1)
            text = _read_three_digits(g, has_higher)
            scale = SCALES[i] if i < len(SCALES) else ''
            if scale:
                parts.append(text + ' ' + scale)
            else:
                parts.append(text)

    if not parts:
        return "Không " + currency_suffix

    result = ' '.join(parts).strip()
    result = result[0].upper() + result[1:] + ' ' + currency_suffix
    if is_negative:
        result = "Âm " + result[0].lower() + result[1:]
    return result

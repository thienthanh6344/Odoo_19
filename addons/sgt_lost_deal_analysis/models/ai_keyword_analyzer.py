# -*- coding: utf-8 -*-
import re
import unicodedata

def remove_accents(input_str):
    """Normalize and strip accents for robust Vietnamese keyword matching."""
    if not input_str:
        return ""
    nfkd_form = unicodedata.normalize('NFKD', input_str)
    return "".join([c for c in nfkd_form if not unicodedata.combining(c)]).lower()

class LostDealAIAnalyzer:
    """
    AI / Rule-based NLP Engine for Lost Deal Notes Categorization.
    Automatically classifies unstructured feedback into root-cause buckets,
    extracts key phrases, sentiment, and identifies competitor mentions.
    """

    CATEGORIES = {
        'pricing': {
            'label': 'Giá cả & Ngân sách (Pricing & Budget)',
            'keywords': [
                'giá', 'gia', 'đắt', 'dat', 'chi phí', 'chi phi', 'budget', 'ngân sách',
                'ngan sach', 'price', 'pricing', 'expensive', 'cost', 'cao quá', 'cao qua',
                'chiết khấu', 'chiet khau', 'giảm giá', 'giam gia', 'kinh phí', 'kinh phi',
                'không đủ tiền', 'khong du tien', 'tiền nong', 'tien nong', 'quá tải tài chính',
                'vượt ngân sách', 'vuot ngan sach', 'phí duy trì', 'phi duy tri', 'báo giá cao'
            ],
            'weight': 1.2
        },
        'product_fit': {
            'label': 'Tính năng & Sản phẩm (Product Fit & Features)',
            'keywords': [
                'tính năng', 'tinh nang', 'thiếu', 'thieu', 'không đáp ứng', 'khong dap ung',
                'chức năng', 'chuc nang', 'feature', 'function', 'custom', 'phức tạp',
                'phuc tap', 'khó dùng', 'kho dung', 'giao diện', 'giao dien', 'mobile app',
                'chưa hoàn thiện', 'lỗi', 'bug', 'chưa phù hợp', 'chua phu hop', 'khó tích hợp',
                'kho tich hop', 'không đồng bộ', 'khong dong bo', 'không mượt', 'nặng nề'
            ],
            'weight': 1.1
        },
        'competitor': {
            'label': 'Thua Đối thủ cạnh tranh (Competitor Win)',
            'keywords': [
                'đối thủ', 'doi thu', 'competitor', 'misa', 'viettel', 'base', '1office',
                'fast', 'bravo', 'sap', 'oracle', 'salesforce', 'zoho', 'bên khác', 'ben khac',
                'cty khác', 'cty khac', 'nhà cung cấp khác', 'nha cung cap khac',
                'chọn đơn vị khác', 'chon don vi khac', 'đã ký bên', 'da ky ben', 'đối tác khác'
            ],
            'weight': 1.3
        },
        'timing': {
            'label': 'Thời điểm & Hoãn dự án (Timing & Postponed)',
            'keywords': [
                'hoãn', 'hoan', 'hủy', 'huy', 'dừng', 'dung', 'delay', 'postpone',
                'sang năm', 'sang nam', 'quý sau', 'quy sau', 'chưa có nhu cầu', 'chua co nhu cau',
                'đóng băng', 'dong bang', 'chờ', 'cho', 'tạm dừng', 'tam dung', 'cắt giảm',
                'cat giam', 'chưa vội', 'chua voi', 'kế hoạch thay đổi', 'ke hoach thay doi'
            ],
            'weight': 1.0
        },
        'service': {
            'label': 'Dịch vụ & Tư vấn (Service & Responsiveness)',
            'keywords': [
                'chậm', 'cham', 'phản hồi lâu', 'phan hoi lau', 'thái độ', 'thai do',
                'chăm sóc', 'cham soc', 'support', 'hỗ trợ', 'ho tro', 'tư vấn', 'tu van',
                'nhiệt tình', 'liên hệ', 'lien he', 'bỏ bê', 'bo be', 'không chuyên nghiệp',
                'khong chuyen nghiep', 'demo kém', 'demo kem', 'trả lời muộn', 'tra loi muon'
            ],
            'weight': 1.1
        },
        'authority': {
            'label': 'Thẩm quyền & Phê duyệt (Authority & Decision Maker)',
            'keywords': [
                'sếp', 'sep', 'giám đốc', 'giam doc', 'bod', 'hội đồng', 'hoi dong',
                'không duyệt', 'khong duyet', 'người duyệt', 'nguoi duyet', 'thẩm quyền',
                'tham quyen', 'nội bộ', 'noi bo', 'tái cơ cấu', 'tai co cau', 'thay đổi nhân sự',
                'chưa có sự đồng thuận', 'chua co su dong thuan'
            ],
            'weight': 1.0
        }
    }

    COMPETITOR_MAP = {
        'misa': 'MISA',
        'viettel': 'Viettel Solutions',
        'base': 'Base.vn',
        '1office': '1Office',
        'fast': 'Fast Software',
        'bravo': 'Bravo Software',
        'salesforce': 'Salesforce',
        'sap': 'SAP ERP',
        'oracle': 'Oracle',
        'zoho': 'Zoho CRM',
    }

    NEGATIVE_WORDS = [
        'kém', 'kem', 'tệ', 'te', 'thất vọng', 'that vong', 'bực', 'buc', 'phức tạp',
        'phuc tap', 'lỗi', 'loi', 'quá đắt', 'qua dat', 'chậm chạp', 'cham chap', 'chán'
    ]

    CONSTRUCTIVE_WORDS = [
        'hẹn dịp khác', 'hen dip khac', 'sẽ xem xét lại', 'se xem xet lai', 'đề xuất',
        'cần nâng cấp', 'tiềm năng', 'tiem nang', 'khi nào hoàn thiện', 'giữ liên lạc',
        'cơ hội hợp tác sau', 'co hoi hop tac sau', 'góp ý', 'gop y', 'chúc công ty'
    ]

    @classmethod
    def analyze(cls, text):
        """
        Analyze the raw feedback string and return structured categorization:
        - category: pricing | product_fit | competitor | timing | service | authority | other
        - keywords: comma-separated list of top matching keywords
        - competitor_name: string name of recognized competitor (or None)
        - sentiment: negative | constructive | neutral
        - explanation: human-readable analysis summary
        """
        if not text or not text.strip():
            return {
                'category': 'other',
                'keywords': '',
                'competitor_name': None,
                'sentiment': 'neutral',
                'explanation': 'Chưa có thông tin ghi chú chi tiết.'
            }

        raw_lower = text.lower()
        clean_text = remove_accents(text)

        # 1. Score each category
        scores = {}
        matched_dict = {}

        for cat_key, cat_data in cls.CATEGORIES.items():
            matched = []
            score = 0.0
            for kw in cat_data['keywords']:
                kw_clean = remove_accents(kw)
                # Check raw or clean text
                if re.search(r'\b' + re.escape(kw) + r'\b', raw_lower) or re.search(r'\b' + re.escape(kw_clean) + r'\b', clean_text):
                    matched.append(kw)
                    score += 1.0 * cat_data['weight']

            scores[cat_key] = score
            matched_dict[cat_key] = matched

        # Find best category
        best_cat = 'other'
        best_score = 0.0
        for cat_key, score in scores.items():
            if score > best_score:
                best_score = score
                best_cat = cat_key

        top_keywords = matched_dict.get(best_cat, [])

        # 2. Extract competitor mention if any
        detected_competitor = None
        for comp_kw, comp_full in cls.COMPETITOR_MAP.items():
            if re.search(r'\b' + re.escape(comp_kw) + r'\b', clean_text):
                detected_competitor = comp_full
                if best_cat == 'other':
                    best_cat = 'competitor'
                break

        # 3. Sentiment detection
        sentiment = 'neutral'
        for nw in cls.NEGATIVE_WORDS:
            if nw in raw_lower or remove_accents(nw) in clean_text:
                sentiment = 'negative'
                break
        if sentiment == 'neutral':
            for cw in cls.CONSTRUCTIVE_WORDS:
                if cw in raw_lower or remove_accents(cw) in clean_text:
                    sentiment = 'constructive'
                    break

        # Explanation
        cat_label = cls.CATEGORIES.get(best_cat, {}).get('label', 'Nguyên nhân khác')
        kw_str = ", ".join(top_keywords[:5])
        comp_str = f" (Đối thủ: {detected_competitor})" if detected_competitor else ""
        explanation = f"AI phân loại: [{cat_label}]{comp_str}. Từ khóa nhận diện: [{kw_str or 'Nội dung chung'}]."

        return {
            'category': best_cat,
            'keywords': kw_str,
            'competitor_name': detected_competitor,
            'sentiment': sentiment,
            'explanation': explanation
        }

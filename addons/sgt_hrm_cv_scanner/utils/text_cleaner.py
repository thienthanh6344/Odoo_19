# -*- coding: utf-8 -*-
import re

def clean_stuck_words(text):
    if not text:
        return ""
    lower_chars = r"a-zàáâãèéêìíòóôõùúýỳỹỷọỏõóòọổỗốồộửữứừựảãáàạđêếềệểễâấầậẩẫăắằặẳẵôốồộổỗơớờợởỡ"
    upper_chars = r"A-ZÀÁÂÃÈÉÊÌÍÒÓÔÕÙÚÝỲỸỶỌỎÕÓÒỌỔỖỐỒỘỬỮỨỪỰẢÃÁÀẠĐÊẾỀỆỂỄÂẤẦẬẨẪĂẮẰẶẲẴÔỐỒỘỔỖƠỚỜỢỞỠ"
    
    # 1. Tách chữ thường đi liền với chữ hoa (nghệPhần -> nghệ Phần)
    text = re.sub(rf"([{lower_chars}])([{upper_chars}])", r"\1 \2", text)
    
    # 2. Tách các cụm từ dính chữ phổ biến của Odoo HRM và tiếng Việt
    stuck_patterns = [
        (r"\bKỹsư\b", "Kỹ sư"),
        (r"\bKỹnăng\b", "Kỹ năng"),
        (r"\bCôngnghệ\b", "Công nghệ"),
        (r"\bPhầnmềm\b", "Phần mềm"),
        (r"\bGiớitính\b", "Giới tính"),
        (r"\bNgônngữ\b", "Ngôn ngữ"),
        (r"\blậptrình\b", "lập trình"),
        (r"\bngônngữ\b", "ngôn ngữ"),
        (r"\bnghềnghiệp\b", "nghề nghiệp"),
        (r"\bSinhviên\b", "Sinh viên"),
        (r"\bĐạihọc\b", "Đại học"),
        (r"\bTrườngĐạihọc\b", "Trường Đại học"),
        (r"\bthựctập\b", "thực tập"),
        (r"\bchuyênmôn\b", "chuyên môn"),
        (r"\bpháttriển\b", "phát triển"),
        (r"\bkinhnghiệm\b", "kinh nghiệm"),
        (r"dựán", "dự án"),
        (r"sửdụng", "sử dụng"),
        (r"vịtrí", "vị trí"),
        (r"đểáp", "để áp"),
        (r"Khảnăng", "Khả năng"),
        (r"ngữlập", "ngữ lập"),
        (r"trịcơ", "trị cơ"),
        (r"địnhhướng", "định hướng"),
        (r"bằngAI", "bằng AI"),
    ]
    for pattern, replacement in stuck_patterns:
        text = re.sub(pattern, replacement, text, flags=re.IGNORECASE)
        
    # 3. Tách chữ hoa đi liền chữ thường (ví dụ: THỊMAI -> THỊ MAI)
    text = re.sub(r"\b(THỊ|VĂN|MINH|HOÀNG|HỮU|ĐỨC|QUỐC|ANH|MẠNH|XUÂN|THÀNH|NGỌC|TIẾN|HẢI|PHƯƠNG|THUÝ|THU|HÀ)([A-ZÀÁÂÃÈÉÊÌÍÒÓÔÕÙÚÝỲỸỶỌỎÕÓÒỌỔỖỐỒỘỬỮỨỪỰẢÃÁÀẠĐÊẾỀỆỂỄÂẤẦẬẨẪĂẮẰẶẲẴÔỐỒỘỔỖƠỚỜỢỞỠ]{2,})\b", r"\1 \2", text)
    
    # 4. Phục hồi các từ công nghệ tiếng Anh viết dạng CamelCase bị tách nhầm
    tech_restores = [
        ("Git Hub", "GitHub"),
        ("My SQL", "MySQL"),
        ("Java Script", "JavaScript"),
        ("Web Socket", "WebSocket"),
        ("Chat GPT", "ChatGPT"),
        ("Post Man", "Postman"),
        ("React JS", "ReactJS"),
        ("ASP.NET", "ASP.NET"),
    ]
    for incorrect, correct in tech_restores:
        text = text.replace(incorrect, correct)
        
    return text

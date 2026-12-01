# -*- coding: utf-8 -*-
import io
import logging

_logger = logging.getLogger(__name__)

try:
    from PyPDF2 import PdfReader
except ImportError:
    try:
        from PyPDF2 import PdfFileReader as PdfReader
    except ImportError:
        PdfReader = None

try:
    import fitz  # PyMuPDF
except ImportError:
    fitz = None

def extract_text_from_data(file_data, filename=None, env=None):
    """
    Extracts text from PDF, TXT, or Image file data (bytes).
    """
    extracted_text = ""
    is_pdf = filename and filename.lower().endswith('.pdf')
    is_txt = filename and filename.lower().endswith('.txt')
    is_img = filename and filename.lower().endswith(('.png', '.jpg', '.jpeg', '.tiff', '.bmp'))

    # Robust fallback header detection in case filename is not sent/available
    if not is_pdf and not is_txt and not is_img and file_data:
        if file_data.startswith(b'%PDF-'):
            is_pdf = True
            _logger.info("Auto-detected file type: PDF (via byte signature)")
        elif file_data.startswith(b'\x89PNG\r\n\x1a\n') or file_data.startswith(b'\xff\xd8\xff'):
            is_img = True
            _logger.info("Auto-detected file type: Image (via PNG/JPEG byte signature)")
        else:
            try:
                file_data.decode('utf-8')
                is_txt = True
                _logger.info("Auto-detected file type: TXT (via utf-8 decode signature)")
            except Exception:
                pass

    if is_pdf:
        # Try PyMuPDF (fitz) first
        if fitz:
            _logger.info("Attempting PDF text extraction using PyMuPDF (fitz)...")
            try:
                pdf_file = io.BytesIO(file_data)
                doc = fitz.open(stream=pdf_file, filetype="pdf")
                text_list = []
                for page in doc:
                    text_list.append(page.get_text())
                extracted_text = "\n".join(text_list)
                _logger.info("PyMuPDF successfully extracted %s characters.", len(extracted_text))
            except Exception as e:
                _logger.error("PyMuPDF extraction failed: %s", str(e))
                extracted_text = ""
        
        # Fallback to PyPDF2 if fitz failed or is not available
        if not extracted_text.strip():
            if PdfReader:
                _logger.info("PyMuPDF text was empty or failed. Falling back to PyPDF2...")
                try:
                    pdf_file = io.BytesIO(file_data)
                    reader = PdfReader(pdf_file)
                    text_list = []
                    for page in reader.pages:
                        page_text = page.extract_text()
                        if page_text:
                            text_list.append(page_text)
                    extracted_text = "\n".join(text_list)
                    _logger.info("PyPDF2 successfully extracted %s characters.", len(extracted_text))
                except Exception as e:
                    _logger.error("PyPDF2 fallback extraction failed: %s", str(e))
                    extracted_text = ""
            else:
                _logger.warning("PyPDF2 library is not available for fallback extraction.")
                
    elif is_txt:
        _logger.info("Extracting text from TXT file...")
        try:
            extracted_text = file_data.decode('utf-8')
        except Exception:
            try:
                extracted_text = file_data.decode('latin-1')
            except Exception:
                extracted_text = ""
                
    elif is_img:
        vision_success = False
        import base64
        import requests
        import json
        from .cv_parser import get_gemini_api_keys_list, get_gemini_model

        api_keys = get_gemini_api_keys_list(env)
        gemini_model = get_gemini_model(env)
        if api_keys:
            try:
                base64_image = base64.b64encode(file_data).decode('utf-8')
                
                # Determine mime type
                mime_type = "image/png"
                if filename:
                    fn_lower = filename.lower()
                    if fn_lower.endswith(('.jpg', '.jpeg')):
                        mime_type = "image/jpeg"
                    elif fn_lower.endswith('.webp'):
                        mime_type = "image/webp"
                    elif fn_lower.endswith('.heic'):
                        mime_type = "image/heic"
                    elif fn_lower.endswith('.heif'):
                        mime_type = "image/heif"

                for key_idx, api_key in enumerate(api_keys):
                    url = f"https://generativelanguage.googleapis.com/v1beta/models/{gemini_model}:generateContent?key={api_key}"
                    headers = {'Content-Type': 'application/json'}
                    payload = {
                        "contents": [{
                            "parts": [
                                {
                                    "text": "Trích xuất toàn bộ thông tin chữ viết (bao gồm cả chữ in và chữ viết tay) trong hình ảnh này thành văn bản tiếng Việt. Giữ nguyên định dạng và xuống dòng nếu có thể. Chỉ trả về văn bản được trích xuất từ ảnh, không thêm lời dẫn giải thích."
                                },
                                {
                                    "inlineData": {
                                        "mimeType": mime_type,
                                        "data": base64_image
                                    }
                                }
                            ]
                        }]
                    }
                    
                    try:
                        _logger.info("Attempting handwritten OCR using Google Gemini API (Key %d/%d)...", key_idx + 1, len(api_keys))
                        response = requests.post(url, json=payload, headers=headers, timeout=30)
                        if response.status_code == 200:
                            res_json = response.json()
                            vision_text = res_json['candidates'][0]['content']['parts'][0]['text'].strip()
                            if vision_text:
                                extracted_text = vision_text
                                _logger.info("Google Gemini API successfully extracted %s characters with Key %d.", len(extracted_text), key_idx + 1)
                                vision_success = True
                                break
                        elif response.status_code == 429:
                            _logger.warning("Gemini OCR API Key %d/%d exceeded quota (429). Trying next key...", key_idx + 1, len(api_keys))
                        else:
                            _logger.error("Gemini OCR API call with Key %d/%d failed with status code %s: %s", key_idx + 1, len(api_keys), response.status_code, response.text)
                    except Exception as e:
                        _logger.error("Error calling Gemini OCR API with Key %d/%d: %s", key_idx + 1, len(api_keys), str(e))
            except Exception as e:
                _logger.error("Error setting up Gemini OCR: %s", str(e))

        # Fallback to local pytesseract OCR if Gemini fails/is unavailable
        if not vision_success:
            _logger.info("Google Gemini Vision was unavailable or failed. Falling back to local pytesseract OCR...")
            try:
                from PIL import Image
                import pytesseract
                image = Image.open(io.BytesIO(file_data))
                extracted_text = pytesseract.image_to_string(image, lang='vie+eng')
                _logger.info("pytesseract successfully extracted %s characters.", len(extracted_text))
            except Exception as e:
                _logger.error("pytesseract OCR fallback extraction failed: %s", str(e))
                extracted_text = ""
    else:
        _logger.warning("Uploaded file format is not supported (only .pdf, .txt or images).")

    return extracted_text

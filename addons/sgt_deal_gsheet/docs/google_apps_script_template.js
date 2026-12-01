/**
 * Google Apps Script Webhook for Odoo 19 Deal Logging (Task 13)
 * ============================================================
 * HƯỚNG DẪN CÀI ĐẶT TRÊN GOOGLE SHEET:
 * 1. Mở Google Sheet cần log dữ liệu Deal.
 * 2. Đặt tên tab là "Deal Logs" (hoặc tên tùy chọn).
 * 3. Dòng 1 ghi 11 tiêu đề cột:
 *    [Deal ID, Deal Name, Contact, Phone, Email, Amount, Salesperson, Event, Event Location, Created Date, Sync Odoo2 Status]
 * 4. Vào menu: Tiện ích mở rộng (Extensions) > Apps Script.
 * 5. Dán toàn bộ mã nguồn bên dưới vào và lưu lại.
 * 6. Bấm nút "Triển khai" (Deploy) > "Tùy chọn triển khai mới" (New deployment).
 *    - Loại: "Ứng dụng web" (Web app).
 *    - Thực thi dưới dạng: "Tôi" (Me).
 *    - Ai có quyền truy cập: "Bất kỳ ai" (Anyone).
 * 7. Copy URL Web App được tạo và dán vào Odoo Settings (hoặc ir.config_parameter: sgt_deal_gsheet.webhook_url).
 */

function doPost(e) {
  try {
    if (!e || !e.postData || !e.postData.contents) {
      return ContentService.createTextOutput(JSON.stringify({
        status: "error",
        message: "No payload received"
      })).setMimeType(ContentService.MimeType.JSON);
    }

    var data = JSON.parse(e.postData.contents);
    var sheetName = data.sheet_name || "Deal Logs";
    var ss = data.spreadsheet_id ? SpreadsheetApp.openById(data.spreadsheet_id) : SpreadsheetApp.getActiveSpreadsheet();
    
    var sheet = ss.getSheetByName(sheetName);
    if (!sheet) {
      sheet = ss.insertSheet(sheetName);
      // Khởi tạo dòng tiêu đề nếu chưa có
      sheet.appendRow([
        "Deal ID", "Deal Name", "Contact", "Phone", "Email", 
        "Amount", "Salesperson", "Event", "Event Location", 
        "Created Date", "Sync Odoo2 Status"
      ]);
    }

    var rowValues = data.row;
    if (!Array.isArray(rowValues)) {
      return ContentService.createTextOutput(JSON.stringify({
        status: "error",
        message: "Missing 'row' array in payload"
      })).setMimeType(ContentService.MimeType.JSON);
    }

    sheet.appendRow(rowValues);

    return ContentService.createTextOutput(JSON.stringify({
      status: "success",
      message: "Row appended successfully",
      sheet_name: sheetName,
      last_row: sheet.getLastRow()
    })).setMimeType(ContentService.MimeType.JSON);

  } catch (err) {
    return ContentService.createTextOutput(JSON.stringify({
      status: "error",
      message: err.toString()
    })).setMimeType(ContentService.MimeType.JSON);
  }
}

function doGet(e) {
  return ContentService.createTextOutput(JSON.stringify({
    status: "ok",
    service: "Odoo 19 Deal Google Sheet Logger Webhook",
    timestamp: new Date().toISOString()
  })).setMimeType(ContentService.MimeType.JSON);
}

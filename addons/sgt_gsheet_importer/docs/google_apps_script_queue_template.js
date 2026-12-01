/**
 * Google Apps Script Webhook: Google Sheet as a CRM Import Queue (Task 14)
 * =======================================================================
 * HƯỚNG DẪN CÀI ĐẶT TRÊN GOOGLE SHEET:
 * 1. Mở file Google Sheet dùng làm hàng đợi import.
 * 2. Đặt tên tab là "Import Queue" (hoặc tên tùy chọn).
 * 3. Dòng 1 ghi 12 tiêu đề cột:
 *    [Row ID, Status, Deal Name, Contact Name, Phone, Email, Event, Amount, Retry Count, Odoo Deal ID, Processed At, Error Details]
 * 4. Vào menu: Tiện ích mở rộng (Extensions) > Apps Script.
 * 5. Dán toàn bộ mã nguồn bên dưới vào và lưu lại.
 * 6. Bấm nút "Triển khai" (Deploy) > "Tùy chọn triển khai mới" (New deployment).
 *    - Loại: "Ứng dụng web" (Web app).
 *    - Thực thi dưới dạng: "Tôi" (Me).
 *    - Ai có quyền truy cập: "Bất kỳ ai" (Anyone).
 * 7. Copy URL Web App được tạo và dán vào Odoo Settings (hoặc ir.config_parameter: sgt_gsheet_importer.webhook_url).
 */

function doPost(e) {
  try {
    if (!e || !e.postData || !e.postData.contents) {
      return responseJSON({ status: "error", message: "No payload received" });
    }

    var data = JSON.parse(e.postData.contents);
    var action = data.action || "fetch_candidates";
    var sheetName = data.sheet_name || "Import Queue";
    var ss = data.spreadsheet_id ? SpreadsheetApp.openById(data.spreadsheet_id) : SpreadsheetApp.getActiveSpreadsheet();
    var sheet = ss.getSheetByName(sheetName);

    if (!sheet) {
      return responseJSON({ status: "error", message: "Sheet not found: " + sheetName });
    }

    // -----------------------------------------------------------------------
    // ACTION 1: FETCH CANDIDATES (NEW or retriable ERROR)
    // -----------------------------------------------------------------------
    if (action === "fetch_candidates") {
      var batchSize = data.batch_size || 20;
      var maxRetries = data.max_retries || 3;
      var lastRow = sheet.getLastRow();
      if (lastRow < 2) {
        return responseJSON({ status: "success", rows: [] });
      }

      var values = sheet.getRange(2, 1, lastRow - 1, 12).getValues();
      var candidates = [];

      for (var i = 0; i < values.length; i++) {
        var row = values[i];
        var rowIdx = i + 2; // 1-based index in sheet
        var rowId = String(row[0] || ("ROW-" + rowIdx)).trim();
        var status = String(row[1] || "").toUpperCase().trim();
        var retryCount = parseInt(row[8], 10) || 0;

        // Chỉ đọc NEW hoặc ERROR có retry_count < maxRetries
        if (status === "NEW" || (status === "ERROR" && retryCount < maxRetries)) {
          candidates.push({
            row_index: rowIdx,
            row_id: rowId,
            status: status,
            deal_name: String(row[2] || "").trim(),
            contact_name: String(row[3] || "").trim(),
            phone: String(row[4] || "").trim(),
            email: String(row[5] || "").trim(),
            event: String(row[6] || "").trim(),
            amount: parseFloat(row[7]) || 0.0,
            retry_count: retryCount,
            odoo_deal_id: String(row[9] || "").trim(),
          });
          if (candidates.length >= batchSize) {
            break;
          }
        }
      }

      return responseJSON({ status: "success", count: candidates.length, rows: candidates });
    }

    // -----------------------------------------------------------------------
    // ACTION 2: UPDATE ROW STATE (Lock to PROCESSING, or complete to DONE / ERROR)
    // -----------------------------------------------------------------------
    if (action === "update_row") {
      var rowIdx = parseInt(data.row_index, 10);
      if (!rowIdx || rowIdx < 2) {
        return responseJSON({ status: "error", message: "Invalid row_index" });
      }

      var newStatus = String(data.status || "").toUpperCase().trim();
      sheet.getRange(rowIdx, 2).setValue(newStatus); // Col 2: Status

      if (data.odoo_deal_id !== undefined && data.odoo_deal_id !== null) {
        sheet.getRange(rowIdx, 10).setValue(data.odoo_deal_id); // Col 10: Odoo Deal ID
      }
      if (data.retry_count !== undefined && data.retry_count !== null) {
        sheet.getRange(rowIdx, 9).setValue(data.retry_count); // Col 9: Retry Count
      }
      if (data.error_details !== undefined && data.error_details !== null) {
        sheet.getRange(rowIdx, 12).setValue(data.error_details); // Col 12: Error Details
      }

      var timestamp = data.processed_at || new Date().toISOString();
      sheet.getRange(rowIdx, 11).setValue(timestamp); // Col 11: Processed At

      return responseJSON({
        status: "success",
        message: "Row " + rowIdx + " updated to " + newStatus,
        row_index: rowIdx,
      });
    }

    return responseJSON({ status: "error", message: "Unsupported action: " + action });

  } catch (err) {
    return responseJSON({ status: "error", message: err.toString() });
  }
}

function responseJSON(obj) {
  return ContentService.createTextOutput(JSON.stringify(obj)).setMimeType(ContentService.MimeType.JSON);
}

function doGet(e) {
  return responseJSON({
    status: "ok",
    service: "Odoo 19 Google Sheet CRM Queue Importer Webhook",
    timestamp: new Date().toISOString()
  });
}

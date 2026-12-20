/**
 * Google Apps Script Web App webhook for PRIVATE Google Sheets sync.
 *
 * Setup (~2 minutes, NO Google Cloud Console needed):
 * 1. Create a Google Sheet and keep sharing set to PRIVATE ("Only me").
 * 2. Open Extensions -> Apps Script.
 * 3. Delete any default code and paste this entire file.
 * 4. Click Project Settings (gear icon) -> Script Properties -> Add:
 *      Property: WEBHOOK_SECRET
 *      Value:    <a long random string, matching SHEET_WEBHOOK_SECRET in .env.local>
 * 5. Click Deploy -> New deployment -> Type: Web app
 *      Execute as: Me
 *      Who has access: Anyone   (requests are protected by WEBHOOK_SECRET!)
 * 6. Copy the Web App URL into SHEET_WEBHOOK_URL in .env.local and set SHEET_BACKEND=apps_script.
 */

var HEADERS = [
  'Job ID',
  'Company',
  'Role',
  'Location',
  'Work Mode',
  'Source',
  'Match Score',
  'Eligibility',
  'Status',
  'Form Status',
  'Matched Skills',
  'Missing Skills (To Learn)',
  'Prep / AI Summary',
  'Discovered Date',
  'Applied Date',
  'Resume File',
  'Job URL',
  'Notes',
  'Last Updated'
];

function jsonResponse(obj) {
  return ContentService
    .createTextOutput(JSON.stringify(obj))
    .setMimeType(ContentService.MimeType.JSON);
}

function getOrCreateSheets() {
  var ss = SpreadsheetApp.getActiveSpreadsheet();
  var apps = ss.getSheetByName('Applications');
  if (!apps) {
    apps = ss.insertSheet('Applications');
    apps.appendRow(HEADERS);
    apps.getRange(1, 1, 1, HEADERS.length)
      .setFontWeight('bold')
      .setBackground('#1e293b')
      .setFontColor('#ffffff');
    apps.setFrozenRows(1);
  } else {
    // Keep header row up to date when new columns are added
    apps.getRange(1, 1, 1, HEADERS.length)
      .setValues([HEADERS])
      .setFontWeight('bold')
      .setBackground('#1e293b')
      .setFontColor('#ffffff');
  }

  var summary = ss.getSheetByName('Summary');
  if (!summary) {
    summary = ss.insertSheet('Summary');
    summary.getRange('A1:B1').setValues([['Stage', 'Count']])
      .setFontWeight('bold')
      .setBackground('#334155')
      .setFontColor('#ffffff');
    summary.getRange('A2:B8').setValues([
      ['discovered', '=COUNTIF(Applications!I:I, "discovered")'],
      ['shortlisted', '=COUNTIF(Applications!I:I, "shortlisted")'],
      ['applying', '=COUNTIF(Applications!I:I, "applying")'],
      ['applied', '=COUNTIF(Applications!I:I, "applied")'],
      ['interview', '=COUNTIF(Applications!I:I, "interview")'],
      ['rejected', '=COUNTIF(Applications!I:I, "rejected")'],
      ['Total', '=COUNTA(Applications!A:A)-1']
    ]);
  }
  return apps;
}

function doPost(e) {
  try {
    var payload = JSON.parse(e.postData.contents || '{}');
    var expected = PropertiesService.getScriptProperties().getProperty('WEBHOOK_SECRET') || '';
    if (!expected || payload.secret !== expected) {
      return jsonResponse({ ok: false, error: 'Unauthorized' });
    }

    var sheet = getOrCreateSheets();
    var records = payload.records || (payload.record ? [payload.record] : []);
    if (!records.length && payload.action === 'ping') {
      return jsonResponse({ ok: true, message: 'pong' });
    }

    var lastRow = sheet.getLastRow();
    var existingIds = {};
    if (lastRow > 1) {
      var idValues = sheet.getRange(2, 1, lastRow - 1, 1).getValues();
      for (var i = 0; i < idValues.length; i++) {
        existingIds[String(idValues[i][0])] = i + 2;
      }
    }

    var upserted = 0;
    for (var r = 0; r < records.length; r++) {
      var rec = records[r];
      var row = [
        String(rec.job_id || ''),
        rec.company || '',
        rec.title || '',
        rec.location || '',
        rec.work_mode || '',
        rec.source_name || '',
        rec.match_score != null ? rec.match_score : '',
        rec.eligibility_status || '',
        rec.status || '',
        rec.draft_status || '',
        rec.matched_skills || '',
        rec.missing_skills || '',
        rec.prep_summary || '',
        rec.discovered_at || '',
        rec.applied_at || '',
        rec.resume_file || '',
        rec.canonical_url || '',
        rec.notes || '',
        new Date().toISOString()
      ];

      var rowNum = existingIds[String(rec.job_id)];
      if (rowNum) {
        sheet.getRange(rowNum, 1, 1, HEADERS.length).setValues([row]);
      } else {
        sheet.appendRow(row);
        existingIds[String(rec.job_id)] = sheet.getLastRow();
      }
      upserted++;
    }

    return jsonResponse({ ok: true, upserted: upserted });
  } catch (err) {
    return jsonResponse({ ok: false, error: String(err) });
  }
}

function doGet() {
  return jsonResponse({ ok: true, status: 'Job Agent Webhook Active' });
}

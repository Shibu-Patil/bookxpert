/**
 * Sales & Inventory mail webhook — paste this as the ONLY code in the Apps Script project.
 * Deploy: Deploy -> New deployment -> Web app, Execute as: Me, Access: Anyone.
 * Run setupSecret() once after pasting, then redeploy a NEW version.
 * Sends mail from the Gmail account that owns the script (MailApp quota applies).
 */
const SIMS_WEBHOOK_SECRET = 'REPLACE_WITH_YOUR_WEBHOOK_SECRET';

function setupSecret() {
  PropertiesService.getScriptProperties().setProperty('SIMS_WEBHOOK_SECRET', SIMS_WEBHOOK_SECRET);
}

function doPost(e) {
  let data;
  try {
    data = JSON.parse(e.postData.contents);
  } catch (error) {
    return jsonResponse({ ok: false, error: 'invalid json' });
  }

  const expected = PropertiesService.getScriptProperties().getProperty('SIMS_WEBHOOK_SECRET') || SIMS_WEBHOOK_SECRET;
  if (!expected || data.secret !== expected) {
    return jsonResponse({ ok: false, error: 'unauthorized' });
  }

  try {
    MailApp.sendEmail({
      to: data.to,
      subject: data.subject,
      body: data.text,
      name: 'Sales & Inventory System',
    });
    return jsonResponse({ ok: true });
  } catch (error) {
    return jsonResponse({ ok: false, error: String(error) });
  }
}

function jsonResponse(payload) {
  return ContentService.createTextOutput(JSON.stringify(payload))
    .setMimeType(ContentService.MimeType.JSON);
}

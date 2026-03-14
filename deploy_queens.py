#!/usr/bin/env python3
"""
Queens African Hair Braiding — SINGLE Combined Workflow
=======================================================
ONE workflow, TWO independent trigger paths:

  PATH 1 — Booking (Webhook trigger):
    Webhook → Prepare → Fan-out:
      ├─ SMS confirmation
      ├─ Email confirmation
      ├─ Save Booking (Sheets)
      ├─ Save Client (Sheets)
      ├─ Notify Owner
      └─ Wait (24h before appt) → SMS 24h + Email 24h → Mark 24h → Wait (2h before) → SMS 2h + Email 2h → Mark 2h

  PATH 2 — Monthly Report (Schedule trigger):
    1st of Month 8AM → Get Bookings (Sheets) → Generate Report → Email Report to Owner
"""

import requests, time

import re as _re

def n8n_expr(s):
    """Convert {{ $json.field }} → ${$json.field} and wrap in n8n =` ` expression."""
    s = _re.sub(r'\{\{\s*(\$[^\}]+?)\s*\}\}', r'${\1}', s)
    return '=`' + s + '`'


# ─── CONFIG ───────────────────────────────────────────────────────────────────
API_URL  = "https://rossan.app.n8n.cloud"
API_KEY  = ("eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9"
            ".eyJzdWIiOiI3NjE5YWY1Zi0wOTdhLTQ0M2YtYjE1OC04MWY0YzQwOWQzZjYiLCJpc3MiOiJuOG4iLCJhdWQiOiJwdWJsaWMtYXBpIiwiaWF0IjoxNzcwNDM3MjA1LCJleHAiOjE3NzI5NTY4MDB9"
            ".CWIP2610t0-sSlF4CGiSy3Sf9_GhtzjtyaBJ-c2LygU")
HEADERS  = {"X-N8N-API-KEY": API_KEY, "Content-Type": "application/json"}

TWILIO_CRED = {"id": "05pix7qg8TEdNT08", "name": "Twilio account"}
SMTP_CRED   = {"id": "4sYiKs1GFSvI4sxQ", "name": "SMTP account"}
SHEETS_CRED = {"id": "UXGzt0jGfgbDijpC", "name": "Google Sheets account 2"}

SHEETS_DOC_ID = "1Wp5vGXkFFdSTFurkafRz_y57QM6PaG8riChZViQ3DbA"
BOOKINGS_TAB  = "Queens_Bookings"
CLIENTS_TAB   = "Queens_Clients"

TWILIO_FROM  = "+18552662858"
FROM_EMAIL   = "karlangdiate@gmail.com"
OWNER_EMAIL  = "kjaiteh9@gmail.com"

# IDs of the old separate workflows to delete after combined deploy
OLD_WORKFLOW_IDS = [
    "UNvJuTtIeYKJO9aD",   # Queens_Complete_Automation (previous - replacing on redeploy)
]


# ─── HELPERS ──────────────────────────────────────────────────────────────────
def doc(doc_id):
    return {"__rl": True, "mode": "id", "value": doc_id}

def tab(name):
    return {"__rl": True, "mode": "byName", "value": name}

def delete_old_workflow(wf_id):
    print(f"  🗑  Removing old workflow {wf_id}...")
    # deactivate first (ignore errors)
    requests.post(f"{API_URL}/api/v1/workflows/{wf_id}/deactivate", headers=HEADERS)
    time.sleep(0.8)
    r = requests.delete(f"{API_URL}/api/v1/workflows/{wf_id}", headers=HEADERS)
    if r.status_code in (200, 204):
        print(f"     ✅ Deleted")
    else:
        print(f"     ⚠️  {r.status_code}: {r.text[:120]}")

def deploy(wf):
    print(f"\n📤 Deploying: {wf['name']} ...")
    r = requests.post(f"{API_URL}/api/v1/workflows", headers=HEADERS, json=wf)
    if r.status_code not in (200, 201):
        print(f"   ❌ {r.status_code}: {r.text[:400]}")
        return None
    wf_id = r.json().get("id")
    print(f"   ✅ Created — ID: {wf_id}")
    time.sleep(1.5)
    a = requests.post(f"{API_URL}/api/v1/workflows/{wf_id}/activate", headers=HEADERS)
    print(f"   {'✅ Activated' if a.status_code == 200 else '⚠️  Activation: ' + str(a.status_code)}")
    return wf_id


# ─── EMAIL TEMPLATES ──────────────────────────────────────────────────────────

CONFIRM_HTML = """\
<div style="font-family:Arial,sans-serif;background:#FAF4ED;padding:20px">
<div style="background:#fff;border-radius:16px;max-width:560px;margin:0 auto;overflow:hidden;box-shadow:0 4px 24px rgba(91,26,138,.15)">
  <div style="background:linear-gradient(135deg,#3A0F5C,#5B1A8A);padding:32px;text-align:center">
    <div style="font-size:48px">👑</div>
    <div style="color:#D4AF37;font-size:22px;font-weight:bold;margin-top:8px">Queens African Hair Braiding</div>
    <div style="color:rgba(255,255,255,.75);font-size:13px;margin-top:6px">Appointment Confirmed ✨</div>
  </div>
  <div style="padding:32px">
    <p style="font-size:17px;color:#3B1F0A;font-weight:bold">Hi {{ $json.firstName }}, you're all booked! 🎉</p>
    <p style="color:#6B7280;font-size:14px">Here are your appointment details:</p>
    <div style="background:#F5EDF8;border-left:4px solid #5B1A8A;border-radius:8px;padding:20px;margin:16px 0">
      <table style="width:100%;font-size:14px">
        <tr><td style="color:#6B7280;width:120px;padding:5px 0">Service</td><td style="font-weight:600">{{ $json.service }}</td></tr>
        <tr><td style="color:#6B7280;padding:5px 0">Date</td><td style="font-weight:600">{{ $json.apptDateFormatted }}</td></tr>
        <tr><td style="color:#6B7280;padding:5px 0">Time</td><td style="font-weight:600">{{ $json.apptTime }}</td></tr>
        <tr><td style="color:#6B7280;padding:5px 0">Location</td><td style="font-weight:600">376 MLK Jr Dr, Statesboro GA</td></tr>
        <tr><td style="color:#6B7280;padding:5px 0">Booking ID</td><td style="font-weight:600">{{ $json.bookingId }}</td></tr>
      </table>
    </div>
    <div style="background:#FFF9E6;border:1px solid #D4AF37;border-radius:8px;padding:16px;margin:20px 0;font-size:13px;color:#3B1F0A">
      ⏰ <strong>Reminders coming your way!</strong> We'll send you a reminder <strong>24 hours before</strong> and again <strong>2 hours before</strong> your appointment.
    </div>
    <p style="color:#6B7280;font-size:13px">Need to reschedule? Call us at <strong>(912) 441-5924</strong> at least 24h in advance.</p>
  </div>
  <div style="background:#3A0F5C;padding:18px 32px;text-align:center;color:rgba(255,255,255,.6);font-size:12px">
    Queens African Hair Braiding · 376 MLK Jr Dr, Statesboro GA · (912) 441-5924
  </div>
</div></div>"""

REMIND_24H_HTML = """\
<div style="font-family:Arial,sans-serif;background:#FAF4ED;padding:20px">
<div style="background:#fff;border-radius:16px;max-width:560px;margin:0 auto;overflow:hidden;box-shadow:0 4px 24px rgba(91,26,138,.15)">
  <div style="background:linear-gradient(135deg,#3A0F5C,#5B1A8A);padding:28px;text-align:center;color:#fff">
    <div style="font-size:40px">⏰</div>
    <div style="color:#D4AF37;font-size:18px;font-weight:bold;margin-top:6px">Your Appointment is Tomorrow!</div>
  </div>
  <div style="padding:28px">
    <p style="font-size:16px;color:#3B1F0A;font-weight:bold">Hi {{ $json.firstName }}! Just a friendly reminder 👑</p>
    <div style="background:#F5EDF8;border-left:4px solid #5B1A8A;border-radius:8px;padding:18px;margin:16px 0">
      <table style="width:100%;font-size:14px">
        <tr><td style="color:#6B7280;width:100px;padding:5px 0">Service</td><td style="font-weight:600">{{ $json.service }}</td></tr>
        <tr><td style="color:#6B7280;padding:5px 0">Date</td><td style="font-weight:600">{{ $json.apptDateFormatted }}</td></tr>
        <tr><td style="color:#6B7280;padding:5px 0">Time</td><td style="font-weight:600">{{ $json.apptTime }}</td></tr>
        <tr><td style="color:#6B7280;padding:5px 0">Location</td><td style="font-weight:600">376 MLK Jr Dr, Statesboro GA</td></tr>
      </table>
    </div>
    <p style="color:#6B7280;font-size:13px">Need to cancel or reschedule? Call <strong>(912) 441-5924</strong> ASAP.</p>
    <p style="color:#6B7280;font-size:13px">We're excited to see you tomorrow! 🌟</p>
  </div>
  <div style="background:#3A0F5C;padding:16px;text-align:center;color:rgba(255,255,255,.6);font-size:12px">
    Queens African Hair Braiding · (912) 441-5924
  </div>
</div></div>"""

REMIND_2H_HTML = """\
<div style="font-family:Arial,sans-serif;background:#FAF4ED;padding:20px">
<div style="background:#fff;border-radius:16px;max-width:560px;margin:0 auto;overflow:hidden;box-shadow:0 4px 24px rgba(91,26,138,.15)">
  <div style="background:linear-gradient(135deg,#D4AF37,#F0D060);padding:28px;text-align:center">
    <div style="font-size:40px">🚨</div>
    <div style="font-size:18px;font-weight:bold;color:#3A0F5C;margin-top:6px">Starting in 2 Hours!</div>
  </div>
  <div style="padding:28px">
    <p style="font-size:16px;color:#3B1F0A;font-weight:bold">Hi {{ $json.firstName }}! Your appointment starts soon 👑</p>
    <div style="background:#FFF9E6;border-left:4px solid #D4AF37;border-radius:8px;padding:18px;margin:16px 0">
      <table style="width:100%;font-size:14px">
        <tr><td style="color:#6B7280;width:100px;padding:5px 0">Service</td><td style="font-weight:600">{{ $json.service }}</td></tr>
        <tr><td style="color:#6B7280;padding:5px 0">Time</td><td style="font-weight:600">{{ $json.apptTime }}</td></tr>
        <tr><td style="color:#6B7280;padding:5px 0">Location</td><td style="font-weight:600">376 MLK Jr Dr, Statesboro GA</td></tr>
      </table>
    </div>
    <p style="color:#6B7280;font-size:13px">🗺️ <a href="https://maps.google.com/?q=376+MLK+Jr+Dr+Statesboro+GA" style="color:#5B1A8A">Get Directions →</a></p>
    <p style="color:#6B7280;font-size:13px">See you soon — we can't wait to make you look amazing! 🌟</p>
  </div>
  <div style="background:#3A0F5C;padding:16px;text-align:center;color:rgba(255,255,255,.6);font-size:12px">
    Queens African Hair Braiding · (912) 441-5924
  </div>
</div></div>"""

REPORT_HTML = """\
<div style="font-family:Arial,sans-serif;background:#FAF4ED;padding:20px">
<div style="background:#fff;border-radius:16px;max-width:600px;margin:0 auto;overflow:hidden;box-shadow:0 4px 24px rgba(91,26,138,.15)">
  <div style="background:linear-gradient(135deg,#3A0F5C,#5B1A8A);padding:32px;text-align:center;color:#fff">
    <div style="font-size:40px">📊</div>
    <div style="color:#D4AF37;font-size:20px;font-weight:bold;margin-top:8px">Monthly Performance Report</div>
    <div style="color:rgba(255,255,255,.75);font-size:14px;margin-top:4px">Queens African Hair Braiding — {{ $json.monthName }}</div>
  </div>
  <div style="padding:32px">
    <table style="width:100%;border-collapse:collapse;margin-bottom:24px">
      <tr>
        <td style="background:#F5EDF8;border-radius:12px;padding:20px;text-align:center;width:25%">
          <div style="font-size:28px;font-weight:bold;color:#5B1A8A">{{ $json.totalBookings }}</div>
          <div style="font-size:11px;color:#6B7280;margin-top:4px;text-transform:uppercase">Total Bookings</div>
        </td>
        <td style="width:2%"></td>
        <td style="background:#F5EDF8;border-radius:12px;padding:20px;text-align:center;width:25%">
          <div style="font-size:28px;font-weight:bold;color:#5B1A8A">{{ $json.uniqueClients }}</div>
          <div style="font-size:11px;color:#6B7280;margin-top:4px;text-transform:uppercase">Unique Clients</div>
        </td>
        <td style="width:2%"></td>
        <td style="background:#FFF9E6;border-radius:12px;padding:20px;text-align:center;width:25%">
          <div style="font-size:28px;font-weight:bold;color:#D4AF37">{{ $json.revenueEstimate }}</div>
          <div style="font-size:11px;color:#6B7280;margin-top:4px;text-transform:uppercase">Est. Revenue</div>
        </td>
        <td style="width:2%"></td>
        <td style="background:#FFF0F0;border-radius:12px;padding:20px;text-align:center;width:25%">
          <div style="font-size:28px;font-weight:bold;color:#EF4444">{{ $json.cancelledCount }}</div>
          <div style="font-size:11px;color:#6B7280;margin-top:4px;text-transform:uppercase">Cancellations</div>
        </td>
      </tr>
    </table>
    <h3 style="color:#3B1F0A;font-size:15px;margin:0 0 8px">🏆 Top Services This Month</h3>
    <p style="color:#6B7280;font-size:13px;line-height:1.7">{{ $json.topServicesText }}</p>
    <p style="color:#9CA3AF;font-size:11px;margin-top:24px">* Revenue estimate based on average service midpoint prices. Generated automatically on {{ $json.reportDate }}.</p>
  </div>
  <div style="background:#3A0F5C;padding:18px;text-align:center;color:rgba(255,255,255,.6);font-size:12px">
    Queens African Hair Braiding · 376 MLK Jr Dr, Statesboro GA · (912) 441-5924
  </div>
</div></div>"""


# ─── CODE NODES ───────────────────────────────────────────────────────────────

PREPARE_CODE = r"""
const raw = $input.first().json;
const body = raw.body || raw;

const now = new Date();
const bookingId = 'QB-' + Date.now();

let phone = String(body.phone || '').replace(/\D/g, '');
if (phone.length === 10)                          phone = '+1' + phone;
else if (phone.length === 11 && phone[0] === '1') phone = '+' + phone;
else if (phone.length > 0)                        phone = '+' + phone;

const apptDate = String(body.apptDate || '');
let apptDateFormatted = apptDate;
try {
  const d = new Date(apptDate + 'T12:00:00');
  apptDateFormatted = d.toLocaleDateString('en-US', {
    weekday: 'long', year: 'numeric', month: 'long', day: 'numeric'
  });
} catch(e) {}

const apptTime = String(body.apptTime || '9:00 AM');
function to24h(t) {
  const m = t.match(/(\d+):(\d+)\s*(AM|PM)/i);
  if (!m) return '09:00';
  let h = parseInt(m[1]);
  if (m[3].toUpperCase() === 'PM' && h !== 12) h += 12;
  if (m[3].toUpperCase() === 'AM' && h === 12) h = 0;
  return h.toString().padStart(2,'0') + ':' + m[2];
}
const apptDateTime = new Date(`${apptDate}T${to24h(apptTime)}:00`);
const remind24hAt  = new Date(apptDateTime.getTime() - 24 * 3600000).toISOString();
const remind2hAt   = new Date(apptDateTime.getTime() -  2 * 3600000).toISOString();

const firstName = String(body.firstName || '').trim();
const lastName  = String(body.lastName  || '').trim();
const fullName  = (body.fullName || (firstName + ' ' + lastName)).trim();
const email     = String(body.email   || '').trim();
const service   = String(body.service || '').trim();
const notes     = String(body.notes   || '').trim();
const clientId  = 'CL-' + now.getTime();

// ── Pre-build all SMS & email content inside the Code node ─────
// (n8n template literals in expression fields are unreliable — build here instead)

const smsConfirm = 'Hi ' + firstName + '! 👑 Queens African Hair Braiding confirms your '
  + service + ' on ' + apptDateFormatted + ' at ' + apptTime
  + '. 📍 376 MLK Jr Dr, Statesboro GA. Questions? Call (912) 441-5924. See you soon! 🌟';

const sms24h = 'Hi ' + firstName + '! ⏰ Reminder: Your ' + service
  + ' at Queens African Hair Braiding is TOMORROW at ' + apptTime
  + '. 📍 376 MLK Jr Dr, Statesboro GA. See you then! 👑';

const sms2h = 'Hi ' + firstName + '! 🚨 Your ' + service
  + ' at Queens African Hair Braiding starts in ~2 hours (' + apptTime
  + '). 📍 376 MLK Jr Dr, Statesboro GA. See you soon! 🌟';

const ownerSubject = '📅 New Booking: ' + fullName + ' — ' + service;
const ownerHtml = '<h2 style="color:#5B1A8A">New Booking — Queens African Hair Braiding</h2>'
  + '<p><b>Name:</b> ' + fullName + '<br><b>Phone:</b> ' + phone
  + '<br><b>Email:</b> ' + email + '<br><b>Service:</b> ' + service
  + '<br><b>Date:</b> ' + apptDateFormatted + '<br><b>Time:</b> ' + apptTime
  + '<br><b>Notes:</b> ' + notes + '<br><b>Booking ID:</b> ' + bookingId + '</p>';

const confirmHtml = '<div style="font-family:Arial,sans-serif;background:#FAF4ED;padding:20px">'
  + '<div style="background:#fff;border-radius:16px;max-width:560px;margin:0 auto;overflow:hidden;box-shadow:0 4px 24px rgba(91,26,138,.15)">'
  + '<div style="background:linear-gradient(135deg,#3A0F5C,#5B1A8A);padding:32px;text-align:center">'
  + '<div style="font-size:48px">👑</div>'
  + '<div style="color:#D4AF37;font-size:22px;font-weight:bold;margin-top:8px">Queens African Hair Braiding</div>'
  + '<div style="color:rgba(255,255,255,.75);font-size:13px;margin-top:6px">Appointment Confirmed ✨</div></div>'
  + '<div style="padding:32px">'
  + '<p style="font-size:17px;color:#3B1F0A;font-weight:bold">Hi ' + firstName + ', you\'re all booked! 🎉</p>'
  + '<p style="color:#6B7280;font-size:14px">Here are your appointment details:</p>'
  + '<div style="background:#F5EDF8;border-left:4px solid #5B1A8A;border-radius:8px;padding:20px;margin:16px 0">'
  + '<table style="width:100%;font-size:14px">'
  + '<tr><td style="color:#6B7280;width:120px;padding:5px 0">Service</td><td style="font-weight:600">' + service + '</td></tr>'
  + '<tr><td style="color:#6B7280;padding:5px 0">Date</td><td style="font-weight:600">' + apptDateFormatted + '</td></tr>'
  + '<tr><td style="color:#6B7280;padding:5px 0">Time</td><td style="font-weight:600">' + apptTime + '</td></tr>'
  + '<tr><td style="color:#6B7280;padding:5px 0">Location</td><td style="font-weight:600">376 MLK Jr Dr, Statesboro GA</td></tr>'
  + '<tr><td style="color:#6B7280;padding:5px 0">Booking ID</td><td style="font-weight:600">' + bookingId + '</td></tr>'
  + '</table></div>'
  + '<div style="background:#FFF9E6;border:1px solid #D4AF37;border-radius:8px;padding:16px;margin:20px 0;font-size:13px;color:#3B1F0A">'
  + '⏰ <strong>Reminders coming your way!</strong> We\'ll send you a reminder <strong>24 hours before</strong> and again <strong>2 hours before</strong> your appointment.</div>'
  + '<p style="color:#6B7280;font-size:13px">Need to reschedule? Call us at <strong>(912) 441-5924</strong> at least 24h in advance.</p>'
  + '</div><div style="background:#3A0F5C;padding:18px 32px;text-align:center;color:rgba(255,255,255,.6);font-size:12px">'
  + 'Queens African Hair Braiding · 376 MLK Jr Dr, Statesboro GA · (912) 441-5924'
  + '</div></div></div>';

const remind24hHtml = '<div style="font-family:Arial,sans-serif;background:#FAF4ED;padding:20px">'
  + '<div style="background:#fff;border-radius:16px;max-width:560px;margin:0 auto;overflow:hidden;box-shadow:0 4px 24px rgba(91,26,138,.15)">'
  + '<div style="background:linear-gradient(135deg,#3A0F5C,#5B1A8A);padding:28px;text-align:center;color:#fff">'
  + '<div style="font-size:40px">⏰</div>'
  + '<div style="color:#D4AF37;font-size:18px;font-weight:bold;margin-top:6px">Your Appointment is Tomorrow!</div></div>'
  + '<div style="padding:28px">'
  + '<p style="font-size:16px;color:#3B1F0A;font-weight:bold">Hi ' + firstName + '! Just a friendly reminder 👑</p>'
  + '<div style="background:#F5EDF8;border-left:4px solid #5B1A8A;border-radius:8px;padding:18px;margin:16px 0">'
  + '<table style="width:100%;font-size:14px">'
  + '<tr><td style="color:#6B7280;width:100px;padding:5px 0">Service</td><td style="font-weight:600">' + service + '</td></tr>'
  + '<tr><td style="color:#6B7280;padding:5px 0">Date</td><td style="font-weight:600">' + apptDateFormatted + '</td></tr>'
  + '<tr><td style="color:#6B7280;padding:5px 0">Time</td><td style="font-weight:600">' + apptTime + '</td></tr>'
  + '<tr><td style="color:#6B7280;padding:5px 0">Location</td><td style="font-weight:600">376 MLK Jr Dr, Statesboro GA</td></tr>'
  + '</table></div>'
  + '<p style="color:#6B7280;font-size:13px">Need to cancel or reschedule? Call <strong>(912) 441-5924</strong> ASAP.</p>'
  + '<p style="color:#6B7280;font-size:13px">We\'re excited to see you tomorrow! 🌟</p>'
  + '</div><div style="background:#3A0F5C;padding:16px;text-align:center;color:rgba(255,255,255,.6);font-size:12px">'
  + 'Queens African Hair Braiding · (912) 441-5924'
  + '</div></div></div>';

const remind2hHtml = '<div style="font-family:Arial,sans-serif;background:#FAF4ED;padding:20px">'
  + '<div style="background:#fff;border-radius:16px;max-width:560px;margin:0 auto;overflow:hidden;box-shadow:0 4px 24px rgba(91,26,138,.15)">'
  + '<div style="background:linear-gradient(135deg,#D4AF37,#F0D060);padding:28px;text-align:center">'
  + '<div style="font-size:40px">🚨</div>'
  + '<div style="font-size:18px;font-weight:bold;color:#3A0F5C;margin-top:6px">Starting in 2 Hours!</div></div>'
  + '<div style="padding:28px">'
  + '<p style="font-size:16px;color:#3B1F0A;font-weight:bold">Hi ' + firstName + '! Your appointment starts soon 👑</p>'
  + '<div style="background:#FFF9E6;border-left:4px solid #D4AF37;border-radius:8px;padding:18px;margin:16px 0">'
  + '<table style="width:100%;font-size:14px">'
  + '<tr><td style="color:#6B7280;width:100px;padding:5px 0">Service</td><td style="font-weight:600">' + service + '</td></tr>'
  + '<tr><td style="color:#6B7280;padding:5px 0">Time</td><td style="font-weight:600">' + apptTime + '</td></tr>'
  + '<tr><td style="color:#6B7280;padding:5px 0">Location</td><td style="font-weight:600">376 MLK Jr Dr, Statesboro GA</td></tr>'
  + '</table></div>'
  + '<p style="color:#6B7280;font-size:13px">🗺️ <a href="https://maps.google.com/?q=376+MLK+Jr+Dr+Statesboro+GA" style="color:#5B1A8A">Get Directions →</a></p>'
  + '<p style="color:#6B7280;font-size:13px">See you soon — we can\'t wait to make you look amazing! 🌟</p>'
  + '</div><div style="background:#3A0F5C;padding:16px;text-align:center;color:rgba(255,255,255,.6);font-size:12px">'
  + 'Queens African Hair Braiding · (912) 441-5924'
  + '</div></div></div>';

return [{
  json: {
    bookingId, firstName, lastName, fullName,
    phone, email, service,
    apptDate, apptDateFormatted, apptTime, notes,
    submittedAt: now.toISOString(),
    source: String(body.source || 'website-form'),
    clientId, remind24hAt, remind2hAt,
    smsConfirm, sms24h, sms2h,
    confirmHtml, ownerSubject, ownerHtml,
    remind24hHtml, remind2hHtml
  }
}];
""".strip()

REPORT_CODE = r"""
const items = $input.all();
const now = new Date();
const prevStart = new Date(now.getFullYear(), now.getMonth() - 1, 1);
const prevEnd   = new Date(now.getFullYear(), now.getMonth(), 0);
const monthName = prevStart.toLocaleDateString('en-US', { month: 'long', year: 'numeric' });

let total = 0, cancelled = 0;
const svcCounts = {}, phones = new Set();

for (const { json: b } of items) {
  if (!b.appt_date) continue;
  const d = new Date(b.appt_date + 'T12:00:00');
  if (d < prevStart || d > prevEnd) continue;
  if (String(b.status || '').toLowerCase() === 'cancelled') { cancelled++; continue; }
  total++;
  const svc = String(b.service || 'Other').split(' - ')[0].trim();
  svcCounts[svc] = (svcCounts[svc] || 0) + 1;
  if (b.phone) phones.add(b.phone);
}

const prices = {
  'Knotless Box Braids':200,'Box Braids':175,'Cornrows':100,
  'Senegalese Twists':185,'Passion Twists':175,'Goddess Braids':145,
  'Faux Locs':200,'Feed-In Braids':120
};
let rev = 0;
for (const [svc, cnt] of Object.entries(svcCounts)) rev += (prices[svc] || 150) * cnt;

const topServices = Object.entries(svcCounts)
  .sort((a,b) => b[1]-a[1]).slice(0,6)
  .map(([s,c]) => `${s}: ${c}`).join(' · ');

const reportDate = now.toLocaleDateString('en-US',{weekday:'long',year:'numeric',month:'long',day:'numeric'});
const revenueStr = '$' + rev.toLocaleString();
const uniqueClients = phones.size;
const topServicesText = topServices || 'No bookings this month';

const reportSubject = '📊 Queens Monthly Report — ' + monthName;
const reportHtml = '<div style="font-family:Arial,sans-serif;background:#FAF4ED;padding:20px">'
  + '<div style="background:#fff;border-radius:16px;max-width:600px;margin:0 auto;overflow:hidden;box-shadow:0 4px 24px rgba(91,26,138,.15)">'
  + '<div style="background:linear-gradient(135deg,#3A0F5C,#5B1A8A);padding:32px;text-align:center;color:#fff">'
  + '<div style="font-size:40px">📊</div>'
  + '<div style="color:#D4AF37;font-size:20px;font-weight:bold;margin-top:8px">Monthly Performance Report</div>'
  + '<div style="color:rgba(255,255,255,.75);font-size:14px;margin-top:4px">Queens African Hair Braiding — ' + monthName + '</div></div>'
  + '<div style="padding:32px">'
  + '<table style="width:100%;border-collapse:collapse;margin-bottom:24px"><tr>'
  + '<td style="background:#F5EDF8;border-radius:12px;padding:20px;text-align:center;width:25%"><div style="font-size:28px;font-weight:bold;color:#5B1A8A">' + total + '</div><div style="font-size:11px;color:#6B7280;margin-top:4px;text-transform:uppercase">Total Bookings</div></td>'
  + '<td style="width:2%"></td>'
  + '<td style="background:#F5EDF8;border-radius:12px;padding:20px;text-align:center;width:25%"><div style="font-size:28px;font-weight:bold;color:#5B1A8A">' + uniqueClients + '</div><div style="font-size:11px;color:#6B7280;margin-top:4px;text-transform:uppercase">Unique Clients</div></td>'
  + '<td style="width:2%"></td>'
  + '<td style="background:#FFF9E6;border-radius:12px;padding:20px;text-align:center;width:25%"><div style="font-size:28px;font-weight:bold;color:#D4AF37">' + revenueStr + '</div><div style="font-size:11px;color:#6B7280;margin-top:4px;text-transform:uppercase">Est. Revenue</div></td>'
  + '<td style="width:2%"></td>'
  + '<td style="background:#FFF0F0;border-radius:12px;padding:20px;text-align:center;width:25%"><div style="font-size:28px;font-weight:bold;color:#EF4444">' + cancelled + '</div><div style="font-size:11px;color:#6B7280;margin-top:4px;text-transform:uppercase">Cancellations</div></td>'
  + '</tr></table>'
  + '<h3 style="color:#3B1F0A;font-size:15px;margin:0 0 8px">🏆 Top Services This Month</h3>'
  + '<p style="color:#6B7280;font-size:13px;line-height:1.7">' + topServicesText + '</p>'
  + '<p style="color:#9CA3AF;font-size:11px;margin-top:24px">* Revenue estimate based on average service midpoint prices. Generated automatically on ' + reportDate + '.</p>'
  + '</div><div style="background:#3A0F5C;padding:18px;text-align:center;color:rgba(255,255,255,.6);font-size:12px">'
  + 'Queens African Hair Braiding · 376 MLK Jr Dr, Statesboro GA · (912) 441-5924'
  + '</div></div></div>';

return [{json:{
  monthName, totalBookings: total, cancelledCount: cancelled,
  uniqueClients, revenueEstimate: revenueStr,
  topServicesText, reportDate, reportSubject, reportHtml
}}];
""".strip()


# ─── COMBINED WORKFLOW ────────────────────────────────────────────────────────

def build_combined_workflow():
    sms_confirm = n8n_expr(
        "Hi {{ $json.firstName }}! 👑 Queens African Hair Braiding confirms your "
        "{{ $json.service }} on {{ $json.apptDateFormatted }} at {{ $json.apptTime }}. "
        "📍 376 MLK Jr Dr, Statesboro GA. Questions? Call (912) 441-5924. See you soon! 🌟"
    )
    sms_24h = n8n_expr(
        "Hi {{ $json.firstName }}! ⏰ Reminder: Your {{ $json.service }} at Queens "
        "African Hair Braiding is TOMORROW at {{ $json.apptTime }}. "
        "📍 376 MLK Jr Dr, Statesboro GA. See you then! 👑"
    )
    sms_2h = n8n_expr(
        "Hi {{ $json.firstName }}! 🚨 Your {{ $json.service }} at Queens African "
        "Hair Braiding starts in ~2 hours ({{ $json.apptTime }}). "
        "📍 376 MLK Jr Dr, Statesboro GA. See you soon! 🌟"
    )

    # ── Booking path: y=100–900, x=200–2200
    # ── Report path: y=1200–1200 (flat row below), x=200–920
    nodes = [

        # ════════════════════════════════════════════════════════════
        #  PATH 1 — BOOKING (Webhook trigger)
        # ════════════════════════════════════════════════════════════

        # 1. Webhook — webhookId required so n8n registers the path
        {
            "id": "n1", "name": "Booking Webhook",
            "type": "n8n-nodes-base.webhook",
            "typeVersion": 2, "position": [200, 400],
            "webhookId": "c7e2a1b3-d4f5-4890-bc12-ef3456789012",
            "parameters": {
                "httpMethod": "POST",
                "path": "queens-booking",
                "responseMode": "onReceived",
                "responseData": "allEntries",
                "options": {}
            }
        },
        # 2. Prepare data
        {
            "id": "n2", "name": "Prepare Booking Data",
            "type": "n8n-nodes-base.code",
            "typeVersion": 2, "position": [440, 400],
            "parameters": {"jsCode": PREPARE_CODE}
        },
        # 3. SMS confirmation
        {
            "id": "n3", "name": "SMS — Instant Confirmation",
            "type": "n8n-nodes-base.twilio",
            "typeVersion": 1, "position": [700, 100],
            "credentials": {"twilioApi": TWILIO_CRED},
            "parameters": {
                "operation": "send",
                "from": TWILIO_FROM,
                "to": "={{ $json.phone }}",
                "message": "={{ $json.smsConfirm }}"
            }
        },
        # 4. Email confirmation
        {
            "id": "n4", "name": "Email — Instant Confirmation",
            "type": "n8n-nodes-base.emailSend",
            "typeVersion": 2.1, "position": [700, 300],
            "credentials": {"smtp": SMTP_CRED},
            "parameters": {
                "fromEmail": FROM_EMAIL,
                "toEmail": "={{ $json.email }}",
                "subject": "✨ Appointment Confirmed — Queens African Hair Braiding 👑",
                "emailFormat": "html",
                "html": "={{ $json.confirmHtml }}",
                "options": {}
            }
        },
        # 5. Save booking to Sheets
        {
            "id": "n5", "name": "Sheets — Save Booking",
            "type": "n8n-nodes-base.googleSheets",
            "typeVersion": 4.5, "position": [700, 500],
            "continueOnFail": True,
            "credentials": {"googleSheetsOAuth2Api": SHEETS_CRED},
            "parameters": {
                "operation": "append",
                "documentId": doc(SHEETS_DOC_ID),
                "sheetName": tab(BOOKINGS_TAB),
                "columns": {
                    "mappingMode": "defineBelow",
                    "value": {
                        "booking_id":        "={{ $json.bookingId }}",
                        "client_name":       "={{ $json.fullName }}",
                        "phone":             "={{ $json.phone }}",
                        "email":             "={{ $json.email }}",
                        "service":           "={{ $json.service }}",
                        "appt_date":         "={{ $json.apptDate }}",
                        "appt_time":         "={{ $json.apptTime }}",
                        "status":            "confirmed",
                        "created_at":        "={{ $json.submittedAt }}",
                        "reminder_24h_sent": "false",
                        "reminder_2h_sent":  "false",
                        "notes":             "={{ $json.notes }}"
                    },
                    "matchingColumns": [], "schema": []
                },
                "options": {}
            }
        },
        # 6. Save client to Sheets
        {
            "id": "n6", "name": "Sheets — Save Client",
            "type": "n8n-nodes-base.googleSheets",
            "typeVersion": 4.5, "position": [700, 700],
            "continueOnFail": True,
            "credentials": {"googleSheetsOAuth2Api": SHEETS_CRED},
            "parameters": {
                "operation": "append",
                "documentId": doc(SHEETS_DOC_ID),
                "sheetName": tab(CLIENTS_TAB),
                "columns": {
                    "mappingMode": "defineBelow",
                    "value": {
                        "client_id":  "={{ $json.clientId }}",
                        "name":       "={{ $json.fullName }}",
                        "phone":      "={{ $json.phone }}",
                        "email":      "={{ $json.email }}",
                        "created_at": "={{ $json.submittedAt }}"
                    },
                    "matchingColumns": [], "schema": []
                },
                "options": {}
            }
        },
        # 7. Notify owner
        {
            "id": "n7", "name": "Email — Notify Owner",
            "type": "n8n-nodes-base.emailSend",
            "typeVersion": 2.1, "position": [700, 900],
            "credentials": {"smtp": SMTP_CRED},
            "parameters": {
                "fromEmail": FROM_EMAIL,
                "toEmail": OWNER_EMAIL,
                "subject": "={{ $json.ownerSubject }}",
                "emailFormat": "html",
                "html": "={{ $json.ownerHtml }}",
                "options": {}
            }
        },
        # 8. Wait 24h before
        {
            "id": "n8", "name": "Wait — Until 24h Before",
            "type": "n8n-nodes-base.wait",
            "typeVersion": 1.1, "position": [1000, 400],
            "parameters": {
                "resume": "specificTime",
                "dateTime": "={{ $json.remind24hAt }}"
            },
            "webhookId": "queens-wait-24h"
        },
        # 9. SMS 24h
        {
            "id": "n9", "name": "SMS — 24h Reminder",
            "type": "n8n-nodes-base.twilio",
            "typeVersion": 1, "position": [1240, 280],
            "credentials": {"twilioApi": TWILIO_CRED},
            "parameters": {
                "operation": "send",
                "from": TWILIO_FROM,
                "to": "={{ $json.phone }}",
                "message": "={{ $json.sms24h }}"
            }
        },
        # 10. Email 24h
        {
            "id": "n10", "name": "Email — 24h Reminder",
            "type": "n8n-nodes-base.emailSend",
            "typeVersion": 2.1, "position": [1240, 480],
            "credentials": {"smtp": SMTP_CRED},
            "parameters": {
                "fromEmail": FROM_EMAIL,
                "toEmail": "={{ $json.email }}",
                "subject": "⏰ Your Appointment is Tomorrow — Queens African Hair Braiding",
                "emailFormat": "html",
                "html": "={{ $json.remind24hHtml }}",
                "options": {}
            }
        },
        # 11. Mark 24h sent
        {
            "id": "n11", "name": "Sheets — Mark 24h Sent",
            "type": "n8n-nodes-base.googleSheets",
            "typeVersion": 4.5, "position": [1480, 400],
            "credentials": {"googleSheetsOAuth2Api": SHEETS_CRED},
            "parameters": {
                "operation": "update",
                "documentId": doc(SHEETS_DOC_ID),
                "sheetName": tab(BOOKINGS_TAB),
                "columns": {
                    "mappingMode": "defineBelow",
                    "value": {
                        "booking_id":           "={{ $json.bookingId }}",
                        "reminder_24h_sent":    "true",
                        "reminder_24h_sent_at": "={{ $now.toISO() }}"
                    },
                    "matchingColumns": ["booking_id"],
                    "schema": []
                },
                "options": {}
            }
        },
        # 12. Wait 2h before
        {
            "id": "n12", "name": "Wait — Until 2h Before",
            "type": "n8n-nodes-base.wait",
            "typeVersion": 1.1, "position": [1720, 400],
            "parameters": {
                "resume": "specificTime",
                "dateTime": "={{ $json.remind2hAt }}"
            },
            "webhookId": "queens-wait-2h"
        },
        # 13. SMS 2h
        {
            "id": "n13", "name": "SMS — 2h Reminder",
            "type": "n8n-nodes-base.twilio",
            "typeVersion": 1, "position": [1960, 280],
            "credentials": {"twilioApi": TWILIO_CRED},
            "parameters": {
                "operation": "send",
                "from": TWILIO_FROM,
                "to": "={{ $json.phone }}",
                "message": "={{ $json.sms2h }}"
            }
        },
        # 14. Email 2h
        {
            "id": "n14", "name": "Email — 2h Reminder",
            "type": "n8n-nodes-base.emailSend",
            "typeVersion": 2.1, "position": [1960, 480],
            "credentials": {"smtp": SMTP_CRED},
            "parameters": {
                "fromEmail": FROM_EMAIL,
                "toEmail": "={{ $json.email }}",
                "subject": "🚨 Your Appointment Starts in 2 Hours — Queens African Hair Braiding",
                "emailFormat": "html",
                "html": "={{ $json.remind2hHtml }}",
                "options": {}
            }
        },
        # 15. Mark 2h sent
        {
            "id": "n15", "name": "Sheets — Mark 2h Sent",
            "type": "n8n-nodes-base.googleSheets",
            "typeVersion": 4.5, "position": [2200, 400],
            "credentials": {"googleSheetsOAuth2Api": SHEETS_CRED},
            "parameters": {
                "operation": "update",
                "documentId": doc(SHEETS_DOC_ID),
                "sheetName": tab(BOOKINGS_TAB),
                "columns": {
                    "mappingMode": "defineBelow",
                    "value": {
                        "booking_id":          "={{ $json.bookingId }}",
                        "reminder_2h_sent":    "true",
                        "reminder_2h_sent_at": "={{ $now.toISO() }}"
                    },
                    "matchingColumns": ["booking_id"],
                    "schema": []
                },
                "options": {}
            }
        },

        # ════════════════════════════════════════════════════════════
        #  PATH 2 — MONTHLY REPORT (Schedule trigger)
        #  Positioned below the booking path (y=1300)
        # ════════════════════════════════════════════════════════════

        # 16. Schedule trigger
        {
            "id": "r1", "name": "1st of Month — 8AM",
            "type": "n8n-nodes-base.scheduleTrigger",
            "typeVersion": 1.2, "position": [200, 1300],
            "parameters": {
                "rule": {"interval": [{"field": "cronExpression", "expression": "0 8 1 * *"}]}
            }
        },
        # 17. Get all bookings — use HTTP Request to avoid n8n getAll corruption bug
        {
            "id": "r2", "name": "Get All Bookings",
            "type": "n8n-nodes-base.googleSheets",
            "typeVersion": 4.5, "position": [440, 1300],
            "credentials": {"googleSheetsOAuth2Api": SHEETS_CRED},
            "parameters": {
                "resource": "sheet",
                "operation": "getAll",
                "documentId": doc(SHEETS_DOC_ID),
                "sheetName": tab(BOOKINGS_TAB),
                "returnAll": True,
                "options": {}
            }
        },
        # 18. Generate report stats
        {
            "id": "r3", "name": "Generate Report",
            "type": "n8n-nodes-base.code",
            "typeVersion": 2, "position": [680, 1300],
            "parameters": {"jsCode": REPORT_CODE}
        },
        # 19. Email report to owner
        {
            "id": "r4", "name": "Email Report to Owner",
            "type": "n8n-nodes-base.emailSend",
            "typeVersion": 2.1, "position": [920, 1300],
            "credentials": {"smtp": SMTP_CRED},
            "parameters": {
                "fromEmail": FROM_EMAIL,
                "toEmail": OWNER_EMAIL,
                "subject": "={{ $json.reportSubject }}",
                "emailFormat": "html",
                "html": "={{ $json.reportHtml }}",
                "options": {}
            }
        }
    ]

    connections = {
        # ── Path 1: Booking ──────────────────────────────────────────
        "Booking Webhook": {
            "main": [[{"node": "Prepare Booking Data", "type": "main", "index": 0}]]
        },
        "Prepare Booking Data": {
            "main": [[
                {"node": "SMS — Instant Confirmation",   "type": "main", "index": 0},
                {"node": "Email — Instant Confirmation", "type": "main", "index": 0},
                {"node": "Email — Notify Owner",         "type": "main", "index": 0},
                {"node": "Wait — Until 24h Before",      "type": "main", "index": 0},
                {"node": "Sheets — Save Booking",        "type": "main", "index": 0},
                {"node": "Sheets — Save Client",         "type": "main", "index": 0}
            ]]
        },
        "Wait — Until 24h Before": {
            "main": [[
                {"node": "SMS — 24h Reminder",   "type": "main", "index": 0},
                {"node": "Email — 24h Reminder", "type": "main", "index": 0}
            ]]
        },
        "SMS — 24h Reminder": {
            "main": [[{"node": "Sheets — Mark 24h Sent", "type": "main", "index": 0}]]
        },
        "Sheets — Mark 24h Sent": {
            "main": [[{"node": "Wait — Until 2h Before", "type": "main", "index": 0}]]
        },
        "Wait — Until 2h Before": {
            "main": [[
                {"node": "SMS — 2h Reminder",   "type": "main", "index": 0},
                {"node": "Email — 2h Reminder", "type": "main", "index": 0}
            ]]
        },
        "SMS — 2h Reminder": {
            "main": [[{"node": "Sheets — Mark 2h Sent", "type": "main", "index": 0}]]
        },

        # ── Path 2: Monthly Report ───────────────────────────────────
        "1st of Month — 8AM": {
            "main": [[{"node": "Get All Bookings", "type": "main", "index": 0}]]
        },
        "Get All Bookings": {
            "main": [[{"node": "Generate Report", "type": "main", "index": 0}]]
        },
        "Generate Report": {
            "main": [[{"node": "Email Report to Owner", "type": "main", "index": 0}]]
        }
    }

    return {
        "name": "Queens_Complete_Automation",
        "nodes": nodes,
        "connections": connections,
        "settings": {"executionOrder": "v1"}
    }


# ─── MAIN ─────────────────────────────────────────────────────────────────────
if __name__ == "__main__":
    print("=" * 62)
    print("  Queens African Hair Braiding — Combined Workflow Deploy")
    print("=" * 62)

    # Step 1: Remove old separate workflows
    print("\n🗑  Removing old separate workflows...")
    for wid in OLD_WORKFLOW_IDS:
        delete_old_workflow(wid)

    time.sleep(2)

    # Step 2: Deploy the single combined workflow
    new_id = deploy(build_combined_workflow())

    print("\n" + "=" * 62)
    if new_id:
        print(f"  ✅  Queens_Complete_Automation deployed: {new_id}")
        print(f"""
┌─────────────────────────────────────────────────────────────┐
│  SINGLE WORKFLOW — 2 independent trigger paths:             │
│                                                             │
│  PATH 1 (Webhook — fires on each booking):                  │
│    https://rossan.app.n8n.cloud/webhook/queens-booking      │
│    → SMS + Email confirmation                               │
│    → Save to Google Sheets                                  │
│    → Wait → 24h reminder → Wait → 2h reminder              │
│                                                             │
│  PATH 2 (Schedule — runs 1st of every month at 8AM):        │
│    → Reads Queens_Bookings sheet                            │
│    → Computes stats → Emails report to owner               │
│                                                             │
│  MANAGE AT:                                                 │
│    https://rossan.app.n8n.cloud                             │
└─────────────────────────────────────────────────────────────┘
""")
    else:
        print("  ❌  Deployment failed — check errors above")
    print("=" * 62)

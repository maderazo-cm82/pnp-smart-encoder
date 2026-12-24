"""NBI encoder: mga patakaran (walang browser) + buong daloy sa PEKENG NBI site (lokal, walang totoong NBI).
Ang "encoder" sa pekeng site ay ginagaya ng JavaScript (sign in, SUBMIT ng preview, PAID)."""
import http.server
import json
import socketserver
import sys
import tempfile
import threading
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import nbi_encoder as ne

# ---- walang browser ----
assert ne.choose_option([("ANULLED", "ANNULLED"), ("SINGLE", "SINGLE")], "ANULLED") == "ANULLED"
assert ne.choose_option([("JEHOVA'S WITNESS", "JEHOVAH'S WITNESS")], "JEHOVAH'S WITNESS") == "JEHOVA'S WITNESS"
assert ne.choose_option([("01", "January")], "01") == "01"
assert ne.choose_option([("X", "Y")], "Z") is None
assert ne.branch_pick(["SAN PABLO LAGUNA\n4F SAN PABLO CITY SHOPPING MALL", "SAN PABLO 2\nX"], "SAN PABLO LAGUNA") == 0
assert ne.branch_pick(["LIANAS CALAMBA\nLIANAS SUPERMARKET"], "LIANAS CALAMBA") == 0
assert ne.branch_pick(["VICTORY MALL\nSTA ROSA"], "VICTORY MALL STA ROSA") == 0, "iisa lang ang lumabas: iyon"
assert ne.branch_pick(["A ROSA", "B ROSA"], "STA ROSA DISTRICT OFFICE") is None, "dalawa at walang eksakto: encoder"
assert ne.find_reference("Payment\nReference Number\nAB12CD34EF\nTotal") == "AB12CD34EF"
assert ne.find_reference("no ref here") is None
plan = dict((n, v) for n, k, v in ne.profile_plan({"middleName": "", "spouseName": "", "fatherName": "NA"}))
assert plan["mname"] == "NA" and "spouse_name" not in plan and plan["father_name"] == "NA"
reg = dict((n, v) for n, k, v in ne.register_plan({"lastName": "REYES", "husbandLastName": "SANTOS", "birthDate": "1990-01-02"}))
assert reg["last_name"] == "REYES" and reg["husband_last_name"] == "SANTOS"

FORM = {
    "firstName": "JUAN JR", "middleName": "SANTOS", "lastName": "DELA CRUZ", "gender": "MALE",
    "civilStatusRegister": "SINGLE", "civilStatusProfile": "SINGLE", "birthDate": "1990-03-07",
    "mobile": "09171234567", "email": "delacruz.j90@primadz.com", "birthPlace": "SAN PABLO CITY LAGUNA",
    "citizenship": "FILIPINO", "address": "12 RIZAL ST BARANGAY IV A POB SAN PABLO CITY LAGUNA",
    "spouseName": "", "spouseBirthPlace": "", "husbandSurname": "", "fatherName": "PEDRO REYES DELA CRUZ",
    "fatherBirthPlace": "BINAN CITY LAGUNA", "motherName": "NA", "motherBirthPlace": "NA",
    "education": "HIGH SCHOOL GRADUATE", "occupation": "SALES CLERK", "religion": "IGLESIA FILIPINA",
    "height": "170", "weight": "65", "complexion": "FAIR", "branch": "SAN PABLO LAGUNA", "branchSearch": "SAN PABLO",
}

# ---- pekeng NBI site ----
MODAL = """<div class="modal" id="{id}" style="display:block;border:1px solid #000;padding:8px">
<h4 class="modal-title">{title}</h4>{body}</div>"""
HOME = """<!doctype html><html><body>
""" + MODAL.format(id="m1", title="DATA PRIVACY CONTENT", body="<button onclick=\"this.parentNode.remove()\">I AGREE</button>") + """
""" + MODAL.format(id="m2", title="ADVISORY", body="<button onclick=\"this.parentNode.remove()\">Close</button>") + """
<form id="signin"><input name="email" placeholder="sign in email"><input type="password" name="password"><button type="button" onclick="window.__signclick=1">SIGN IN</button></form>
<div id="root"></div><template id="tpl"><form><select name="gender"><option value="">-</option><option>MALE</option><option>FEMALE</option></select>
<select name="civil_status"><option>SINGLE</option><option>MARRIED</option><option>ANNULLED</option></select>
<select name="birth_date_year"><option>1990</option><option>1991</option></select>
<select name="birth_date_month"><option value="01">January</option><option value="03">March</option></select>
<select name="birth_date_day"><option value="01">1</option><option value="07">7</option></select>
<input name="first_name"><input name="middle_name"><input name="last_name"><input name="mobile"><input name="email">
<input type="password" id="password"><input type="password" id="password_confirmation"><label><input type="checkbox" name="terms_of_service"
 onchange="document.body.insertAdjacentHTML('beforeend', '<div class=modal style=display:block><h4 class=modal-title>TERMS OF SERVICE</h4><button onclick=&quot;this.parentNode.remove()&quot;>AGREE</button></div>')"> Terms</label>
<button type="button" id="signup">SIGN UP</button></form></template>
<script>
// mabagal na site: lalabas ang form pagkalipas ng 3s
setTimeout(() => { document.getElementById('root').innerHTML = document.getElementById('tpl').innerHTML; }, 3000);
// ginagaya ang encoder: password, reCAPTCHA, OTP, activation, sign in -> /profile/
setInterval(() => {
  if (!document.querySelector('#root [name=first_name]')) return;
  const f = n => document.querySelector('#root [name=' + n + ']').value;
  const ok = f('first_name') && document.querySelector('[name=terms_of_service]').checked
    && !document.querySelector('.modal');
  if (ok && !window.__went) { window.__went = 1;
    sessionStorage.setItem('reg', JSON.stringify(['gender','civil_status','birth_date_year','birth_date_month',
      'birth_date_day','first_name','middle_name','last_name','mobile','email'].map(n => [n, f(n)])));
    sessionStorage.setItem('regpw', document.querySelector('#password').value + '|' + document.querySelector('#password_confirmation').value);
    // pagka-SIGN UP at OTP: modal na Account Activation
    setTimeout(() => document.body.insertAdjacentHTML('beforeend', '<div class="modal" style="display:block"><h4 class="modal-title">Account Activation</h4><p>We sent an ACTIVATION LINK to your EMAIL.</p></div>'), 800); }
  // naka-activate na at inilagay ng program ang email sa Sign In: encoder nagta-type ng password at SIGN IN
  if (window.__went && !window.__signed && window.__signclick) {
    window.__signed = 1; sessionStorage.setItem('signin', document.querySelector('#signin [name=email]').value
      + '|' + document.querySelector('#signin [name=password]').value);
    setTimeout(() => location.href = '/profile/', 800); }
}, 300);
</script></body></html>"""
PROFILE = """<!doctype html><html><body><div id="upd">Important: Update your password <a>Not now</a></div>
<form id="pf"><input name="fname" disabled value="JUAN JR"><input name="mname"><select name="civil_status">
<option value="SINGLE">SINGLE</option><option value="ANULLED">ANNULLED</option></select>
<input name="bplace"><select name="citizenship"><option>FILIPINO</option></select><input name="address"><input name="mobile">
<input name="spouse_name"><input name="spouse_bplace"><input name="father_name"><input name="father_bplace">
<input name="mother_name"><input name="mother_bplace"><select name="education"><option>HIGH SCHOOL GRADUATE</option></select>
<input name="occupation"><select name="religion"><option>ROMAN CATHOLIC</option><option value="OTHER">OTHER</option></select>
<input name="height"><input name="weight"><select name="complexion"><option>DARK</option><option>FAIR</option></select>
<button type="button" onclick="save()">SAVE INFORMATION</button></form>
<script>
document.querySelector('#upd a').onclick = () => document.getElementById('upd').remove();
function save() {
  const v = {}; document.querySelectorAll('#pf [name]').forEach(e => v[e.name] = e.value);
  sessionStorage.setItem('profile', JSON.stringify(v));
  document.body.insertAdjacentHTML('beforeend', '<div class="modal" id="pv" style="display:block"><h4 class="modal-title">PROFILE PREVIEW</h4><button id="sub">SUBMIT</button><button>CLOSE</button></div>');
  // ginagaya ang encoder na pumipindot ng SUBMIT pagkalipas ng ilang segundo
  setTimeout(() => { document.getElementById('pf').remove(); document.getElementById('pv').remove();
    document.body.insertAdjacentHTML('beforeend', '<p>Application Type: NEW</p>'); }, 1500);
}
</script></body></html>"""
APPT = """<!doctype html><html><body>
""" + MODAL.format(id="r", title="Important Reminder", body="<button onclick=\"this.parentNode.remove()\">Close</button>") + """
<div class="Select-control" style="border:1px solid #888;width:300px;height:30px"><div class="Select-input"><input></div></div>
<div id="opts"></div>
<button onclick="gcash()">GCash</button><button onclick="sessionStorage.setItem('bad','1')">Maya</button>
<script>
const B = ['SAN PABLO LAGUNA\\n4F SAN PABLO CITY SHOPPING MALL', 'LIANAS CALAMBA\\nLIANAS SUPERMARKET'];
document.querySelector('.Select-input input').oninput = e => {
  const q = e.target.value.toUpperCase();
  document.getElementById('opts').innerHTML = B.filter(b => b.includes(q)).map((b, i) =>
    '<div class="Select-option" data-b="' + b.split('\\n')[0] + '">' + b.replace('\\n', '<br>') + '</div>').join('');
  document.querySelectorAll('.Select-option').forEach(o => o.onclick = () => {
    document.getElementById('opts').innerHTML = '';
    document.querySelector('.Select-control').insertAdjacentHTML('afterbegin', '<span class="Select-value-label">' + o.dataset.b + '</span>');
    sessionStorage.setItem('branch', o.dataset.b);
  });
};
function gcash() {
  document.body.insertAdjacentHTML('beforeend', '<div class="modal" style="display:block"><h4 class="modal-title">A REMINDER</h4><button onclick="proceed(this)">Proceed</button><button>Close</button></div>');
}
function proceed(b) {
  b.parentNode.remove();
  document.body.insertAdjacentHTML('beforeend', '<div class="modal" style="display:block"><h4 class="modal-title">Payment</h4><p>Reference Number</p><p>AB12CD34EF</p><p>Total PHP 160.00</p><button>Accept</button></div>');
  // ginagaya ang encoder na nagbayad sa GCash app at pumindot ng PAID
  setTimeout(() => { window.__pnpAction = 'paid'; }, 2500);
}
</script></body></html>"""

root = Path(tempfile.mkdtemp())
WEBMAIL = """<!doctype html><html><body><div id="app">
<form onsubmit="event.preventDefault(); login()"><input type="email" name="email"><input type="password" name="password"><button type="submit">Log in</button></form></div>
<script>
// catch-all na mailbox: may email para sa ibang client at para sa client na ito
const MAILS = [{to: 'other.x88@primadz.com', href: '/wrong/'}, {to: 'delacruz.j90@primadz.com', href: '/email-verification/?success=1'}];
function login() {
  const u = document.querySelector('[name=email]').value, p = document.querySelector('[name=password]').value;
  fetch('/__mail?u=' + encodeURIComponent(u) + '&p=' + encodeURIComponent(p));
  showList('');
}
function showList(q) {
  const rows = MAILS.filter(m => !q || m.to.includes(q));
  document.getElementById('app').innerHTML = '<input type="search" placeholder="Search mail" onkeydown="if(event.keyCode==13)showList(this.value)"><ul>'
    + rows.map((m, i) => '<li onclick="openMail(' + MAILS.indexOf(m) + ')">NBI Online Services: Membership Confirmation</li>').join('') + '</ul>';
}
function openMail(i) {
  const m = MAILS[i];
  document.getElementById('app').innerHTML = '<p>To: ' + m.to + '</p><iframe srcdoc="<p>Activation Link</p><a href=&quot;' + location.origin + m.href + '&quot; target=_blank>Activate Account</a>"></iframe>';
}
</script></body></html>"""
for rel, html in {"index.html": HOME, "profile/index.html": PROFILE, "appointment/index.html": APPT,
                  "webmail/index.html": WEBMAIL, "email-verification/index.html": "<p>Verified</p>"}.items():
    (root / rel).parent.mkdir(parents=True, exist_ok=True)
    (root / rel).write_text(html, encoding="utf-8")


MAIL_LOGINS = []


class H(http.server.SimpleHTTPRequestHandler):
    def __init__(self, *a, **k):
        super().__init__(*a, directory=str(root), **k)

    def log_message(self, *a):
        pass

    def do_GET(self):
        if self.path.startswith("/__mail"):
            MAIL_LOGINS.append(self.path)
        return super().do_GET()


srv = socketserver.ThreadingTCPServer(("127.0.0.1", 0), H)
srv.daemon_threads = True
threading.Thread(target=srv.serve_forever, daemon=True).start()
ne.SITE = f"http://127.0.0.1:{srv.server_address[1]}"
ne.WEBMAIL = ne.SITE + "/webmail/"
# sa pekeng site, "/profile" ay "/profile/"
results = []


class Q:
    def result(self, i, stage, remarks=""):
        results.append((i, stage, remarks))

    def activation_link(self, i):
        raise RuntimeError("ERP 404: Not Found")  # walang link mula sa ERP: webmail ang gagamitin


from playwright.sync_api import sync_playwright

with sync_playwright() as pw:
    b = pw.chromium.launch()
    page = b.new_context().new_page()
    logs = []
    nb = ne.Nbi(page, logs.append, {"profile_checkpoint": False, "type_delay_ms": 10, "field_gap_ms": 50})
    nb.mail_password = "office-pass"
    ne.process(nb, Q(), {"id": "n1", "customerName": "JUAN DELA CRUZ JR", "nbiForm": FORM})
    reg = dict(json.loads(page.evaluate("sessionStorage.getItem('reg')")))
    prof = json.loads(page.evaluate("sessionStorage.getItem('profile')"))
    branch = page.evaluate("sessionStorage.getItem('branch')")
    bad = page.evaluate("sessionStorage.getItem('bad')")
    signin = page.evaluate("sessionStorage.getItem('signin')")
    regpw = page.evaluate("sessionStorage.getItem('regpw')")
    b.close()
srv.shutdown()

print(results, logs)
assert reg == {"gender": "MALE", "civil_status": "SINGLE", "birth_date_year": "1990", "birth_date_month": "03",
               "birth_date_day": "07", "first_name": "JUAN JR", "middle_name": "SANTOS", "last_name": "DELA CRUZ",
               "mobile": "09171234567", "email": "delacruz.j90@primadz.com"}, reg
assert prof["fname"] == "JUAN JR", "naka-lock na field ay hindi ginalaw"
assert prof["mname"] == "SANTOS" and prof["bplace"] == "SAN PABLO CITY LAGUNA"
assert prof["address"] == FORM["address"] and prof["father_name"] == "PEDRO REYES DELA CRUZ"
assert prof["mother_name"] == "NA" and prof["mother_bplace"] == "NA" and prof["spouse_name"] == ""
assert prof["religion"] == "OTHER", "walang katumbas: OTHER"
assert prof["complexion"] == "FAIR" and prof["occupation"] == "SALES CLERK"
assert branch == "SAN PABLO LAGUNA"
assert any("webmail" in l for l in logs), "webmail opens for the activation link"
from urllib.parse import parse_qs, urlparse
ml = parse_qs(urlparse(MAIL_LOGINS[0]).query) if MAIL_LOGINS else {}
assert ml.get("u") == ["online@primadz.com"] and ml.get("p") == ["office-pass"], "webmail login: catch-all + office password"
assert any("Activate Account" in l for l in logs)
assert any("Na-activate" in l for l in logs), "activation detected"
assert signin == FORM["email"] + "|office-pass", "Sign In: client email + office password"
assert regpw == "office-pass|office-pass", "register password = office password"
assert bad is None, "walang ibang payment option na pinindot"
assert [r[1] for r in results] == ["QR_READY", "PAID"], results
assert any("TERMS" in l for l in logs) and any("DATA PRIVACY" in l for l in logs), "automatic ang mga popup"
assert not any("PROFILE PREVIEW" in l for l in logs), "hindi ginagalaw ang PROFILE PREVIEW"
print("PASS test_nbi")

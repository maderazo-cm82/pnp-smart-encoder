"""PNP: may account na ang email pero iba ang password ("Invalid email or password").
Forgot Password → webmail (online@primadz.com) → hanapin ang email ng applicant, suriin ang email at pangalan →
"Click here to change your password" → office password → login ulit → tuloy hanggang sa schedule."""
import copy, sys, threading, tempfile
from http.server import HTTPServer
from pathlib import Path
from urllib.parse import unquote
sys.path.insert(0, str(Path(__file__).resolve().parents[1])); sys.path.insert(0, str(Path(__file__).resolve().parent))
import test_auto as ta, test_flow as tf, test_erp as te, test_registered as tr  # noqa
import pnp_encoder as pe

DUP = "dup.client@primadz.com"   # may account sa mock (Email already exists) pero hindi tugma ang password
RESET = set()
_old = "cap('register','/signin?ok=1',100)"
tf.REGISTER = tf.REGISTER.replace(_old, (
    "(document.querySelector('input[name=email]').value === '" + DUP + "' ? "
    "(document.body.insertAdjacentHTML('beforeend', '<div class=swal2-popup><div class=swal2-title>Error</div>"
    "<div class=swal2-html-container>Registration failed. Email already exists.</div>"
    "<button class=swal2-confirm onclick=this.parentNode.remove()>OK</button></div>'), fetch('/click?b=exists')) : "
    + _old + ")"))
tf.SIGNIN = tf.SIGNIN.replace("<button onclick=\"go()\">Sign in</button>",
                              "<button onclick=\"go()\">Sign in</button><a href=\"/forgot\">Forgot Password? Click here</a>")
FORGOT = """<html><body><h3>Reset your Password</h3><input type=email placeholder=Email>
<button onclick="fetch('/click?b=forgot&e='+encodeURIComponent(document.querySelector('input').value));
 document.body.insertAdjacentHTML('beforeend','<div class=swal2-popup><div class=swal2-title>Success</div><div class=swal2-html-container>If an account with this email exists, a password reset link has been sent.</div><button class=swal2-confirm onclick=this.parentNode.remove()>OK</button></div>')">Reset Password</button></body></html>"""
RESETPW = """<html><body><input type=password name=password><input type=password name=password_confirmation>
<button onclick="fetch('/click?b=changed&p='+encodeURIComponent(document.querySelector('input').value));
 document.body.insertAdjacentHTML('beforeend','<div class=swal2-popup><div class=swal2-html-container>Password changed successfully.</div><button class=swal2-confirm onclick=this.parentNode.remove()>OK</button></div>')">Change Password</button></body></html>"""
WEBMAIL = None  # binubuo sa ibaba (kailangan ang pangalan ng applicant)
SEEN_PW = {}

_h = tf.handler
def handler(route, request):
    url = request.url
    if "/isreg?" in url:
        e = unquote(url.split("e=")[1])
        if e in RESET or e == "old.client@primadz.com" or tf.CAPTURE.get("register", {}).get("email") == e:
            return route.fulfill(status=200, body="yes")
        return route.fulfill(status=200, body="no")
    if "b=changed" in url:
        RESET.add(DUP); SEEN_PW["new"] = unquote(url.split("p=")[1])
    if "/forgot" in url.split("?")[0]:
        return route.fulfill(status=200, content_type="text/html", body=FORGOT)
    if "/resetpw" in url:
        return route.fulfill(status=200, content_type="text/html", body=RESETPW)
    return _h(route, request)
tf.handler = handler


def webmail_route(route, request):
    if "/__mail" in request.url:
        SEEN_PW["mail"] = unquote(request.url.split("u=")[1].split("&")[0]), unquote(request.url.split("p=")[1])
        return route.fulfill(status=200, body="ok")
    route.fulfill(status=200, content_type="text/html", body=WEBMAIL)


class RB(tf.RoutedBrowser):
    def new_context(self, **kw):
        ctx = super().new_context(**kw)
        ctx.route("https://webmail.hostinger.com/**", webmail_route)
        return ctx


te.ITEM = copy.deepcopy(te.ITEM); te.ITEM["customerEmail"] = DUP
tf.CAPTURE.clear(); te.RESULTS.clear(); ta.CLICKS.clear()
srv = HTTPServer(("127.0.0.1", 0), te.H); threading.Thread(target=srv.serve_forever, daemon=True).start()
store = pe.ErpStore(f"http://127.0.0.1:{srv.server_port}", te.TOKEN, "Testpass1234!"); store.claim_supported = False
rec = store.queue_records()[0]
full = f'{rec.get("Given Name")} {rec.get("Middle Name")} {rec.get("Surname")}'.upper()
WEBMAIL = """<html><body><div id=app><form onsubmit="event.preventDefault(); login()"><input type=email name=email>
<input type=password name=password><button type=submit>Log in</button></form></div><script>
const MAILS = [{to:'someone.else@primadz.com', name:'PEDRO X SANTOS'}, {to:'""" + DUP + """', name:'""" + full + """'}];
function login(){ fetch('/__mail?u='+encodeURIComponent(document.querySelector('[name=email]').value)+'&p='+encodeURIComponent(document.querySelector('[name=password]').value)); showList(''); }
function showList(q){ document.getElementById('app').innerHTML = '<input placeholder="Search mail" onkeydown="if(event.keyCode==13)showList(this.value)"><ul>'
  + MAILS.filter(m => !q || m.to.includes(q)).map(m => '<li onclick="openMail(' + MAILS.indexOf(m) + ')">Forgot Password Procedure</li>').join('') + '</ul>'; }
function openMail(i){ const m = MAILS[i]; document.getElementById('app').innerHTML = '<p>To: ' + m.to + '</p><iframe srcdoc="<h2>Forgot Password Procedure</h2><p>Name ' + m.name
  + '</p><a href=&quot;https://pnpclearance.ph/resetpw?t=' + i + '&quot;>Click here to change your password</a>"></iframe>'; }
</script></body></html>"""

enc = pe.Encoder(store, "T", Path(tempfile.mkdtemp()), auto_confirm=True, schedule_checkpoint=True)
panels = []
orig = enc.wait_for
def wf(page, done, key, title, html, buttons, poll=0.5):
    if key.startswith("exists"):
        panels.append(title); return "reject"
    if key.startswith("profcp"):
        return "save"
    if key.startswith("manual"):
        # 2026.12.5.23: DONE checks Transaction History, so "save" an appointment on the mock site first
        tf.CAPTURE.setdefault("appointment", {"chosen": "Dec 31, 2099 8:00 AM to 12:00 PM"})
        return "done"
    return orig(page, done, key, title, html, buttons, poll)
enc.wait_for = wf
from playwright.sync_api import sync_playwright
with sync_playwright() as p:
    b = p.chromium.launch(); enc.process(RB(b), rec); b.close()
srv.shutdown()
stages = [r.get("stage") for r in te.RESULTS if r.get("stage")]
print("clicks:", ta.CLICKS, "| panels:", panels, "| stages:", stages, "| mail user:", SEEN_PW.get("mail", ("?",))[0])
kinds = [c.split("&")[0] for c in ta.CLICKS]
assert "exists" in kinds and "forgot" in kinds and "changed" in kinds, kinds
assert "forgot&e=dup.client%40primadz.com" in ta.CLICKS, "Forgot Password gamit ang email galing ERP"
assert SEEN_PW["mail"] == ("online@primadz.com", rec.get("Password")), "webmail: online + office password"
assert SEEN_PW["new"] == rec.get("Password"), "bagong password = office password"
assert not panels, "napalitan ang password: walang pause na kailangan"
assert stages[-1] == "APPOINTMENT_SAVED", stages
print("PASS test_password_reset")

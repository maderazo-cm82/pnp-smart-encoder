"""QR auto-encode kapag may PNP account na ang @primadz.com email (2026.12.5.19):
1) iba ang password: Forgot Password > webmail > office password > update ng profile hanggang Profile Saved, walang pause
2) tama ang password: diretso sa update
3) ibang tao ang nasa account (iba ang birth date): ERROR "Needs staff", walang na-save
4) walang reset email para sa customer: ERROR "Needs staff"
5) hindi @primadz.com: hindi sinusubukan ang reset
6) dalawang reset na sabay: isa-isa lang sa webmail"""
import copy, sys, tempfile, threading, time
from http.server import HTTPServer
from pathlib import Path
from urllib.parse import unquote
sys.path.insert(0, str(Path(__file__).resolve().parents[1])); sys.path.insert(0, str(Path(__file__).resolve().parent))
import test_registered as tr, test_auto as ta, test_flow as tf, test_erp as te, pnp_encoder as pe, webmail as wm  # noqa
from playwright.sync_api import sync_playwright

wm._guard_file = lambda: Path(tempfile.gettempdir()) / "test_bg_reset_guard.json"
FAILS = []


def check(name, ok, detail=""):
    print(("PASS " if ok else "FAIL ") + name + (f"  ({detail})" if detail and not ok else ""))
    if not ok:
        FAILS.append(name)


# Mock site: lahat ng email dito ay may account na; naka-lock ang pangalan at birth date gaya ng totoong site
OLD_PW, SITE_BDAY, NO_MAIL, SAVED, EVENTS = set(), {"v": "Mar 02, 1990"}, set(), {}, []
_exists = ("(document.body.insertAdjacentHTML('beforeend', '<div class=swal2-popup><div class=swal2-title>Error</div>"
           "<div class=swal2-html-container>Registration failed. Email already exists.</div>"
           "<button class=swal2-confirm onclick=this.parentNode.remove()>OK</button></div>'))")
assert "cap('register','/signin?ok=1',100)" in tf.REGISTER
tf.REGISTER = tf.REGISTER.replace("cap('register','/signin?ok=1',100)", _exists)
tf.SIGNIN = tf.SIGNIN.replace('Sign in</button>', 'Sign in</button><a href="/forgot">Forgot Password? Click here</a>', 1)
FORGOT = """<html><body><input type=email placeholder=Email><button onclick="fetch('/ev?forgot='+encodeURIComponent(document.querySelector('input').value));
 document.body.insertAdjacentHTML('beforeend','<div class=swal2-popup><div class=swal2-html-container>A password reset link has been sent.</div><button class=swal2-confirm onclick=this.parentNode.remove()>OK</button></div>')">Reset Password</button></body></html>"""
RESETPW = """<html><body><input type=password><input type=password><button onclick="fetch('/ev?changed='+encodeURIComponent(new URLSearchParams(location.search).get('e'))+'&p='+document.querySelector('input').value);
 document.body.insertAdjacentHTML('beforeend','<div class=swal2-popup><div class=swal2-html-container>Password changed successfully.</div><button class=swal2-confirm onclick=this.parentNode.remove()>OK</button></div>')">Change Password</button></body></html>"""
MAIL = """<html><body><div id=app><form onsubmit="event.preventDefault(); showList('')"><input type=email name=email>
<input type=password name=password><button type=submit>Log in</button></form></div><script>const NOMAIL=%s;
function showList(q){ document.getElementById('app').innerHTML='<input placeholder="Search mail" onkeydown="if(event.keyCode==13)showList(this.value)"><ul>'
 + (q && !NOMAIL.includes(q) ? '<li onclick="openMail(\\''+q+'\\')">Forgot Password Procedure</li>' : '') + '</ul>'; }
function openMail(e){ document.getElementById('app').innerHTML='<p>To: '+e+'</p><iframe srcdoc="<h2>Forgot Password Procedure</h2><p>Name MARIA REYES SANTOS</p><a href=&quot;https://pnpclearance.ph/resetpw?e='+e+'&quot;>Click here to change your password</a>"></iframe>'; }
</script></body></html>"""


def profile_page():
    locked = (f'<input id=lk1 disabled value="MARIA"><input id=lk2 disabled value="REYES"><input id=lk3 disabled value="SANTOS">'
              f'<input id=lk4 disabled value="{SITE_BDAY["v"]}">')
    # lumang laman: iba ang house no; may magulang na hindi itinatanong sa QR form
    old = "<script>houseno.value='OLD HOUSE 9'; fathergivenname.value='PEDRO'; fathersurname.value='SANTOS';</script>"
    return tf.PROFILE.replace("<select id=qualifier", locked + "<select id=qualifier", 1).replace("</body>", old + "</body>")


_h = tf.handler
def handler(route, request):
    url = request.url
    html = lambda b: route.fulfill(status=200, content_type="text/html; charset=utf-8", body=b)
    if "/isreg?" in url:
        return route.fulfill(status=200, body="no" if unquote(url.split("e=")[1]) in OLD_PW else "yes")
    if "/ev?" in url:
        q = unquote(url.split("/ev?")[1]); EVENTS.append(q)
        if q.startswith("changed="):
            OLD_PW.discard(q.split("=")[1].split("&")[0])
        return route.fulfill(status=200, body="ok")
    path = url.split("pnpclearance.ph", 1)[1].split("?")[0]
    if path in ("/forgot", "/resetpw", "/view/Applicant"):
        return html({"/forgot": FORGOT, "/resetpw": RESETPW}.get(path) or profile_page())
    return _h(route, request)
tf.handler = handler


class RB(tf.RoutedBrowser):
    def new_context(self, **kw):
        ctx = super().new_context(**kw)
        import json
        ctx.route("https://webmail.hostinger.com/**", lambda route, _r: route.fulfill(
            status=200, content_type="text/html", body=MAIL % json.dumps(sorted(NO_MAIL))))
        return ctx


def run(email):
    """Isang background encode; ibinabalik ang (stages, huling remarks, mga click, waits, na-save na profile)."""
    tf.CAPTURE.clear(); ta.CLICKS.clear(); te.RESULTS.clear(); EVENTS.clear()
    te.ITEM = copy.deepcopy(te.ITEM); te.ITEM["customerEmail"] = email
    for k in [k for k in te.ITEM["pnpProfile"] if k.startswith(("father", "mother", "spouse"))]:
        te.ITEM["pnpProfile"][k] = ""
    srv = HTTPServer(("127.0.0.1", 0), te.H); threading.Thread(target=srv.serve_forever, daemon=True).start()
    store = pe.ErpStore(f"http://127.0.0.1:{srv.server_port}", te.TOKEN, "Testpass1234!"); store.claim_supported = False
    enc = pe.Encoder(store, "BG", Path(tempfile.mkdtemp())).make_background()
    waits, orig = [], enc.wait_for
    enc.wait_for = lambda page, done, key, *a, **k: (waits.append(key), orig(page, done, key, *a, **k))[1]
    with sync_playwright() as p:
        b = p.chromium.launch(); enc.process(RB(b), store.queue_records()[0]); b.close()
    srv.shutdown()
    return ([r["stage"] for r in te.RESULTS], (te.RESULTS[-1].get("remarks") or "") if te.RESULTS else "",
            list(ta.CLICKS), waits, dict(tf.CAPTURE.get("profile") or {}))


# 1) iba ang password
OLD_PW.add("dup.one@primadz.com")
stages, remark, clicks, waits, saved = run("dup.one@primadz.com")
print("   ", stages, remark, EVENTS)
check("wrong password: reset asked for this email", "forgot=dup.one@primadz.com" in EVENTS, EVENTS)
check("wrong password: changed to the office password",
      any(e.startswith("changed=dup.one@primadz.com&p=Testpass1234!") for e in EVENTS), EVENTS)
check("wrong password: ends at PROFILE_SAVED", stages[-1:] == ["PROFILE_SAVED"] and "ERROR" not in stages, (stages, remark))
check("no pause for staff", not waits, waits)
check("no appointment", "APPOINTMENT_SAVED" not in stages, stages)
check("staff can see what changed", "Existing PNP account updated" in remark and "House No" in remark, remark)
check("new address saved", saved.get("houseno") == "12 RIZAL ST", saved.get("houseno"))
check("old parent names kept when blank in the ERP", saved.get("fathergivenname") == "PEDRO", saved.get("fathergivenname"))

# 2) tama ang password
stages, remark, clicks, waits, saved = run("dup.two@primadz.com")
check("right password: PROFILE_SAVED without a reset", stages[-1:] == ["PROFILE_SAVED"] and not EVENTS, (stages, remark, EVENTS))

# 3) ibang tao
SITE_BDAY["v"] = "Jul 15, 1990"
stages, remark, clicks, waits, saved = run("dup.three@primadz.com")
SITE_BDAY["v"] = "Mar 02, 1990"
check("another person: ERROR", stages[-1:] == ["ERROR"] and "does not match" in remark, (stages, remark))
check("another person: nothing saved", not saved and "saveprofile" not in clicks, (saved, clicks))

# 4) walang reset email (pinaikli ang 2 minutong hintay)
OLD_PW.add("dup.four@primadz.com"); NO_MAIL.add("dup.four@primadz.com")
real_time, skew = time.time, [0.0]
real_open = wm.open_message
def slow_open(*a, **k):
    skew[0] += 60
    return real_open(*a, **{**k, "timeout": 1})
class FastTime:
    def __getattr__(self, n): return getattr(time, n)
    def time(self): return real_time() + skew[0]
wm.open_message, pe.time = slow_open, FastTime()
stages, remark, clicks, waits, saved = run("dup.four@primadz.com")
wm.open_message, pe.time = real_open, time
check("no reset email: ERROR Needs staff", stages[-1:] == ["ERROR"] and "Needs staff" in remark and "could not sign in" in remark, (stages, remark))
check("no reset email: nothing saved", not saved, saved)

# 5) hindi office email
OLD_PW.add("someone@gmail.com")
stages, remark, clicks, waits, saved = run("someone@gmail.com")
check("not an office email: ERROR, no reset sent", stages[-1:] == ["ERROR"] and not EVENTS, (stages, remark, EVENTS))

# 6) isa-isa ang reset sa PC
enc = pe.Encoder(None, "BG", Path(tempfile.mkdtemp())).make_background()
inside, peak = [0], [0]
def fake(page, rec):
    inside[0] += 1; peak[0] = max(peak[0], inside[0]); time.sleep(0.3); inside[0] -= 1
    return True
enc._reset_password = fake
rec = pe.Record(1, {"Email": "a@primadz.com"})
ts = [threading.Thread(target=enc.reset_password, args=(None, rec)) for _ in range(3)]
enc._stop_only = lambda page: None
[t.start() for t in ts]; [t.join() for t in ts]
check("resets run one at a time", peak[0] == 1, peak)

print("ALL PASS" if not FAILS else f"FAILED: {FAILS}")
sys.exit(1 if FAILS else 0)

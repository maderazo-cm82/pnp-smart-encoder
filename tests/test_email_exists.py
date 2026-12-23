"""PNP: CREATE ACCOUNT → "Registration failed. Email already exists." Hindi na humihinto ang automation:
OK → subukang mag-Sign In ulit → (hindi makapasok) pause na may RE-ENCODE (alternate email) → bagong account →
tuloy hanggang sa schedule."""
import copy, sys, threading, tempfile
from http.server import HTTPServer
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1])); sys.path.insert(0, str(Path(__file__).resolve().parent))
import test_auto as ta, test_flow as tf, test_erp as te, test_registered as tr, pnp_encoder as pe

DUP = "dup.client@primadz.com"
old = "cap('register','/signin?ok=1',100)"
assert old in tf.REGISTER
tf.REGISTER = tf.REGISTER.replace(old, (
    "(document.querySelector('input[name=email]').value === '" + DUP + "' ? "
    "(document.body.insertAdjacentHTML('beforeend', '<div class=swal2-popup><div class=swal2-title>Error</div>"
    "<div class=swal2-html-container>Registration failed. Email already exists.</div>"
    "<button class=swal2-confirm onclick=this.parentNode.remove()>OK</button></div>'), fetch('/click?b=exists')) : "
    + old + ")"))

te.ITEM = copy.deepcopy(te.ITEM); te.ITEM["customerEmail"] = DUP
tf.CAPTURE.clear(); te.RESULTS.clear(); ta.CLICKS.clear()
srv = HTTPServer(("127.0.0.1", 0), te.H); threading.Thread(target=srv.serve_forever, daemon=True).start()
store = pe.ErpStore(f"http://127.0.0.1:{srv.server_port}", te.TOKEN, "Testpass1234!"); store.claim_supported = False
rec = store.queue_records()[0]
enc = pe.Encoder(store, "T", Path(tempfile.mkdtemp()), auto_confirm=True, schedule_checkpoint=True)
seen = []
orig = enc.wait_for
def wf(page, done, key, title, html, buttons, poll=0.5):
    if key.startswith("exists"):
        seen.append((title, [b["label"] for b in buttons]))
        page.evaluate(pe.PANEL_JS, {"key": key, "title": title, "html": html, "buttons": buttons})
        page.fill("#pnp-alt-email", "dup.client.new1990@primadz.com")
        return "reencode"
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
    b = p.chromium.launch(); enc.process(tf.RoutedBrowser(b), rec); b.close()
srv.shutdown()
stages = [r.get("stage") for r in te.RESULTS if r.get("stage")]
email_saves = [r for r in te.RESULTS if (r.get("profile") or {}).get("email")]
print(seen, "| clicks:", ta.CLICKS, "| stages:", stages)
assert "exists" in ta.CLICKS, "lumabas ang Email already exists"
assert seen and seen[0][0] == "May account na ang email" and "RE-ENCODE (new account)" in seen[0][1]
assert email_saves and email_saves[0]["profile"]["email"] == "dup.client.new1990@primadz.com"
assert stages[-1] == "APPOINTMENT_SAVED", stages
print("PASS test_email_exists")

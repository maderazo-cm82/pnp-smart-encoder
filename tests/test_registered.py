"""Test: tinitingnan muna kung registered na (login), at in-a-update ang profile."""
import copy, sys, threading
from http.server import HTTPServer
from pathlib import Path
sys.path.insert(0, str(__import__("pathlib").Path(__file__).resolve().parents[1])); sys.path.insert(0, str(__import__("pathlib").Path(__file__).resolve().parent))
import test_auto as ta
import test_flow as tf
import test_erp as te
import pnp_encoder as pe

tf.SIGNIN = """<html><body><input type=email placeholder=Email><input type=password>
<button onclick="go()">Sign in</button>
<div id=err class=swal2-html-container style="display:none">Invalid email or password.</div>
<script>async function go(){ const e=document.querySelector('input[type=email]').value;
 const r = await fetch('/isreg?e='+encodeURIComponent(e)).then(r=>r.text());
 if (r==='yes') { fetch('/click?b=login-ok'); location.href='/profile'; }
 else { fetch('/click?b=login-fail'); document.getElementById('err').style.display='block'; } }</script>
</body></html>"""


_h = tf.handler
def handler(route, request):
    if "/isreg?" in request.url:
        e = request.url.split("e=")[1].replace("%40", "@")
        reg = e == "old.client@primadz.com" or tf.CAPTURE.get("register", {}).get("email") == e
        return route.fulfill(status=200, body="yes" if reg else "no")
    return _h(route, request)
tf.handler = handler

auto_save_profile_pause = ta.auto_save_profile_pause


def run(email):
    tf.CAPTURE.clear()
    ta.CLICKS.clear(); te.RESULTS.clear()
    te.ITEM = copy.deepcopy(te.ITEM); te.ITEM["customerEmail"] = email
    srv = HTTPServer(("127.0.0.1", 0), te.H)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    store = pe.ErpStore(f"http://127.0.0.1:{srv.server_port}", te.TOKEN, "Testpass1234!")
    store.claim_supported = False
    rec = store.queue_records()[0]
    enc = ta.auto_save_profile_pause(pe.Encoder(store, "T", Path("/tmp/flowtest/logs_reg"), auto_confirm=True))
    from playwright.sync_api import sync_playwright
    with sync_playwright() as p:
        b = p.chromium.launch(); enc.process(tf.RoutedBrowser(b), rec); b.close()
    srv.shutdown()
    print(email, "CLICKS:", ta.CLICKS)
    for r in te.RESULTS:
        print("   ", r["stage"], "|", r["referenceNumber"], "|", r["remarks"][:70])


if __name__ == "__main__":
    run("old.client@primadz.com")
    run("new.client@primadz.com")

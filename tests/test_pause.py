import sys, copy, threading, time
from http.server import HTTPServer
from pathlib import Path
sys.path.insert(0, str(__import__("pathlib").Path(__file__).resolve().parents[1])); sys.path.insert(0, str(__import__("pathlib").Path(__file__).resolve().parent))
import test_registered as tr, test_auto as ta, test_flow as tf, test_erp as te, pnp_encoder as pe
# 2FA popup na lumalabas 1.5s pagkatapos mag-load
tf.SIGNIN = tf.SIGNIN.replace("location.href='/profile';", "location.href='/home2';")
_h = tf.handler
def h(route, request):
    if request.url.endswith("/home2"):
        return route.fulfill(status=200, content_type="text/html", body="""<html><body>Dashboard
        <script>setTimeout(()=>{const d=document.createElement('div');d.innerHTML='<button onclick="fetch(\\'/click?b=remind\\');this.remove()">Remind Me Later</button>';document.body.appendChild(d)},1500)</script></body></html>""")
    return _h(route, request)
tf.handler = h
te.ITEM = copy.deepcopy(te.ITEM); te.ITEM["customerEmail"] = "old.client@primadz.com"
tf.CAPTURE.clear(); te.RESULTS.clear(); ta.CLICKS.clear()
srv = HTTPServer(("127.0.0.1", 0), te.H); threading.Thread(target=srv.serve_forever, daemon=True).start()
store = pe.ErpStore(f"http://127.0.0.1:{srv.server_port}", te.TOKEN, "Testpass1234!"); store.claim_supported = False
rec = store.queue_records()[0]
enc = ta.auto_save_profile_pause(pe.Encoder(store, "T", Path("/tmp/flowtest/logs_p"), auto_confirm=True, schedule_checkpoint=True, payment_checkpoint=True))
seen = {}
orig = enc.wait_for
def wf(page, done, key, title, html, buttons, poll=0.5):
    if key.startswith("manual"):
        seen["pause_panel"] = "NAKA-PAUSE" in html
        seen["station"] = page.evaluate("document.getElementById('pstation').value")
        seen["clicks_at_pause"] = list(ta.CLICKS)
        # encoder: pili ng slot, Next, Next, Save Appointment, Save
        page.locator(".calendarapp-content .fc-event").nth(3).click(); time.sleep(0.3)
        for _ in range(2): page.locator('a[href="#next"]').first.click(); time.sleep(0.3)
        page.locator('a[href="#finish"]').click(); page.locator(".swal2-confirm").click()
        page.wait_for_url("**/viewTransaction", timeout=10000)
        return "done"
    return orig(page, done, key, title, html, buttons, poll)
enc.wait_for = wf
from playwright.sync_api import sync_playwright
with sync_playwright() as p:
    b = p.chromium.launch(); enc.process(tf.RoutedBrowser(b), rec); b.close()
srv.shutdown()
print(seen); print("CLICKS:", ta.CLICKS)
for r in te.RESULTS: print("  ", r["stage"], r["referenceNumber"], r["appointment"], "|", r["remarks"][:60])

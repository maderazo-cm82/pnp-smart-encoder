"""Kapag na-logout ang browser ng program (hal. nag-login ang encoder sa sariling Chrome),
dapat mag-login ulit bago basahin ang Transaction History."""
import sys, copy, threading, time
from http.server import HTTPServer
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1])); sys.path.insert(0, str(Path(__file__).resolve().parent))
import test_registered as tr, test_auto as ta, test_flow as tf, test_erp as te, pnp_encoder as pe
state = {"logged_out": False, "redirected": 0}
_h = tf.handler
def h(route, request):
    if "/viewTransaction" in request.url and state["logged_out"]:
        state["logged_out"] = False; state["redirected"] += 1
        return route.fulfill(status=200, content_type="text/html", body=tf.SIGNIN)  # login page = na-logout
    return _h(route, request)
tf.handler = h
te.ITEM = copy.deepcopy(te.ITEM); te.ITEM["customerEmail"] = "old.client@primadz.com"
srv = HTTPServer(("127.0.0.1", 0), te.H); threading.Thread(target=srv.serve_forever, daemon=True).start()
store = pe.ErpStore(f"http://127.0.0.1:{srv.server_port}", te.TOKEN, "Testpass1234!"); store.claim_supported = False
rec = store.queue_records()[0]
enc = ta.auto_save_profile_pause(pe.Encoder(store, "T", Path("/tmp/flowtest/logs_rl"), auto_confirm=True, schedule_checkpoint=True))
orig = enc.wait_for
def wf(page, done, key, title, html, buttons, poll=0.5):
    if key.startswith("manual"):
        page.locator(".calendarapp-content .fc-event").nth(3).click(); time.sleep(0.3)
        for _ in range(2): page.locator('a[href="#next"]').first.click(); time.sleep(0.3)
        page.locator('a[href="#finish"]').click(); page.locator(".swal2-confirm").click()
        page.wait_for_url("**/viewTransaction", timeout=10000)
        page.goto("about:blank")          # umalis sa page
        state["logged_out"] = True         # parang na-logout dahil sa sariling Chrome
        return "done"
    return orig(page, done, key, title, html, buttons, poll)
enc.wait_for = wf
from playwright.sync_api import sync_playwright
with sync_playwright() as pw:
    b = pw.chromium.launch(); enc.process(tf.RoutedBrowser(b), rec); b.close()
srv.shutdown()
print("redirected to signin:", state["redirected"])
print([(r["stage"], r["referenceNumber"]) for r in te.RESULTS])

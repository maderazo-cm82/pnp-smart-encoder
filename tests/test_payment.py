import sys, threading, copy
from http.server import HTTPServer
from pathlib import Path
sys.path.insert(0, str(__import__("pathlib").Path(__file__).resolve().parents[1])); sys.path.insert(0, str(__import__("pathlib").Path(__file__).resolve().parent))
import test_registered as tr
import test_auto as ta
import test_flow as tf
import test_erp as te
import pnp_encoder as pe

_vt = tf.view_tx_html
tf.view_tx_html = lambda: _vt().replace("</body></html>",
    "<button type=button onclick=\"fetch('/click?b=paybtn'); pm.style.display='block'\">Click here to Pay for More Payment Option</button>"
    "<div id=pm style='display:none'>Select Payment Method"
    "<div id=payment-lbp onclick=\"fetch('/click?b=lbp'); pm.style.display='none'; cf.style.display='block'\">Landbank</div>"
    "<div id=payment-gcash onclick=\"fetch('/click?b=gcash'); pm.style.display='none'; cf.style.display='block'\">GCash</div></div>"
    "<div id=cf style='display:none'>Confirm Payment Method <button class=swal2-confirm onclick=\"fetch('/click?b=yesproceed'); location.href='/fake-gcash-qr'\">Yes, proceed</button></div>"
    "</body></html>")
_h2 = tf.handler
def h2(route, request):
    if "/fake-gcash-qr" in request.url:
        return route.fulfill(status=200, body="<html><body><h1>GCash QR</h1><img alt=qr></body></html>", content_type="text/html")
    return _h2(route, request)
tf.handler = h2
te.ITEM = copy.deepcopy(te.ITEM); te.ITEM["customerEmail"] = "old.client@primadz.com"
ta.CLICKS.clear(); te.RESULTS.clear(); tf.CAPTURE.clear()
srv = HTTPServer(("127.0.0.1", 0), te.H); threading.Thread(target=srv.serve_forever, daemon=True).start()
store = pe.ErpStore(f"http://127.0.0.1:{srv.server_port}", te.TOKEN, "Testpass1234!"); store.claim_supported = False
rec = store.queue_records()[0]
enc = ta.auto_save_profile_pause(pe.Encoder(store, "T", Path("/tmp/flowtest/logs_pay"), auto_confirm=True, payment_checkpoint=True))
seen = {}
orig = enc.wait_for
def wf(page, done, key, title, html, buttons, poll=0.5):
    if key.startswith("paysel"):
        return "gcash"
    if key.startswith("payqr"):
        seen["url_at_qr"] = page.url; seen["qr_ok"] = "i-scan" in html
        return "paid"
    return orig(page, done, key, title, html, buttons, poll)
enc.wait_for = wf
from playwright.sync_api import sync_playwright
with sync_playwright() as p:
    b = p.chromium.launch(); enc.process(tf.RoutedBrowser(b), rec); b.close()
srv.shutdown()
print("CLICKS:", ta.CLICKS, seen)
for r in te.RESULTS: print("  ", r["stage"], r["referenceNumber"], r["paymentStatus"], "|", r["remarks"][:60])

"""AUTO mode test: walang tao — dapat ang program mismo ang magki-click ng mga button."""
import json, sys, threading
from pathlib import Path
sys.path.insert(0, str(__import__("pathlib").Path(__file__).resolve().parents[1])); sys.path.insert(0, str(__import__("pathlib").Path(__file__).resolve().parent))
import pnp_encoder as pe
import test_flow as tf
import test_erp as te

CLICKS = []

# Registration: tunay na buttons (CREATE ACCOUNT -> review dialog -> Yes)
tf.REGISTER = tf.REGISTER.replace(
    "const iv=setInterval(()=>{ if(agree.checked){ clearInterval(iv); cap('register','/signin?ok=1',800);} },300);",
    "")
tf.REGISTER = tf.REGISTER.replace("</body></html>", """
<button type=submit onclick="event.preventDefault(); fetch('/click?b=create'); rv.style.display='block'">CREATE ACCOUNT</button>
<div id=rv style="display:none">Review Your Information
 <button type=button onclick="fetch('/click?b=confirm'); rv.style.display='none'; yes.style.display='block'">Confirm &amp; Create Account</button></div>
<div id=yes style="display:none"><button type=button onclick="fetch('/click?b=yes'); cap('register','/signin?ok=1',100)">Yes, Create Account</button></div>
</body></html>""")
tf.PROFILE = tf.PROFILE.replace(
    "const iv=setInterval(()=>{{ if(barangay.value && document.getElementById('pnp-enc-panel')) {{ clearInterval(iv); cap('profile','/profile',1500); }} }},300);", "")
tf.PROFILE = tf.PROFILE.replace("</script></body></html>",
    "</script><button type=submit onclick=\"event.preventDefault(); fetch('/click?b=saveprofile'); cap('profile','/profile',100)\">Save Profile</button></body></html>")
_orig_appt = tf.appointment_html

def auto_save_profile_pause(enc):
    """Sa test: sinasagot ng 'I-SAVE ANG PROFILE' ang pause ng may record na (laging may pause mula 2026.12.1.3)."""
    orig = enc.wait_for
    def wf(page, done, key, title, html, buttons, poll=0.5):
        if key.startswith("profcp"):
            return "save"
        return orig(page, done, key, title, html, buttons, poll)
    enc.wait_for = wf
    return enc

def appt():
    h = _orig_appt().replace(
        "const iv=setInterval(()=>{{ if(steps>=2 && document.getElementById('pnp-enc-panel')) {{ clearInterval(iv); cap('appointment','/viewTransaction',1500); }} }},300);".replace("{{", "{").replace("}}", "}"), "")
    return h.replace("</script></body></html>", """</script>
<a href="#finish" onclick="fetch('/click?b=finish'); sw.style.display='block'; return false">Save Appointment</a>
<div id=sw style="display:none">Are you sure? <button class=swal2-confirm onclick="fetch('/click?b=swalsave'); cap('appointment','/viewTransaction',100)">Save</button></div>
</body></html>""")
tf.appointment_html = appt

_orig_handler = tf.handler
def handler(route, request):
    if "/click?" in request.url:
        CLICKS.append(request.url.split("b=")[1]); return route.fulfill(status=200, body="ok")
    return _orig_handler(route, request)
tf.handler = handler


def main():
    from http.server import HTTPServer
    srv = HTTPServer(("127.0.0.1", 0), te.H)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    store = pe.ErpStore(f"http://127.0.0.1:{srv.server_port}", te.TOKEN, "Testpass1234!")
    store.claim_supported = False
    rec = store.records()[0]
    enc = auto_save_profile_pause(pe.Encoder(store, "AUTO TESTER", Path("/tmp/flowtest/logs_auto"), auto_confirm=True))
    from playwright.sync_api import sync_playwright
    with sync_playwright() as p:
        b = p.chromium.launch()
        enc.process(tf.RoutedBrowser(b), rec)
        b.close()
    print("CLICKS:", CLICKS)
    for r in te.RESULTS:
        print("POST", r["stage"], r["referenceNumber"], r["remarks"][:80])
    srv.shutdown()


if __name__ == "__main__":
    main()

import sys, copy, threading
from http.server import HTTPServer
from pathlib import Path
sys.path.insert(0, str(__import__("pathlib").Path(__file__).resolve().parents[1])); sys.path.insert(0, str(__import__("pathlib").Path(__file__).resolve().parent))
import test_registered as tr, test_auto as ta, test_flow as tf, test_erp as te, pnp_encoder as pe
tf.REGISTER = tf.REGISTER.replace(
    """onclick="event.preventDefault(); fetch('/click?b=create'); rv.style.display='block'">CREATE ACCOUNT""",
    """onclick="event.preventDefault(); fetch('/click?b=create'); const v=document.querySelector('[name=birthday]').value; if(!/^\\d{4}-\\d{2}-\\d{2}$/.test(v)){ bderr.style.display='block'; return;} bderr.style.display='none'; rv.style.display='block'">CREATE ACCOUNT""")
tf.REGISTER = tf.REGISTER.replace("</body></html>", "<div id=bderr class=invalid-feedback style='display:none'>Please enter a valid date in the format yyyy-mm-dd</div></body></html>")
te.ITEM = copy.deepcopy(te.ITEM); te.ITEM["customerEmail"] = "new.bday@primadz.com"
tf.CAPTURE.clear(); te.RESULTS.clear(); ta.CLICKS.clear()
srv = HTTPServer(("127.0.0.1", 0), te.H); threading.Thread(target=srv.serve_forever, daemon=True).start()
store = pe.ErpStore(f"http://127.0.0.1:{srv.server_port}", te.TOKEN, "Testpass1234!"); store.claim_supported = False
rec = store.queue_records()[0]
enc = ta.auto_save_profile_pause(pe.Encoder(store, "T", Path("/tmp/flowtest/logs_b"), auto_confirm=True))
from playwright.sync_api import sync_playwright
with sync_playwright() as p:
    b = p.chromium.launch(); enc.process(tf.RoutedBrowser(b), rec); b.close()
srv.shutdown()
print("birthday sent:", tf.CAPTURE.get("register", {}).get("birthday"), ta.CLICKS[:5])
for r in te.RESULTS: print("  ", r["stage"], r["remarks"][:80])

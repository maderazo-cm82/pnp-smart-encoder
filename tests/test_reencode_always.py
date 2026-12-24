"""Bagong account (walang record): nasa pause bago SAVE PROFILE pa rin ang alternate email + RE-ENCODE."""
import copy, sys, threading, tempfile
from http.server import HTTPServer
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1])); sys.path.insert(0, str(Path(__file__).resolve().parent))
import test_auto as ta, test_flow as tf, test_erp as te, test_registered as tr, pnp_encoder as pe

te.ITEM = copy.deepcopy(te.ITEM); te.ITEM["customerEmail"] = "bago.client95@primadz.com"
tf.CAPTURE.clear(); te.RESULTS.clear(); ta.CLICKS.clear()
srv = HTTPServer(("127.0.0.1", 0), te.H); threading.Thread(target=srv.serve_forever, daemon=True).start()
# DONE (2026.12.5.23) checks Transaction History: the encoder 'saved' an appointment on the mock site
tf.CAPTURE["appointment"] = {"chosen": "Dec 31, 2099 8:00 AM to 12:00 PM"}
store = pe.ErpStore(f"http://127.0.0.1:{srv.server_port}", te.TOKEN, "Testpass1234!"); store.claim_supported = False
rec = store.queue_records()[0]
enc = pe.Encoder(store, "T", Path(tempfile.mkdtemp()), auto_confirm=True, schedule_checkpoint=True, profile_checkpoint=True)
seen = []
orig = enc.wait_for
def wf(page, done, key, title, html, buttons, poll=0.5):
    if key.startswith("profcp"):
        seen.append(([b["label"] for b in buttons], 'id="pnp-alt-email"' in html))
        return "save"
    if key.startswith("manual"):
        return "done"
    return orig(page, done, key, title, html, buttons, poll)
enc.wait_for = wf
from playwright.sync_api import sync_playwright
with sync_playwright() as p:
    b = p.chromium.launch(); enc.process(tf.RoutedBrowser(b), rec); b.close()
srv.shutdown()
print(seen, ta.CLICKS)
assert "create" in ta.CLICKS, "bagong account ito"
assert seen and "RE-ENCODE (new account)" in seen[0][0] and seen[0][1], "may alternate email input at RE-ENCODE"
print("PASS test_reencode_always")

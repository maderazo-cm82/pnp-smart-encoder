import sys, copy, threading
from http.server import HTTPServer
from pathlib import Path
sys.path.insert(0, str(__import__("pathlib").Path(__file__).resolve().parents[1])); sys.path.insert(0, str(__import__("pathlib").Path(__file__).resolve().parent))
import test_registered as tr, test_auto as ta, test_flow as tf, test_erp as te, pnp_encoder as pe

def run(answer):
    te.ITEM = copy.deepcopy(te.ITEM); te.ITEM["customerEmail"] = "old.client@primadz.com"
    tf.CAPTURE.clear(); te.RESULTS.clear(); ta.CLICKS.clear()
    srv = HTTPServer(("127.0.0.1", 0), te.H); threading.Thread(target=srv.serve_forever, daemon=True).start()
    store = pe.ErpStore(f"http://127.0.0.1:{srv.server_port}", te.TOKEN, "Testpass1234!"); store.claim_supported = False
    rec = store.queue_records()[0]
    enc = pe.Encoder(store, "T", Path("/tmp/flowtest/logs_cp"), auto_confirm=True, profile_checkpoint=True)
    seen = {}
    orig = enc.wait_for
    def wf(page, done, key, title, html, buttons, poll=0.5):
        if key.startswith("profcp"):
            seen["shown"] = "CHECKPOINT: PROFILE" in html and "SAVE PROFILE" in str(buttons)
            seen["filled_before_cp"] = page.locator("#barangay").input_value() != ""
            return answer
        return orig(page, done, key, title, html, buttons, poll)
    enc.wait_for = wf
    from playwright.sync_api import sync_playwright
    with sync_playwright() as p:
        b = p.chromium.launch(); enc.process(tf.RoutedBrowser(b), rec); b.close()
    srv.shutdown()
    print(answer, seen, ta.CLICKS)
    for r in te.RESULTS: print("   ", r["stage"], "|", r["remarks"][:90])

run("save"); run("reject")

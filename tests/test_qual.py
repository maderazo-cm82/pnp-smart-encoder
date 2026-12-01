import sys, copy, threading
from http.server import HTTPServer
from pathlib import Path
sys.path.insert(0, str(__import__("pathlib").Path(__file__).resolve().parents[1])); sys.path.insert(0, str(__import__("pathlib").Path(__file__).resolve().parent))
import test_registered as tr, test_auto as ta, test_flow as tf, test_erp as te, pnp_encoder as pe
te.ITEM = copy.deepcopy(te.ITEM); te.ITEM["customerEmail"] = "old.client@primadz.com"
p = te.ITEM.get("pnpProfile", te.ITEM); p["qualifier"] = "Jr."; p["birthCertNo"] = ""
tf.CAPTURE.clear(); te.RESULTS.clear()
srv = HTTPServer(("127.0.0.1", 0), te.H); threading.Thread(target=srv.serve_forever, daemon=True).start()
store = pe.ErpStore(f"http://127.0.0.1:{srv.server_port}", te.TOKEN, "Testpass1234!"); store.claim_supported = False
rec = store.queue_records()[0]; print("ERP qualifier:", rec.get("Qualifier"))
enc = ta.auto_save_profile_pause(pe.Encoder(store, "T", Path("/tmp/flowtest/logs_q"), auto_confirm=True))
from playwright.sync_api import sync_playwright
with sync_playwright() as pw:
    b = pw.chromium.launch(); enc.process(tf.RoutedBrowser(b), rec); b.close()
srv.shutdown()
pr = tf.CAPTURE.get("profile", {}); print("register qualifier:", tf.CAPTURE.get("register", {}).get("qualifier")); print("site qualifier:", pr.get("qualifier"), "| brn:", repr(pr.get("brn")))
print([r["stage"] for r in te.RESULTS], [r["remarks"][:80] for r in te.RESULTS if r["stage"] == "ERROR"])

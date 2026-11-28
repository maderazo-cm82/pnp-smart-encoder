import sys, copy, threading
from http.server import HTTPServer
from pathlib import Path
sys.path.insert(0, str(__import__("pathlib").Path(__file__).resolve().parents[1])); sys.path.insert(0, str(__import__("pathlib").Path(__file__).resolve().parent))
import test_registered as tr, test_auto as ta, test_flow as tf, test_erp as te, pnp_encoder as pe
# lumang record sa site: Married, ibang cellphone, lumang height
tf.PROFILE = (tf.PROFILE.replace("<option value='2'>Married</option>", "<option value='2' selected>Married</option>")
              .replace('<input id=cellphone name=cellphone>', '<input id=cellphone name=cellphone value="09998887777">')
              .replace('id=height name=height', 'id=height name=height value="150"'))
te.ITEM = copy.deepcopy(te.ITEM); te.ITEM["customerEmail"] = "old.client@primadz.com"
def run(answer, prof_cp):
    tf.CAPTURE.clear(); te.RESULTS.clear(); ta.CLICKS.clear()
    srv = HTTPServer(("127.0.0.1", 0), te.H); threading.Thread(target=srv.serve_forever, daemon=True).start()
    store = pe.ErpStore(f"http://127.0.0.1:{srv.server_port}", te.TOKEN, "Testpass1234!"); store.claim_supported = False
    rec = store.queue_records()[0]
    enc = pe.Encoder(store, "T", Path("/tmp/flowtest/logs_d"), auto_confirm=True, profile_checkpoint=prof_cp)
    seen = {}; orig = enc.wait_for
    def wf(page, done, key, title, html, buttons, poll=0.5):
        if key.startswith("profcp"):
            seen["title"] = title; seen["table"] = "HINDI TUGMA" in html
            import re; seen["rows"] = re.findall(r"<td[^>]*><b>([^<]+)</b></td><td[^>]*>([^<]*)</td>", html)
            return answer
        return orig(page, done, key, title, html, buttons, poll)
    enc.wait_for = wf
    from playwright.sync_api import sync_playwright
    with sync_playwright() as p:
        b = p.chromium.launch(); enc.process(tf.RoutedBrowser(b), rec); b.close()
    srv.shutdown()
    print(answer, prof_cp, seen, "CLICKS:", ta.CLICKS, [r["stage"] for r in te.RESULTS])
run("save", False)
run("reject", False)

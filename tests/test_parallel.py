"""Sabay-sabay na encode: 2 nakapilang applicant -> 2 Chromium window na sabay bukas (hindi isa-isa),
bawat isa ay may sariling applicant (excludeIds), at parehong natatapos."""
import copy, json, sys, threading, time, tempfile
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1])); sys.path.insert(0, str(Path(__file__).resolve().parent))
import test_auto as ta, test_flow as tf, test_erp as te, pnp_encoder as pe

ITEMS = []
for i, email in enumerate(["first.par90@primadz.com", "second.par90@primadz.com"]):
    it = copy.deepcopy(te.ITEM); it["id"] = f"tx-par-{i}"; it["customerEmail"] = email
    ITEMS.append(it)
GIVEN, RESULTS, CLAIMS = set(), [], []
LOCK = threading.Lock()


class H(BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def _send(self, obj):
        b = json.dumps(obj).encode()
        self.send_response(200); self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(b))); self.end_headers(); self.wfile.write(b)

    def do_POST(self):
        body = json.loads(self.rfile.read(int(self.headers["Content-Length"])) or b"{}")
        if self.path.endswith("/claim"):
            with LOCK:
                CLAIMS.append(list(body.get("excludeIds") or []))
                item = next((it for it in ITEMS if it["id"] not in GIVEN and it["id"] not in (body.get("excludeIds") or [])), None)
                if item:
                    GIVEN.add(item["id"])
            return self._send({"success": True, "item": item})
        with LOCK:
            RESULTS.append(body)
        self._send({"success": True})


srv = HTTPServer(("127.0.0.1", 0), H); threading.Thread(target=srv.serve_forever, daemon=True).start()
# DONE (2026.12.5.23) checks Transaction History: the encoder 'saved' an appointment on the mock site
tf.CAPTURE["appointment"] = {"chosen": "Dec 31, 2099 8:00 AM to 12:00 PM"}
store = pe.ErpStore(f"http://127.0.0.1:{srv.server_port}", te.TOKEN, "Testpass1234!", runner_id="PC1")
queue = store.records()
assert store.claim_supported

open_panels, max_open = set(), [0]
def make_enc():
    enc = ta.auto_save_profile_pause(pe.Encoder(store, "T", Path(tempfile.mkdtemp()), auto_confirm=True, schedule_checkpoint=True))
    orig = enc.wait_for
    def wf(page, done, key, title, html, buttons, poll=0.5):
        if key.startswith("manual"):
            me = id(page)
            with LOCK:
                open_panels.add(me); max_open[0] = max(max_open[0], len(open_panels))
            end = time.time() + 25
            while time.time() < end and max_open[0] < 2:  # hintayin na sabay na bukas ang 2 window
                time.sleep(0.2)
            return "done"
        return orig(page, done, key, title, html, buttons, poll)
    enc.wait_for = wf
    return enc

pe.launch_browser = lambda wpw, slot=0: tf.RoutedBrowser(wpw.chromium.launch())
t0 = time.time()
pe.run_parallel(store, queue, set(), 3, 0, make_enc, "T")
srv.shutdown()
done = {r["id"] for r in RESULTS if r.get("stage") == "APPOINTMENT_SAVED"}
print("claims:", CLAIMS, "| max sabay na pause:", max_open[0], "| tapos:", sorted(done), f"| {time.time() - t0:.0f}s")
assert max_open[0] == 2, "dapat sabay na bukas ang 2 window"
assert done == {"tx-par-0", "tx-par-1"}, done
assert any("tx-par-0" in c for c in CLAIMS), "ang pangalawang claim ay hindi kumukuha ng bukas na"
print("PASS test_parallel")

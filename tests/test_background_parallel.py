"""Background slot sa run_parallel: kahit PUNO ang nakikitang window (max_parallel=1, naka-pause), tuloy ang
QR customer sa hiwalay na background window hanggang Profile Saved; hindi ito binibilang na busy."""
import copy, json, sys, threading, time, tempfile
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1])); sys.path.insert(0, str(Path(__file__).resolve().parent))
import test_registered as tr, test_auto as ta, test_flow as tf, test_erp as te, pnp_encoder as pe

NORMAL = copy.deepcopy(te.ITEM); NORMAL["id"] = "tx-normal"; NORMAL["customerEmail"] = "old.client@primadz.com"
QR = copy.deepcopy(te.ITEM); QR["id"] = "qr-1"; QR["customerEmail"] = "qr.background@primadz.com"; QR["stopAfter"] = "PROFILE_SAVED"
GIVEN, RESULTS, BG_CLAIMS = set(), [], []
LOCK = threading.Lock()


class H(BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def _send(self, obj):
        b = json.dumps(obj).encode()
        self.send_response(200); self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(b))); self.end_headers(); self.wfile.write(b)

    def do_GET(self):
        self._send({"success": True})

    def do_POST(self):
        body = json.loads(self.rfile.read(int(self.headers["Content-Length"])) or b"{}")
        if self.path.endswith("/claim"):
            with LOCK:
                want = QR if body.get("background") else NORMAL
                if body.get("background"):
                    BG_CLAIMS.append(time.time())
                item = None
                if want["id"] not in GIVEN and want["id"] not in (body.get("excludeIds") or []):
                    GIVEN.add(want["id"]); item = want
            return self._send({"success": True, "item": item})
        if self.path.endswith("/result"):
            with LOCK:
                RESULTS.append(body)
        self._send({"success": True})


srv = HTTPServer(("127.0.0.1", 0), H); threading.Thread(target=srv.serve_forever, daemon=True).start()
store = pe.ErpStore(f"http://127.0.0.1:{srv.server_port}", te.TOKEN, "Testpass1234!", runner_id="PC1")
queue = store.records()
assert store.claim_supported and queue and queue[0].data["_erp_id"] == "tx-normal"

seen = {}
def make_enc():
    enc = ta.auto_save_profile_pause(pe.Encoder(store, "T", Path(tempfile.mkdtemp()), auto_confirm=True, schedule_checkpoint=True))
    orig = enc.wait_for
    def wf(page, done, key, title, html, buttons, poll=0.5):
        if key.startswith("manual"):
            # Ang nakikitang window ay naka-pause; hintayin na matapos ang background (QR) window
            end = time.time() + 60
            while time.time() < end and not any(r["id"] == "qr-1" and r["stage"] == "PROFILE_SAVED" for r in RESULTS):
                time.sleep(0.3)
            seen["bg_done_while_visible_busy"] = any(r["id"] == "qr-1" and r["stage"] == "PROFILE_SAVED" for r in RESULTS)
            seen["busy_while_bg"] = pe.RUN_STATE["busy"]
            return "done"
        return orig(page, done, key, title, html, buttons, poll)
    enc.wait_for = wf
    return enc

launches = []
def fake_launch(wpw, slot=0, background=False):
    launches.append((slot, background))
    return tf.RoutedBrowser(wpw.chromium.launch())
pe.launch_browser = fake_launch
pe.run_parallel(store, queue, set(), 1, 0, make_enc, "T", background_slots=1)
srv.shutdown()
qr = [r["stage"] for r in RESULTS if r["id"] == "qr-1"]
normal = [r["stage"] for r in RESULTS if r["id"] == "tx-normal"]
print("launches:", launches, "| qr:", qr, "| normal:", normal, "| seen:", seen)
assert (pe.BACKGROUND_SLOT_BASE, True) in launches, "walang background window"
assert seen.get("bg_done_while_visible_busy"), "hindi natapos ang QR habang busy ang nakikitang window"
assert seen.get("busy_while_bg") == 1, "ang background window ay hindi dapat bilang na busy"
assert qr[-1] == "PROFILE_SAVED" and "APPOINTMENT_SAVED" not in qr, qr
assert normal[-1] == "APPOINTMENT_SAVED", normal
print("PASS test_background_parallel")

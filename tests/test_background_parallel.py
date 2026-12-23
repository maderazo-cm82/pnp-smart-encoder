"""Background slot sa run_parallel: kahit PUNO ang nakikitang window (max_parallel=1, naka-pause), tuloy ang
mga QR customer sa hiwalay na background window hanggang Profile Saved; hindi binibilang na busy.
2026.12.5.18: 3 sabay; ang ika-4 ay kinukuha lang kapag may natapos; walang customer na nadodoble."""
import copy, json, sys, threading, time, tempfile
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1])); sys.path.insert(0, str(Path(__file__).resolve().parent))
import test_registered as tr, test_auto as ta, test_flow as tf, test_erp as te, pnp_encoder as pe

NORMAL = copy.deepcopy(te.ITEM); NORMAL["id"] = "tx-normal"; NORMAL["customerEmail"] = "old.client@primadz.com"
QRS = []
for i in range(1, 5):
    q = copy.deepcopy(te.ITEM); q["id"] = f"qr-{i}"; q["customerEmail"] = f"qr.background{i}@primadz.com"
    q["stopAfter"] = "PROFILE_SAVED"; QRS.append(q)
QR_IDS = [q["id"] for q in QRS]
GIVEN, RESULTS, BG_CLAIMS = set(), [], []
LOCK = threading.Lock()
REGISTERED = []


class Capture(dict):
    """Ang mock site ay huling nag-register lang ang natatandaan; dito, lahat (sabay-sabay ang mga account)."""
    def __setitem__(self, k, v):
        if k == "register":
            REGISTERED.append(v.get("email"))
        super().__setitem__(k, v)


tf.CAPTURE = Capture()
_site = tf.handler
def site(route, request):
    if "/isreg?" in request.url and request.url.split("e=")[1].replace("%40", "@") in REGISTERED:
        return route.fulfill(status=200, body="yes")
    return _site(route, request)
tf.handler = site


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
                # Gaya ng totoong ERP: ang naka-lock sa PC na ito ay puwedeng ibigay ulit sa parehong PC
                # hangga't hindi tapos, maliban kung nasa excludeIds.
                item = None
                if body.get("background"):
                    done = {r["id"] for r in RESULTS if r["stage"] in ("PROFILE_SAVED", "ERROR")}
                    skip = done | set(body.get("excludeIds") or [])
                    item = next((q for q in QRS if q["id"] not in skip), None)
                    if item:
                        BG_CLAIMS.append(item["id"])
                elif NORMAL["id"] not in GIVEN:
                    GIVEN.add(NORMAL["id"]); item = NORMAL
            return self._send({"success": True, "item": item})
        if self.path.endswith("/result"):
            with LOCK:
                RESULTS.append(body)
        self._send({"success": True})


srv = HTTPServer(("127.0.0.1", 0), H); threading.Thread(target=srv.serve_forever, daemon=True).start()
# DONE (2026.12.5.23) checks Transaction History: the encoder 'saved' an appointment on the mock site
tf.CAPTURE["appointment"] = {"chosen": "Dec 31, 2099 8:00 AM to 12:00 PM"}
store = pe.ErpStore(f"http://127.0.0.1:{srv.server_port}", te.TOKEN, "Testpass1234!", runner_id="PC1")
queue = store.records()
assert store.claim_supported and queue and queue[0].data["_erp_id"] == "tx-normal"

seen = {}
def qr_done():
    return {r["id"] for r in RESULTS if r["stage"] == "PROFILE_SAVED"} >= set(QR_IDS)

def make_enc():
    enc = ta.auto_save_profile_pause(pe.Encoder(store, "T", Path(tempfile.mkdtemp()), auto_confirm=True, schedule_checkpoint=True))
    orig = enc.wait_for
    def wf(page, done, key, title, html, buttons, poll=0.5):
        if key.startswith("manual"):
            # Ang nakikitang window ay naka-pause; hintayin na matapos ang background (QR) window
            end = time.time() + 75
            while time.time() < end and not qr_done():
                time.sleep(0.3)
            seen["bg_done_while_visible_busy"] = qr_done()
            seen["busy_while_bg"] = pe.RUN_STATE["busy"]
            return "done"
        return orig(page, done, key, title, html, buttons, poll)
    enc.wait_for = wf
    return enc

launches, open_bg, peak = [], set(), [0]
real_process = pe.Encoder.process
def process(self, browser, rec):
    """Binibilang ang sabay na background; ang unang 3 ay naghihintayan para sigurado ang pagsasabay."""
    if not self.background:
        return real_process(self, browser, rec)
    rid = rec.data["_erp_id"]
    with LOCK:
        assert rid not in open_bg, f"dalawang window para kay {rid}"
        open_bg.add(rid); peak[0] = max(peak[0], len(open_bg))
    try:
        end = time.time() + 30
        while peak[0] < 3 and time.time() < end:
            time.sleep(0.1)
        real_process(self, browser, rec)
    finally:
        with LOCK:
            open_bg.discard(rid)
pe.Encoder.process = process

def fake_launch(wpw, slot=0, background=False):
    launches.append((slot, background))
    return tf.RoutedBrowser(wpw.chromium.launch())
pe.launch_browser = fake_launch
pe.BACKGROUND_POLL_SECONDS = 1
pe.run_parallel(store, queue, set(), 1, 0, make_enc, "T", background_slots=pe.background_slots_from({}))
srv.shutdown()
normal = [r["stage"] for r in RESULTS if r["id"] == "tx-normal"]
print("launches:", launches, "| claims:", BG_CLAIMS, "| peak:", peak[0], "| normal:", normal, "| seen:", seen)
bg_slots = [s for s, bg in launches if bg]
assert set(bg_slots) == {pe.BACKGROUND_SLOT_BASE + i for i in range(3)}, "dapat eksaktong 3 background slot"
assert peak[0] == 3, f"dapat 3 ang sabay, {peak[0]} ang nakita"
assert BG_CLAIMS == QR_IDS, f"bawat customer ay isang beses lang kinukuha: {BG_CLAIMS}"
assert seen.get("bg_done_while_visible_busy"), "hindi natapos ang mga QR habang busy ang nakikitang window"
assert seen.get("busy_while_bg") == 1, "ang background window ay hindi dapat bilang na busy"
assert sorted(REGISTERED) == [q["customerEmail"] for q in QRS], REGISTERED
for rid in QR_IDS:
    qr = [r for r in RESULTS if r["id"] == rid]
    assert qr[-1]["stage"] == "PROFILE_SAVED" and all(r["stage"] != "APPOINTMENT_SAVED" for r in qr), (rid, qr)
assert normal[-1] == "APPOINTMENT_SAVED", normal

# Config: default 3; ang lumang background_slots=1 mula sa setup ay hindi na sinusunod; 0 = off
for cfg, want in (({}, 3), ({"background_slots": 1}, 3), ({"background_slots": 0}, 0), ({"background_parallel": 0}, 0),
                  ({"background_parallel": 1}, 1), ({"background_parallel": 2, "background_slots": 0}, 2),
                  ({"background_parallel": 99}, 5), ({"background_parallel": "x"}, 3)):
    assert pe.background_slots_from(cfg) == want, (cfg, pe.background_slots_from(cfg))
print("PASS test_background_parallel")

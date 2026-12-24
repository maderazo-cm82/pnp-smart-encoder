"""STOP sa isang window: ang client na iyon lang ang hihinto (Error sa ERP). Tuloy ang kasabay niya, at kinukuha pa rin
ang susunod na nakapila. Pagsara ng window pagkatapos ng appointment: hindi ibinabalik sa Error."""
import copy, json, sys, threading, time, tempfile
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1])); sys.path.insert(0, str(Path(__file__).resolve().parent))
import test_auto as ta, test_flow as tf, test_erp as te, pnp_encoder as pe

ITEMS = []
for i, email in enumerate(["stop.par90@primadz.com", "second.par90@primadz.com", "close.par90@primadz.com"]):
    it = copy.deepcopy(te.ITEM); it["id"] = f"tx-{i}"; it["customerEmail"] = email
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
                    GIVEN.add(item["id"])  # gaya ng lock ng ERP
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


stopped = threading.Event()


def make_enc():
    enc = ta.auto_save_profile_pause(pe.Encoder(store, "T", Path(tempfile.mkdtemp()), auto_confirm=True,
                                                schedule_checkpoint=True, payment_checkpoint=True))
    orig, take = enc.wait_for, enc.take_action

    def wf(page, done, key, title, html, buttons, poll=0.5):
        who = enc.client_email
        if key.startswith("manual"):
            if who.startswith("stop."):  # totoong pindot ng STOP sa panel
                enc.take_action = lambda pg: "stop"
                try:
                    return orig(page, done, key, title, html, buttons, poll)
                finally:
                    stopped.set()
            assert stopped.wait(60), "hindi umabot sa STOP"
            time.sleep(1)
            return "done"
        return orig(page, done, key, title, html, buttons, poll)
    enc.wait_for = wf
    process = enc.process

    def pr(b, rec):
        enc.client_email = rec.get("Email")
        return process(b, rec)
    enc.process = pr
    return enc


pe.launch_browser = lambda wpw, slot=0: tf.RoutedBrowser(wpw.chromium.launch())
pe.run_parallel(store, queue, set(), 2, 0, make_enc, "T")
stages = {}
for r in RESULTS:
    if r.get("stage"):
        stages.setdefault(r["id"], []).append((r["stage"], r.get("remarks") or ""))
print({k: [x[0] for x in v] for k, v in stages.items()})
assert stages["tx-0"][-1][0] == "ERROR" and "Stopped by T. Press Encode" in stages["tx-0"][-1][1], stages["tx-0"]
assert [x for x in stages["tx-1"] if x[0] == "APPOINTMENT_SAVED"], "tuloy ang kasabay"
assert [x for x in stages["tx-2"] if x[0] == "APPOINTMENT_SAVED"], "tuloy ang susunod sa pila"
assert not pe.STOP_EVENT.is_set(), "hindi huminto ang buong program"
print("PASS STOP: isang client lang")

RESULTS.clear()
enc = pe.Encoder(store, "T", Path(tempfile.mkdtemp()))
rec = pe.Record(1, {"_erp_id": "tx-9", "Status": "Appointment Saved", "Email": "x@primadz.com"})
enc.stopped(rec, "Profile Saved", pe.StopAll("Isinara ang browser"))
assert rec.status == "Appointment Saved" and "before payment" in rec.get("Remarks / Error"), rec.data
srv.shutdown()
print("PASS test_stop_one")

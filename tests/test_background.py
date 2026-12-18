"""QR auto-encode (background slot, 2026.12.5.15):
1) bagong customer: gagawa ng account at magse-SAVE PROFILE nang walang pause, hihinto sa Profile Saved (walang appointment)
2) may account na sa PNP: ERROR "Needs staff", hindi naghihintay ng tao
3) CAPTCHA sa background: ERROR "Needs staff", hindi naghihintay
4) luma ang ERP (walang stopAfter sa sagot): ibinabalik ang applicant at naka-off ang background slot"""
import copy, json, sys, threading
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1])); sys.path.insert(0, str(Path(__file__).resolve().parent))
import test_registered as tr, test_auto as ta, test_flow as tf, test_erp as te, pnp_encoder as pe

LOGS = Path("/tmp/flowtest/logs_bg")
LOGS.parent.mkdir(parents=True, exist_ok=True)
FAILS = []


def check(name, ok, detail=""):
    print(("PASS " if ok else "FAIL ") + name + (f"  ({detail})" if detail and not ok else ""))
    if not ok:
        FAILS.append(name)


def run_bg(email, captcha=False):
    tf.CAPTURE.clear(); ta.CLICKS.clear(); te.RESULTS.clear()
    te.ITEM = copy.deepcopy(te.ITEM); te.ITEM["customerEmail"] = email
    srv = HTTPServer(("127.0.0.1", 0), te.H); threading.Thread(target=srv.serve_forever, daemon=True).start()
    store = pe.ErpStore(f"http://127.0.0.1:{srv.server_port}", te.TOKEN, "Testpass1234!"); store.claim_supported = False
    rec = store.queue_records()[0]
    enc = pe.Encoder(store, "BG", LOGS, auto_confirm=False, profile_checkpoint=True, keep_open_on_error=True)
    enc.make_background()
    waits = []
    orig = enc.wait_for

    def wf(page, done, key, title, html, buttons, poll=0.5):
        waits.append(key)
        return orig(page, done, key, title, html, buttons, poll)
    enc.wait_for = wf
    saved_alert = pe.CAPTCHA_ALERT
    if captcha:
        pe.CAPTCHA_ALERT = True
        import captcha_watch
        orig_check = captcha_watch.check
        captcha_watch.check = lambda page, mark=False: {"needs": True, "kind": "recaptcha"}
    try:
        from playwright.sync_api import sync_playwright
        with sync_playwright() as p:
            b = p.chromium.launch(); enc.process(tf.RoutedBrowser(b), rec); b.close()
    finally:
        pe.CAPTCHA_ALERT = saved_alert
        if captcha:
            captcha_watch.check = orig_check
        srv.shutdown()
    return [r["stage"] for r in te.RESULTS], [r.get("remarks") or "" for r in te.RESULTS], list(ta.CLICKS), waits


# 1) bagong customer
stages, remarks, clicks, waits = run_bg("new.qr.customer@primadz.com")
print("   ", stages, clicks)
check("new customer: ends at PROFILE_SAVED", stages[-1:] == ["PROFILE_SAVED"], stages)
check("new customer: account created first", "ACCOUNT_CREATED" in stages, stages)
check("new customer: no appointment", "APPOINTMENT_SAVED" not in stages and "finish" not in clicks, clicks)
check("new customer: SAVE PROFILE clicked by program", "saveprofile" in clicks, clicks)
check("new customer: no profile checkpoint wait", not any(k.startswith("profcp") for k in waits), waits)

# 2) may account na
stages, remarks, clicks, waits = run_bg("old.client@primadz.com")
print("   ", stages, remarks)
check("existing account: ERROR", stages[-1:] == ["ERROR"], stages)
check("existing account: Needs staff remark", "Needs staff" in (remarks[-1] if remarks else ""), remarks)
check("existing account: profile not saved", "saveprofile" not in clicks, clicks)

# 3) CAPTCHA
stages, remarks, clicks, waits = run_bg("captcha.qr@primadz.com", captcha=True)
print("   ", stages, remarks)
check("captcha: ERROR Needs staff", stages[-1:] == ["ERROR"] and "CAPTCHA" in (remarks[-1] if remarks else ""), remarks)


# 4) background_record: bago at lumang ERP
class Erp(BaseHTTPRequestHandler):
    stop_after = "PROFILE_SAVED"
    bodies, released = [], []

    def log_message(self, *a):
        pass

    def do_POST(self):
        body = json.loads(self.rfile.read(int(self.headers["Content-Length"])) or b"{}")
        if self.path.endswith("/release"):
            Erp.released.append(body.get("id"))
            out = {"success": True}
        else:
            Erp.bodies.append(body)
            item = copy.deepcopy(te.ITEM); item["id"] = "qr-1"
            if Erp.stop_after:
                item["stopAfter"] = Erp.stop_after
            out = {"success": True, "item": item}
        b = json.dumps(out).encode()
        self.send_response(200); self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(b))); self.end_headers(); self.wfile.write(b)


srv = HTTPServer(("127.0.0.1", 0), Erp); threading.Thread(target=srv.serve_forever, daemon=True).start()
store = pe.ErpStore(f"http://127.0.0.1:{srv.server_port}", te.TOKEN, "Testpass1234!", branch="SAN_PABLO")
store.claim_supported = True
rec = store.background_record(exclude=["open-1"])
check("background claim sends background:true", Erp.bodies[-1].get("background") is True, Erp.bodies[-1])
check("background claim sends excludeIds", Erp.bodies[-1].get("excludeIds") == ["open-1"], Erp.bodies[-1])
check("background claim returns the QR record", rec is not None and rec.data.get("_stop_after") == "PROFILE_SAVED")
Erp.stop_after = ""
store2 = pe.ErpStore(f"http://127.0.0.1:{srv.server_port}", te.TOKEN, "Testpass1234!", branch="SAN_PABLO")
store2.claim_supported = True
rec2 = store2.background_record()
check("old ERP: record released", rec2 is None and Erp.released == ["qr-1"], Erp.released)
check("old ERP: background slot turned off", store2.background_supported is False)
n = len(Erp.bodies)
check("old ERP: no more background claims", store2.background_record() is None and len(Erp.bodies) == n)
srv.shutdown()

print("ALL PASS" if not FAILS else f"{len(FAILS)} FAILED: {FAILS}")
sys.exit(1 if FAILS else 0)

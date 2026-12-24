"""Customer QR (2026.12.5.24, Ian 2026-12-24): kusang nagsisimula, pero HUMIHINTO bago ang SAVE PROFILE para masuri ng
encoder, at hindi nagsasara pagka-save: hihinto ulit sa pagpili ng schedule. Naka-minimize hanggang buksan ng encoder.
1) bagong customer  2) may account na at ibang tao ang nasa account  3) STOP sa pause: walang na-save"""
import copy, sys, tempfile, threading
from http.server import HTTPServer
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1])); sys.path.insert(0, str(Path(__file__).resolve().parent))
import test_registered as tr, test_auto as ta, test_flow as tf, test_erp as te, pnp_encoder as pe  # noqa
from playwright.sync_api import sync_playwright

FAILS = []


def check(name, ok, detail=""):
    print(("PASS " if ok else "FAIL ") + name + (f"  ({detail})" if detail and not ok else ""))
    if not ok:
        FAILS.append(name)


def run(email, answer="save"):
    tf.CAPTURE.clear(); ta.CLICKS.clear(); te.RESULTS.clear()
    te.ITEM = copy.deepcopy(te.ITEM)
    te.ITEM.update(customerEmail=email, stopAfter="PROFILE_SAVED", staffCheck=True)
    srv = HTTPServer(("127.0.0.1", 0), te.H); threading.Thread(target=srv.serve_forever, daemon=True).start()
    store = pe.ErpStore(f"http://127.0.0.1:{srv.server_port}", te.TOKEN, "Testpass1234!"); store.claim_supported = False
    # Kahit naka-off ang mga checkpoint sa config ng PC, laging may pause ang QR
    enc = pe.Encoder(store, "T", Path(tempfile.mkdtemp()), auto_confirm=False, profile_checkpoint=False,
                     schedule_checkpoint=False, keep_open_on_error=False).make_qr()
    pauses, minimized = [], []
    orig, orig_min = enc.wait_for, pe.minimize_window

    def wf(page, done, key, title, html, buttons, poll=0.5):
        if key.startswith("profcp"):
            pauses.append(("profile", "saveprofile" in ta.CLICKS, html))
            if answer == "stop":
                raise pe.StopAll("Pinindot ang STOP")
            return answer
        return orig(page, done, key, title, html, buttons, poll)
    enc.wait_for = wf
    enc.encoder_handles_rest = lambda page, rec: pauses.append(("schedule", page.is_closed(), page.url))
    pe.minimize_window = lambda page: minimized.append(1) or True
    rec = store.queue_records()[0]
    try:
        with sync_playwright() as p:
            b = p.chromium.launch()
            try:
                enc.process(tf.RoutedBrowser(b), rec)
            except pe.StopAll:
                pass
            b.close()
    finally:
        pe.minimize_window = orig_min
        srv.shutdown()
    return pauses, list(te.RESULTS), list(ta.CLICKS), minimized


pauses, results, clicks, minimized = run("new.qr.check@primadz.com")
stages = [r["stage"] for r in results]
check("new: starts minimized", minimized == [1], minimized)
check("new: pauses BEFORE Save Profile", pauses and pauses[0][:2] == ("profile", False), pauses[:1])
check("new: then stays open and pauses at the schedule",
      len(pauses) == 2 and pauses[1][0] == "schedule" and pauses[1][1] is False and "/appointment" in pauses[1][2], pauses[1:])
check("new: profile saved after the encoder pressed it", "saveprofile" in clicks and stages[-1] == "PROFILE_SAVED", stages)
check("new: tells the ERP that staff checked it", all(r.get("staffChecked") is True for r in results), results)

pauses, results, clicks, _ = run("old.client@primadz.com")
check("existing account that cannot be matched: pause with a warning, not an error",
      pauses[0][0] == "profile" and "CHECK THE NAME AND BIRTH DATE" in pauses[0][2], [r["stage"] for r in results])

pauses, results, clicks, _ = run("stop.qr@primadz.com", answer="stop")
check("STOP at the pause: nothing saved, no schedule", "saveprofile" not in clicks and len(pauses) == 1, (clicks, len(pauses)))
check("STOP at the pause: Error in the ERP", results[-1]["stage"] == "ERROR", results[-1]["stage"])

print("ALL PASS" if not FAILS else f"FAILED: {FAILS}")
sys.exit(1 if FAILS else 0)

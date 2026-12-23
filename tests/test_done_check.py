"""2026.12.5.23: DONE sa "Ikaw na: schedule -> payment" ay tumitingin muna sa Transaction History.
Walang appointment -> HINDI itinatala sa ERP (hindi magiging QR Ready), may pulang mensahe, at naghihintay ulit.
May appointment na -> Appointment Saved, kasama ang Reference # at petsa."""
import copy, sys, threading
from http.server import HTTPServer
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1])); sys.path.insert(0, str(Path(__file__).resolve().parent))
import test_registered as tr, test_auto as ta, test_flow as tf, test_erp as te, pnp_encoder as pe

tf.CAPTURE.clear(); ta.CLICKS.clear(); te.RESULTS.clear()
te.ITEM = copy.deepcopy(te.ITEM); te.ITEM["customerEmail"] = "old.client@primadz.com"
srv = HTTPServer(("127.0.0.1", 0), te.H); threading.Thread(target=srv.serve_forever, daemon=True).start()
store = pe.ErpStore(f"http://127.0.0.1:{srv.server_port}", te.TOKEN, "Testpass1234!"); store.claim_supported = False
rec = store.queue_records()[0]
Path("/tmp/flowtest").mkdir(exist_ok=True)
enc = ta.auto_save_profile_pause(pe.Encoder(store, "T", Path("/tmp/flowtest/logs_done"), auto_confirm=True,
                                            schedule_checkpoint=True))
seen = []
orig = enc.wait_for


def wf(page, done, key, title, html, buttons, poll=0.5):
    if key.startswith("manual"):
        seen.append((key, "No appointment found" in html, [r["stage"] for r in te.RESULTS]))
        if len(seen) == 2:  # pagkatapos ng unang DONE: "nag-save" na ng appointment ang encoder sa site
            tf.CAPTURE["appointment"] = {"chosen": "Dec 31, 2099 8:00 AM to 12:00 PM"}
        return "done"
    return orig(page, done, key, title, html, buttons, poll)


enc.wait_for = wf
from playwright.sync_api import sync_playwright
with sync_playwright() as p:
    b = p.chromium.launch(); enc.process(tf.RoutedBrowser(b), rec); b.close()
srv.shutdown()
stages = [r["stage"] for r in te.RESULTS]
last = te.RESULTS[-1]
print("seen:", seen, "| stages:", stages, "| ref:", last.get("referenceNumber"), last.get("appointment"))
assert len(seen) == 2, seen
assert seen[0][1] is False and seen[1][1] is True, "red message only after a DONE with no appointment"
assert "APPOINTMENT_SAVED" not in seen[1][2], "first DONE (no appointment) must not mark it done"
assert stages[-1] == "APPOINTMENT_SAVED", stages
assert last.get("referenceNumber") == "20261126TESTREF01" and "Dec 31, 2099" in (last.get("appointment") or ""), last
print("PASS test_done_check")

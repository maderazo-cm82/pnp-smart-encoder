"""May record na sa pnpclearance.ph: in-update ang profile, LAGING may pause (I-SAVE) kahit naka-off ang
profile_checkpoint, tapos tuloy-tuloy hanggang sa pagpili ng schedule. Bagong applicant: walang pause sa profile."""
import sys, copy, threading
from http.server import HTTPServer
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1])); sys.path.insert(0, str(Path(__file__).resolve().parent))
import test_registered as tr, test_auto as ta, test_flow as tf, test_erp as te, pnp_encoder as pe


def run(email):
    te.ITEM = copy.deepcopy(te.ITEM); te.ITEM["customerEmail"] = email
    tf.CAPTURE.clear(); te.RESULTS.clear(); ta.CLICKS.clear()
    srv = HTTPServer(("127.0.0.1", 0), te.H); threading.Thread(target=srv.serve_forever, daemon=True).start()
    # DONE (2026.12.5.23) checks Transaction History: the encoder 'saved' an appointment on the mock site
    tf.CAPTURE["appointment"] = {"chosen": "Dec 31, 2099 8:00 AM to 12:00 PM"}
    store = pe.ErpStore(f"http://127.0.0.1:{srv.server_port}", te.TOKEN, "Testpass1234!"); store.claim_supported = False
    rec = store.queue_records()[0]
    enc = pe.Encoder(store, "T", Path(__import__("tempfile").mkdtemp()), auto_confirm=True,
                     profile_checkpoint=False, schedule_checkpoint=True)
    panels = []
    orig = enc.wait_for

    def wf(page, done, key, title, html, buttons, poll=0.5):
        panels.append((key, title))
        if key.startswith("profcp"):
            return "save"
        if key.startswith("manual"):
            return "done"  # encoder: pumili ng schedule at nagbayad, TAPOS NA
        return orig(page, done, key, title, html, buttons, poll)
    enc.wait_for = wf
    from playwright.sync_api import sync_playwright
    with sync_playwright() as p:
        b = p.chromium.launch(); enc.process(tf.RoutedBrowser(b), rec); b.close()
    srv.shutdown()
    stages = [r["stage"] for r in te.RESULTS]
    print(email, panels, stages)
    return panels, stages


if __name__ == "__main__":
    panels, stages = run("old.client@primadz.com")
    keys = [k for k, _ in panels]
    assert any(k.startswith("profcp") for k in keys), "may record na: dapat may pause bago i-save"
    assert any("May record na" in t for _, t in panels)
    assert keys.index(next(k for k in keys if k.startswith("profcp"))) < keys.index(next(k for k in keys if k.startswith("manual"))), \
        "pagkatapos ng I-SAVE, tuloy hanggang sa schedule (pause ng encoder)"
    assert stages[-1] == "APPOINTMENT_SAVED", stages
    panels, stages = run("new.client@primadz.com")
    assert not any(k.startswith("profcp") for k, _ in panels), "bagong applicant: walang pause sa profile (naka-off)"
    assert stages[-1] == "APPOINTMENT_SAVED", stages
    print("PASS test_record_pause")

"""Alternate email (buo ang birth year) ang inuuna: kapag may account doon, iyon ang ginagamit;
kapag wala, ang regular na email (registered man o bagong account)."""
import copy, sys, threading, tempfile
from datetime import date
from http.server import HTTPServer
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1])); sys.path.insert(0, str(Path(__file__).resolve().parent))
import test_auto as ta
import test_flow as tf
import test_erp as te
import test_registered as tr
import pnp_encoder as pe

REG = set()
_h = tf.handler
def handler(route, request):
    if "/isreg?" in request.url:
        e = request.url.split("e=")[1].replace("%40", "@")
        return route.fulfill(status=200, body="yes" if (e in REG or tf.CAPTURE.get("register", {}).get("email") == e) else "no")
    return _h(route, request)
tf.handler = handler


def run(email, registered):
    REG.clear(); REG.update(registered)
    tf.CAPTURE.clear(); ta.CLICKS.clear(); te.RESULTS.clear()
    te.ITEM = copy.deepcopy(te.ITEM); te.ITEM["customerEmail"] = email
    srv = HTTPServer(("127.0.0.1", 0), te.H); threading.Thread(target=srv.serve_forever, daemon=True).start()
    store = pe.ErpStore(f"http://127.0.0.1:{srv.server_port}", te.TOKEN, "Testpass1234!"); store.claim_supported = False
    rec = store.queue_records()[0]
    enc = ta.auto_save_profile_pause(pe.Encoder(store, "T", Path(tempfile.mkdtemp()), auto_confirm=True))
    from playwright.sync_api import sync_playwright
    with sync_playwright() as p:
        b = p.chromium.launch(); enc.process(tf.RoutedBrowser(b), rec); b.close()
    srv.shutdown()
    reg = tf.CAPTURE.get("register", {}).get("email")
    print(email, registered, "-> used", rec.get("Email"), "| registered new:", reg, "|", [r["stage"] for r in te.RESULTS], te.RESULTS[0]["remarks"][:80])
    return rec.get("Email"), reg, te.RESULTS


if __name__ == "__main__":
    bd = pe.Record(1, pe.profile_to_row(te.ITEM, "x")).birthdate
    regular = f"santos.mr{bd.year % 100:02d}@primadz.com"
    alt = pe.alt_email_for(regular, bd)
    assert alt == f"santos.mr{bd.year}@primadz.com", alt
    used, reg, res = run(regular, {alt, regular})          # may account sa alternate: iyon ang gamit
    assert used == alt and reg is None and "alternate email" in res[0]["remarks"]
    used, reg, res = run(regular, {regular})               # wala sa alternate: regular (update)
    assert used == regular and reg is None
    used, reg, res = run(regular, set())                   # wala pareho: bagong account sa regular
    assert used == regular and reg == regular
    assert res[-1]["stage"] == "APPOINTMENT_SAVED"
    print("PASS test_alt_email")

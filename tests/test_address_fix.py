"""Hindi mapili ng program ang barangay: hindi na Error. Hihinto (pause), ang encoder ang pipili sa site,
tapos itatama ng program ang ERP gamit ang napili, at tuloy hanggang sa appointment."""
import copy, sys, threading, tempfile
from http.server import HTTPServer
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1])); sys.path.insert(0, str(Path(__file__).resolve().parent))
import test_auto as ta, test_flow as tf, test_erp as te, pnp_encoder as pe

te.ITEM = copy.deepcopy(te.ITEM)
te.ITEM["customerEmail"] = "fix.addr@primadz.com"
te.ITEM["pnpProfile"]["barangay"] = "WALANG GANITONG BARANGAY"
tf.CAPTURE.clear(); te.RESULTS.clear(); ta.CLICKS.clear()
srv = HTTPServer(("127.0.0.1", 0), te.H); threading.Thread(target=srv.serve_forever, daemon=True).start()
store = pe.ErpStore(f"http://127.0.0.1:{srv.server_port}", te.TOKEN, "Testpass1234!"); store.claim_supported = False
rec = store.queue_records()[0]
enc = pe.Encoder(store, "T", Path(tempfile.mkdtemp()), auto_confirm=True)
seen = {}
orig = enc.wait_for
def wf(page, done, key, title, html, buttons, poll=0.5):
    if key.startswith("profcp"):
        seen["title"] = title
        seen["shown"] = "IKAW ang pumili" in html
        page.select_option("#barangay", index=1)  # ang encoder ang pumili ng tamang barangay sa site
        seen["picked"] = page.evaluate("() => barangay.selectedOptions[0].text")
        return "save"
    if key.startswith("manual"):
        return "done"
    return orig(page, done, key, title, html, buttons, poll)
enc.wait_for = wf
from playwright.sync_api import sync_playwright
with sync_playwright() as p:
    b = p.chromium.launch(); enc.process(tf.RoutedBrowser(b), rec); b.close()
srv.shutdown()
fixes = [r for r in te.RESULTS if "profile" in r]
stages = [r.get("stage") for r in te.RESULTS if "stage" in r]
print(seen, fixes, stages)
assert seen.get("shown") and seen["title"].startswith("Piliin sa site"), seen
assert fixes and fixes[0]["profile"]["barangay"] == seen["picked"], fixes
assert stages[-1] == "APPOINTMENT_SAVED", stages
print("PASS test_address_fix")

"""RE-ENCODE (new account): mali ang lumang account at walang alternate account. Sa pause ng profile,
ilalagay ng encoder ang alternate email at pipindutin ang RE-ENCODE: gagawa ng bagong account gamit ang
parehong details, ise-save ang email sa ERP, at tuloy hanggang sa schedule."""
import copy, sys, threading, tempfile
from http.server import HTTPServer
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1])); sys.path.insert(0, str(Path(__file__).resolve().parent))
import test_auto as ta, test_flow as tf, test_erp as te, test_registered as tr, pnp_encoder as pe

te.ITEM = copy.deepcopy(te.ITEM); te.ITEM["customerEmail"] = "old.client@primadz.com"  # registered sa mock
tf.CAPTURE.clear(); te.RESULTS.clear(); ta.CLICKS.clear()
srv = HTTPServer(("127.0.0.1", 0), te.H); threading.Thread(target=srv.serve_forever, daemon=True).start()
# DONE (2026.12.5.23) checks Transaction History: the encoder 'saved' an appointment on the mock site
tf.CAPTURE["appointment"] = {"chosen": "Dec 31, 2099 8:00 AM to 12:00 PM"}
store = pe.ErpStore(f"http://127.0.0.1:{srv.server_port}", te.TOKEN, "Testpass1234!"); store.claim_supported = False
rec = store.queue_records()[0]
enc = pe.Encoder(store, "T", Path(tempfile.mkdtemp()), auto_confirm=True, schedule_checkpoint=True)
seen = {"pauses": []}
orig = enc.wait_for
def wf(page, done, key, title, html, buttons, poll=0.5):
    if key.startswith("profcp"):
        seen["pauses"].append((key, [b["label"] for b in buttons]))
        if len(seen["pauses"]) == 1:
            seen["has_input"] = 'id="pnp-alt-email"' in html
            page.evaluate(pe.PANEL_JS, {"key": key, "title": title, "html": html, "buttons": buttons})
            page.fill("#pnp-alt-email", "old.client.new1990@primadz.com")
            return "reencode"
        return "save"
    if key.startswith("manual"):
        return "done"
    return orig(page, done, key, title, html, buttons, poll)
enc.wait_for = wf
from playwright.sync_api import sync_playwright
with sync_playwright() as p:
    b = p.chromium.launch(); enc.process(tf.RoutedBrowser(b), rec); b.close()
srv.shutdown()
email_saves = [r for r in te.RESULTS if (r.get("profile") or {}).get("email")]
registered = tf.CAPTURE.get("register", {}).get("email")
stages = [r.get("stage") for r in te.RESULTS if r.get("stage")]
print(seen, "| registered:", registered, "| ERP email:", email_saves, "|", stages)
assert seen["has_input"] and "RE-ENCODE (new account)" in seen["pauses"][0][1]
assert registered == "old.client.new1990@primadz.com", "bagong account gamit ang alternate email"
assert email_saves and email_saves[0]["profile"]["email"] == "old.client.new1990@primadz.com", "na-save sa ERP"
# bagong account na: walang pause na may RE-ENCODE ulit (may pause lang kung naka-on ang profile_checkpoint)
assert all("RE-ENCODE (new account)" not in labels for _, labels in seen["pauses"][1:])
assert stages[-1] == "APPOINTMENT_SAVED", stages
print("PASS test_reencode")

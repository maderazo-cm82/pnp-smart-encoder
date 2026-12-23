"""Checkpoint panel: may pangalan ng client, walang mahahabang text, EDIT -> SAVE (merge sa ERP kasama ang NBI resync),
tapos RE-ENCODE gamit ang bagong details."""
import copy, sys, threading, tempfile
from http.server import HTTPServer
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1])); sys.path.insert(0, str(Path(__file__).resolve().parent))
import test_auto as ta, test_flow as tf, test_erp as te, test_registered as tr, pnp_encoder as pe

te.ITEM = copy.deepcopy(te.ITEM); te.ITEM["customerEmail"] = "old.client@primadz.com"
tf.CAPTURE.clear(); te.RESULTS.clear(); ta.CLICKS.clear()
srv = HTTPServer(("127.0.0.1", 0), te.H); threading.Thread(target=srv.serve_forever, daemon=True).start()
store = pe.ErpStore(f"http://127.0.0.1:{srv.server_port}", te.TOKEN, "Testpass1234!"); store.claim_supported = False
rec = store.queue_records()[0]
enc = pe.Encoder(store, "T", Path(tempfile.mkdtemp()), auto_confirm=True, schedule_checkpoint=True)
seen = {"cp": []}
orig = enc.wait_for
def wf(page, done, key, title, html, buttons, poll=0.5):
    if key.startswith("profedit"):
        page.evaluate(pe.PANEL_JS, {"key": key, "title": title, "html": html, "buttons": buttons})
        seen["edit_labels"] = [b["label"] for b in buttons]
        page.fill('[data-f="Mobile Number"]', "09171112222")
        seen["tags"] = {l: page.eval_on_selector(f'[data-f="{l}"]', "e => e.tagName") for l in
                        ("Sex", "Civil Status", "Province", "City/Municipality", "Barangay", "Mobile Number")}
        page.select_option('[data-f="Province"]', "BATANGAS")  # cascading
        seen["cities"] = page.eval_on_selector_all('[data-f="City/Municipality"] option', "o => o.map(x => x.textContent)")
        page.select_option('[data-f="City/Municipality"]', "LIPA")
        seen["brgys"] = page.eval_on_selector_all('[data-f="Barangay"] option', "o => o.map(x => x.textContent)")
        page.select_option('[data-f="Barangay"]', "Sabang")
        seen["sex"] = "Male" if rec.get("Sex") != "Male" else "Female"; page.select_option('[data-f="Sex"]', seen["sex"])
        return "saveedit"
    if key.startswith("profcp"):
        seen["cp"].append(([b["label"] for b in buttons], html))
        n = len(seen["cp"])
        if n == 1:
            return "edit"
        if n == 2:
            page.evaluate(pe.PANEL_JS, {"key": key, "title": title, "html": html, "buttons": buttons})
            page.fill("#pnp-alt-email", "old.client.new1990@primadz.com")
            return "reencode"
        return "save"
    if key.startswith("manual"):
        # 2026.12.5.23: DONE checks Transaction History, so "save" an appointment on the mock site first
        tf.CAPTURE.setdefault("appointment", {"chosen": "Dec 31, 2099 8:00 AM to 12:00 PM"})
        return "done"
    return orig(page, done, key, title, html, buttons, poll)
enc.wait_for = wf
from playwright.sync_api import sync_playwright
with sync_playwright() as p:
    b = p.chromium.launch(); enc.process(tf.RoutedBrowser(b), rec); b.close()
srv.shutdown()
first_labels, first_html = seen["cp"][0]
assert pe.client_name(rec) and pe.client_name(rec) in first_html, "client name sa panel"
assert "EDIT" in first_labels and not any("WRONG DATA" in l for l in first_labels)
assert "Gagawa ng bagong account" not in first_html and "in-update ng program" not in first_html
assert seen["edit_labels"][0] == "SAVE", "EDIT nagiging SAVE"
second_labels, second_html = seen["cp"][1]
assert "SAVE PROFILE" not in second_labels and "RE-ENCODE (new account)" in second_labels and "09171112222" in second_html
merged = [r for r in te.RESULTS if (r.get("profile") or {}).get("mobileNumber")]
assert seen["tags"] == {"Sex": "SELECT", "Civil Status": "SELECT", "Province": "SELECT", "City/Municipality": "SELECT",
                        "Barangay": "SELECT", "Mobile Number": "INPUT"}, seen["tags"]
assert "LIPA" in seen["cities"] and "CABUYAO" not in seen["cities"] and "Sabang" in seen["brgys"], seen
pm = [r for r in te.RESULTS if (r.get("profile") or {}).get("barangay") == "Sabang"]
assert pm and pm[0]["profile"]["province"] == "BATANGAS" and pm[0]["profile"]["city"] == "LIPA" and pm[0]["profile"]["sex"] == seen["sex"], te.RESULTS
assert merged and merged[0]["profile"]["mobileNumber"] == "09171112222" and merged[0]["profile"].get("resyncNbi") is True, te.RESULTS
assert tf.CAPTURE.get("register", {}).get("email") == "old.client.new1990@primadz.com"
print("PASS test_edit_panel")

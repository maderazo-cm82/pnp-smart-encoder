import sys, copy, threading, time
from http.server import HTTPServer
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1])); sys.path.insert(0, str(Path(__file__).resolve().parent))
import test_registered as tr, test_auto as ta, test_flow as tf, test_erp as te, pnp_encoder as pe
opened, copied = [], []
pe.open_in_own_chrome = lambda u: opened.append(u) or True
pe.copy_to_clipboard = lambda t: copied.append(t) or True
te.ITEM = copy.deepcopy(te.ITEM); te.ITEM["customerEmail"] = "old.client@primadz.com"
srv = HTTPServer(("127.0.0.1", 0), te.H); threading.Thread(target=srv.serve_forever, daemon=True).start()
store = pe.ErpStore(f"http://127.0.0.1:{srv.server_port}", te.TOKEN, "Testpass1234!"); store.claim_supported = False
rec = store.queue_records()[0]
enc = ta.auto_save_profile_pause(pe.Encoder(store, "T", Path("/tmp/flowtest/logs_c"), auto_confirm=True, schedule_checkpoint=True))
answers = ["chrome", "cp_email", "cp_pass", "done"]; msgs = []
orig = enc.wait_for
def wf(page, done, key, title, html, buttons, poll=0.5):
    if key.startswith("manual"):
        msgs.append((key, [b["id"] for b in buttons][:3], "Nakopya" in html or "Binuksan" in html))
        a = answers.pop(0)
        if a == "done":
            page.locator(".calendarapp-content .fc-event").nth(3).click(); time.sleep(0.3)
            for _ in range(2): page.locator('a[href="#next"]').first.click(); time.sleep(0.3)
            page.locator('a[href="#finish"]').click(); page.locator(".swal2-confirm").click()
            page.wait_for_url("**/viewTransaction", timeout=10000)
        return a
    return orig(page, done, key, title, html, buttons, poll)
enc.wait_for = wf
from playwright.sync_api import sync_playwright
with sync_playwright() as pw:
    b = pw.chromium.launch(); enc.process(tf.RoutedBrowser(b), rec); b.close()
srv.shutdown()
print("opened:", opened); print("copied:", copied); print(msgs)
print([ (r["stage"], r["referenceNumber"]) for r in te.RESULTS])

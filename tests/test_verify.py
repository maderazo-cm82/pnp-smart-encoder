import sys, copy, threading
from http.server import HTTPServer
from pathlib import Path
sys.path.insert(0, str(__import__("pathlib").Path(__file__).resolve().parents[1])); sys.path.insert(0, str(__import__("pathlib").Path(__file__).resolve().parent))
import test_registered as tr, test_auto as ta, test_flow as tf, test_erp as te, pnp_encoder as pe
# lumang data sa site (registered account)
P = tf.PROFILE
P = P.replace('<input id=fathergivenname name=fathergivenname>', '<input id=fathergivenname name=fathergivenname value="OLDFATHER">')
P = P.replace('<input id=telephone name=telephone>', '<input id=telephone name=telephone value="5551234">')
P = P.replace('<input id=identifyingmarks name=identifyingmarks>', '<input id=identifyingmarks name=identifyingmarks value="SCAR">')
P = P.replace('<select id=qualifier name=qualifier><option value="">-</option><option value="JR">JR</option>',
              '<select id=qualifier name=qualifier><option value="">-</option><option value="JR" selected>JR</option>')
# ang site ay nire-reset ang complexion kapag binago ang religion (simulated quirk)
P = P.replace("</script><button type=submit", "religion.addEventListener('change',()=>{complexion.value='1'});</script><button type=submit")
tf.PROFILE = P
te.ITEM = copy.deepcopy(te.ITEM); te.ITEM["customerEmail"] = "old.client@primadz.com"
tf.CAPTURE.clear(); te.RESULTS.clear()
srv = HTTPServer(("127.0.0.1", 0), te.H); threading.Thread(target=srv.serve_forever, daemon=True).start()
store = pe.ErpStore(f"http://127.0.0.1:{srv.server_port}", te.TOKEN, "Testpass1234!"); store.claim_supported = False
rec = store.queue_records()[0]
enc = tr.auto_save_profile_pause(pe.Encoder(store, "T", Path("/tmp/flowtest/logs_v"), auto_confirm=True))
from playwright.sync_api import sync_playwright
with sync_playwright() as p:
    b = p.chromium.launch(); enc.process(tf.RoutedBrowser(b), rec); b.close()
srv.shutdown()
pr = tf.CAPTURE.get("profile", {})
print({k: pr.get(k) for k in ["qualifier", "fathergivenname", "telephone", "identifyingmarks", "complexion", "religion"]})
for r in te.RESULTS: print("  ", r["stage"], "|", r["remarks"][:120])

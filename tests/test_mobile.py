import sys, copy, threading
from http.server import HTTPServer
from pathlib import Path
sys.path.insert(0, str(__import__("pathlib").Path(__file__).resolve().parents[1])); sys.path.insert(0, str(__import__("pathlib").Path(__file__).resolve().parent))
import test_registered as tr, test_auto as ta, test_flow as tf, test_erp as te, pnp_encoder as pe
MASK = r"""
const cp=document.getElementById('cellphone'); cp.value='0__________';
cp.addEventListener('keydown',e=>{ if(/^\d$/.test(e.key)){ e.preventDefault(); const i=cp.value.indexOf('_'); if(i>0){ cp.value=cp.value.slice(0,i)+e.key+cp.value.slice(i+1);} }
 else if(e.key==='Backspace'){ e.preventDefault(); cp.value='0__________'; } });
cp.addEventListener('input',()=>{ if(!/^0[\d_]{10}$/.test(cp.value)) cp.value='0__________'; });
cp.addEventListener('change',()=>{ if(!/^0[\d_]{10}$/.test(cp.value)) cp.value='0__________'; });
"""
tf.PROFILE = tf.PROFILE.replace("</script><button type=submit", MASK + "</script><button type=submit")
for mob in ["09123564879", "9123564879"]:
    te.ITEM = copy.deepcopy(te.ITEM); te.ITEM["customerEmail"] = "old.client@primadz.com"; te.ITEM["pnpProfile"]["mobileNumber"] = mob
    tf.CAPTURE.clear(); te.RESULTS.clear()
    srv = HTTPServer(("127.0.0.1", 0), te.H); threading.Thread(target=srv.serve_forever, daemon=True).start()
    store = pe.ErpStore(f"http://127.0.0.1:{srv.server_port}", te.TOKEN, "Testpass1234!"); store.claim_supported = False
    rec = store.queue_records()[0]
    enc = ta.auto_save_profile_pause(pe.Encoder(store, "T", Path("/tmp/flowtest/logs_m"), auto_confirm=True))
    from playwright.sync_api import sync_playwright
    with sync_playwright() as p:
        b = p.chromium.launch(); enc.process(tf.RoutedBrowser(b), rec); b.close()
    srv.shutdown()
    print(mob, "-> site:", tf.CAPTURE.get("profile", {}).get("cellphone"), [r["stage"] for r in te.RESULTS], [r["remarks"][:60] for r in te.RESULTS if r["stage"]=="ERROR"])

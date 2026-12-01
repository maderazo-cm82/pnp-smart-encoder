"""Claim mode test: fake ERP na may /claim at /release (at fallback kapag 404)."""
import copy, json, sys, threading
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
sys.path.insert(0, str(__import__("pathlib").Path(__file__).resolve().parents[1])); sys.path.insert(0, str(__import__("pathlib").Path(__file__).resolve().parent))
import test_auto  # noqa: F401  (inaayos ang mock pages para sa auto mode)
import test_flow as tf
import test_erp as te
import pnp_encoder as pe
import test_auto as ta

LOG = []


def make_handler(with_claim: bool):
    items = []
    for i in range(2):
        it = copy.deepcopy(te.ITEM); it["id"] = f"tx-{i+1}"; it["customerEmail"] = f"a{i+1}@primadz.com"
        items.append(it)
    locks = {}

    class H(BaseHTTPRequestHandler):
        def log_message(self, *a): pass
        def _send(self, code, obj):
            b = json.dumps(obj).encode(); self.send_response(code)
            self.send_header("Content-Type", "application/json"); self.send_header("Content-Length", str(len(b)))
            self.end_headers(); self.wfile.write(b)
        def do_GET(self):
            self._send(200, {"success": True, "items": [i for i in items if i["pnpResult"]["stage"] == "PENDING"]})
        def do_POST(self):
            body = json.loads(self.rfile.read(int(self.headers["Content-Length"])) or b"{}")
            path = self.path
            if path.endswith("/claim"):
                if not with_claim:
                    return self._send(404, {"error": "Not found"})
                for it in items:
                    if it["pnpResult"]["stage"] == "PENDING" and it["id"] not in locks:
                        locks[it["id"]] = body["runnerId"]; LOG.append(("claim", it["id"], body["runnerId"]))
                        return self._send(200, {"success": True, "item": it})
                return self._send(200, {"success": True, "item": None})
            if path.endswith("/release"):
                locks.pop(body["id"], None); LOG.append(("release", body["id"])); return self._send(200, {"success": True})
            if path.endswith("/result"):
                LOG.append(("result", body["id"], body["stage"], body.get("runnerId")))
                for it in items:
                    if it["id"] == body["id"]:
                        it["pnpResult"]["stage"] = body["stage"]
                return self._send(200, {"success": True})
    return H


def run(with_claim):
    LOG.clear()
    srv = HTTPServer(("127.0.0.1", 0), make_handler(with_claim))
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    store = pe.ErpStore(f"http://127.0.0.1:{srv.server_port}", te.TOKEN, "Testpass1234!", runner_id="PC-TEST")
    enc = ta.auto_save_profile_pause(pe.Encoder(store, "T", Path("/tmp/flowtest/logs_claim"), auto_confirm=True))
    from playwright.sync_api import sync_playwright
    with sync_playwright() as p:
        b = p.chromium.launch(); rb = tf.RoutedBrowser(b)
        queue = store.records()
        handled = set()
        while queue:
            for rec in queue:
                handled.add(rec.data["_erp_id"]); enc.process(rb, rec)
            queue = [r for r in store.records() if r.data["_erp_id"] not in handled]
        b.close()
    srv.shutdown()
    print("with_claim=", with_claim, "claim_supported=", store.claim_supported)
    for l in LOG:
        print("  ", l)


if __name__ == "__main__":
    run(True)
    run(False)

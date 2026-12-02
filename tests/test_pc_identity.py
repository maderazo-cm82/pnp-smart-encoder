"""PC ID: galing sa computer (hindi sa pangalan ng tao), may sariling machine ID, kusang lumilipat kapag may
ibang computer na may parehong ID, at inilalagay sa ERP window ang "PC na ito"."""
import json, sys, tempfile
from pathlib import Path
from unittest import mock
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import pnp_encoder as pe

here = Path(tempfile.mkdtemp())
(here / "config.json").write_text(json.dumps({"encoder_name": "Melisa", "runner_id": ""}))
cfg = pe.load_config(here)
with mock.patch("socket.gethostname", return_value="desktop-ab12.local"):
    rid = pe.resolve_runner_id(cfg, here)
assert rid == "DESKTOP-AB12", rid
assert json.loads((here / "config.json").read_text())["runner_id"] == "DESKTOP-AB12", "naka-save, hindi nagbabago"
assert pe.resolve_runner_id({"runner_id": "SP-PC1"}, here) == "SP-PC1", "ang naka-set sa config ang masusunod"
m1 = pe.machine_id(here); m2 = pe.machine_id(here)
assert m1 and m1 == m2, "pareho ang machine ID tuwing bubuksan"

# heartbeat: ipinapadala ang machine ID; conflict mula sa ERP
sent = []
store = pe.ErpStore("http://erp", "t" * 30, "x", "SAN_PABLO", runner_id="SP-PC1")
store.machine_id = m1
with mock.patch.object(pe, "http_json", lambda m, u, t, b=None: (sent.append(b), {"success": True, "conflict": True})[1]):
    assert store.heartbeat("enc") is True and store.conflict
assert sent[0]["machineId"] == m1 and sent[0]["runnerId"] == "SP-PC1"

# ERP window: "PC na ito"
from playwright.sync_api import sync_playwright
import http.server, socketserver, threading
root = Path(tempfile.mkdtemp()); (root / "index.html").write_text("<p>ERP</p>")
class H(http.server.SimpleHTTPRequestHandler):
    def __init__(self, *a, **k): super().__init__(*a, directory=str(root), **k)
    def log_message(self, *a): pass
srv = socketserver.ThreadingTCPServer(("127.0.0.1", 0), H); srv.daemon_threads = True
threading.Thread(target=srv.serve_forever, daemon=True).start()
with sync_playwright() as pw:
    b = pw.chromium.launch(); ctx = b.new_context(); pg = ctx.new_page(); pg.goto(f"http://127.0.0.1:{srv.server_address[1]}/")
    pg.evaluate("() => localStorage.setItem('primadz_pnp_this_pc_runner', 'Melisa')")
    pe.set_erp_this_pc(ctx, "DESKTOP-AB12")
    assert pg.evaluate("() => localStorage.getItem('primadz_pnp_this_pc_runner')") == "DESKTOP-AB12"
    b.close()
srv.shutdown()
print("PASS test_pc_identity")

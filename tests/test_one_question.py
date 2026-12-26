"""Isang tanong sa ERP habang walang ginagawa (5.30): ang heartbeat ang nagsasabi kung may naghihintay; saka lang mag-claim.
Binibilang ang mga tanong, at sinusukat kung gaano kabilis nakukuha ang client: bagong ERP, lumang ERP, at naka-pause na NBI."""
import json, sys, tempfile, threading, time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import nbi_encoder as ne
import primeone_encoder as po
import pnp_encoder as pe
import work_hint

SECONDS = float(sys.argv[1]) if len(sys.argv) > 1 else 24
KIND = {"/api/pnp-runner/nbi/claim": "nbi", "/api/tpl-runner/claim": "tpl"}
NEW_ERP = True
COUNT: dict = {}
READY: dict = {}   # kind -> oras na inilagay sa pila
TOOK: dict = {}    # kind -> ilang segundo bago nakuha
SEEN_TPL = set()
LOCK = threading.Lock()


class H(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def log_message(self, *a):
        pass

    def do_POST(self):
        body = json.loads(self.rfile.read(int(self.headers.get("Content-Length") or 0)) or b"{}")
        out = {"success": True}
        with LOCK:
            COUNT[self.path] = COUNT.get(self.path, 0) + 1
            if self.path.endswith("/heartbeat"):
                SEEN_TPL.add(body.get("tplRunnerId"))
                out["conflict"] = False
                if NEW_ERP and body.get("wantWork"):
                    out["work"] = {k: k in READY for k in ("pnp", "qr", "nbi", "tpl")}
            elif self.path.endswith("/claim"):
                kind = KIND.get(self.path) or ("qr" if body.get("background") else "pnp")
                out["item"] = None
                if kind in READY:  # nakuha: sapat na ang oras, hindi na ibinibigay ang client (walang browser dito)
                    TOOK[kind] = time.time() - READY.pop(kind)
        b = json.dumps(out).encode()
        self.send_response(200); self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(b))); self.end_headers(); self.wfile.write(b)

    do_GET = do_POST


srv = ThreadingHTTPServer(("127.0.0.1", 0), H); threading.Thread(target=srv.serve_forever, daemon=True).start()
base = f"http://127.0.0.1:{srv.server_port}"
here = Path(tempfile.mkdtemp()); (here / "logs").mkdir()
cfg = {"erp_url": base, "runner_token": "t", "branch": "SAN_PABLO", "max_parallel": 3}
store = pe.ErpStore(base, "t", "Testpass1234!", runner_id="PC1")
store.claim_supported = True
assert po.start_in_background("PC1", cfg, here, lambda *a: None)
ne.start_in_background("PC1", cfg, here, lambda *a: None)
threading.Thread(target=pe.run_parallel, args=(store, [], set(), 3, 3, lambda *a, **k: None, "T", 3), daemon=True).start()


def measure(label):
    with LOCK:
        COUNT.clear()
    time.sleep(SECONDS)
    with LOCK:
        c = dict(COUNT)
    n = sum(c.values()) * 60 / SECONDS
    print(f"{label}: {n:.0f} tanong bawat minuto", {k.replace("/api/", ""): v for k, v in c.items()})
    return n, c


def pickup(label):
    TOOK.clear()
    with LOCK:
        for k in ("pnp", "qr", "nbi", "tpl"):
            READY[k] = time.time()
    end = time.time() + 25
    while READY and time.time() < end:
        time.sleep(0.1)
    print(f"{label}: nakuha pagkalipas ng", {k: round(v, 1) for k, v in TOOK.items()})
    assert not READY, f"hindi nakuha: {list(READY)}"
    return dict(TOOK)


time.sleep(8)  # unang mga tanong pagkabukas
new, by = measure("bagong ERP")
assert new <= 30, new
assert not any(k.endswith("/claim") and v > 1 for k, v in by.items()), by
assert "PC1-TPL" in SEEN_TPL
got = pickup("bagong ERP")
assert max(got["pnp"], got["nbi"], got["tpl"]) < 5 and got["qr"] < 14, got

NEW_ERP = False  # lumang ERP: walang "work" sa sagot, kaya gaya ng dati
time.sleep(4)
old, _ = measure("lumang ERP")
assert old > new * 2, (old, new)
pickup("lumang ERP")

# Naputol ang heartbeat: hindi umaasa sa lumang sagot
work_hint.update({"pnp": False}); work_hint._asked["pnp"] = time.monotonic()
assert not work_hint.should_ask("pnp")
work_hint._at -= work_hint.FRESH_SECONDS + 1
assert work_hint.should_ask("pnp")
print("PASS test_one_question")

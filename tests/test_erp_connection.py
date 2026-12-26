"""Iisang bukas na koneksyon sa ERP ang ginagamit ng bawat thread; walang tanong na nadodoble kapag pumalya."""
import json, socket, sys, threading, time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from unittest import mock
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import pnp_encoder as pe

SEEN = []  # (port ng client, path)


class H(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"
    def log_message(self, *a): pass
    def do_POST(self):
        self.rfile.read(int(self.headers.get("Content-Length") or 0))
        SEEN.append((self.client_address[1], self.path))
        if self.path == "/die":  # natanggap ang tanong pero naputol bago sumagot
            self.connection.shutdown(socket.SHUT_RDWR); self.close_connection = True
            return
        body = json.dumps({"error": "Locked"} if self.path == "/409" else {"ok": self.path}).encode()
        self.send_response(409 if self.path == "/409" else 200)
        self.send_header("Content-Length", str(len(body))); self.end_headers(); self.wfile.write(body)
        if self.path == "/close":  # isinara ng server nang walang pasabi
            self.close_connection = True
    do_GET = do_POST


srv = ThreadingHTTPServer(("127.0.0.1", 0), H); srv.daemon_threads = True
threading.Thread(target=srv.serve_forever, daemon=True).start()
BASE = f"http://127.0.0.1:{srv.server_port}"
call = lambda path: pe.http_json("POST", BASE + path, "t", {"a": 1})
conns = lambda: len({p for p, _ in SEEN})


def test_reuse_and_errors():
    SEEN.clear()
    assert call("/a?x=1") == {"ok": "/a?x=1"}
    try:
        call("/409"); raise AssertionError("409 dapat")
    except RuntimeError as e:
        assert str(e) == "ERP 409: Locked", e
    call("/b")
    assert conns() == 1, SEEN
    t = threading.Thread(target=call, args=("/c",)); t.start(); t.join()
    assert conns() == 2, "sariling koneksyon ang bawat thread"


def test_server_closed_the_connection():
    SEEN.clear()
    call("/close"); time.sleep(0.3)
    assert call("/a") == {"ok": "/a"} and conns() == 2, SEEN


def test_failed_call_is_not_repeated():
    SEEN.clear()
    try:
        call("/die"); raise AssertionError("dapat pumalya")
    except OSError:
        pass
    assert [p for _, p in SEEN] == ["/die"], SEEN
    assert call("/a") == {"ok": "/a"}


def test_idle_connection_is_replaced():
    SEEN.clear()
    call("/a")
    with mock.patch.object(pe, "REUSE_SECONDS", 0):
        call("/a")
    assert conns() == 2, SEEN


if __name__ == "__main__":
    for n, f in list(globals().items()):
        if n.startswith("test_"):
            f(); print("OK", n)

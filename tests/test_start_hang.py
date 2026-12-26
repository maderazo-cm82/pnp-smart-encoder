"""Mahinang koneksyon o kulang na pystray: hindi dapat tumigil ang pagbukas ng Smart Encoder."""
import http.server, os, sys, tempfile, threading, time
from pathlib import Path
from unittest import mock
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import pnp_encoder as pe
import tray

HTML = b"<!doctype html><body><div id=root><p>Login</p></div><script type=module src=/app.js></script></body>"
SPINNER = b"document.body.innerHTML = '<p>Loading PRIMADZ Workspace...</p>'"
READY = b"document.body.innerHTML = '<p>Ready</p>'"


def serve(scripts):
    """scripts: sagot sa bawat hingi ng /app.js; None = hindi sumasagot (nawalang koneksyon)."""
    left = list(scripts)
    pages = []

    class H(http.server.BaseHTTPRequestHandler):
        def log_message(self, *a): pass
        def do_GET(self):
            js = self.path == "/app.js"
            if not js: pages.append(self.path)
            body = (left.pop(0) if len(left) > 1 else left[0]) if js else HTML
            if body is None:
                time.sleep(60); return
            self.send_response(200)
            self.send_header("Content-Type", "text/javascript" if js else "text/html")
            self.send_header("Cache-Control", "no-store")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers(); self.wfile.write(body)
    s = http.server.ThreadingHTTPServer(("127.0.0.1", 0), H); s.daemon_threads = True
    threading.Thread(target=s.serve_forever, daemon=True).start()
    return f"http://127.0.0.1:{s.server_port}/", pages


def open_and_watch(scripts, seconds):
    from playwright.sync_api import sync_playwright
    url, pages = serve(scripts)
    with sync_playwright() as pw:
        t = time.time()
        ctx = pe.open_erp_window(pw, Path(tempfile.mkdtemp()), url)
        took = time.time() - t
        assert ctx is not None, "nawala ang ERP window"
        w = pe.ErpWindowWatch(ctx, url, wait=2)
        end = time.time() + seconds
        while time.time() < end and "Ready" not in ctx.pages[0].evaluate("document.body.innerText"):
            w.check(); time.sleep(0.3)
        text = ctx.pages[0].evaluate("document.body.innerText")
        for _ in range(10):  # maayos na ang page: hindi na dapat i-reload
            w.check(); time.sleep(0.3)
        n = len([p for p in pages if p == "/"])
        ctx.close()
    return took, text, n


def test_lost_script_is_reloaded():
    took, text, n = open_and_watch([None, READY], 15)
    assert took < 15 and text == "Ready" and n == 2, (took, text, n)


def test_stuck_on_spinner_is_reloaded():
    _, text, n = open_and_watch([SPINNER, READY], 15)
    assert text == "Ready" and n == 2, (text, n)


def test_good_page_is_left_alone():
    _, text, n = open_and_watch([READY], 5)
    assert text == "Ready" and n == 1, (text, n)


def test_missing_pystray_does_not_block():
    go = threading.Event()
    def pip(*a, **k):
        go.wait(20); return mock.Mock(returncode=0)
    with mock.patch.object(tray.sys, "platform", "win32"), mock.patch.object(tray, "_console", return_value=1), \
         mock.patch.object(tray, "set_console_icon"), mock.patch.object(tray, "_have_pystray", return_value=False), \
         mock.patch.object(tray.subprocess, "run", side_effect=pip) as run, mock.patch.object(tray, "_show") as show:
        t = time.time()
        pe.hide_terminal(Path("."), {}); pe.hide_terminal(Path("."), {})
        took = time.time() - t
        go.set(); tray._state["installer"].join(5)
    assert took < 2 and run.call_count == 1 and not show.called, (took, run.call_count, show.called)


def test_slow_update_continues_with_current_version():
    with mock.patch.object(pe, "UPDATE_SECONDS", 1), mock.patch.object(pe, "http_json", lambda *a: time.sleep(20)), \
         mock.patch.object(pe, "apply_update") as apply:
        t = time.time()
        pe.self_update({"erp_url": "http://erp.test", "runner_token": "x"}, Path("."))
    assert time.time() - t < 3 and not apply.called


def test_dropped_update_is_retried():
    calls = []
    def http(*a):
        calls.append(1)
        if len(calls) == 1:
            raise ConnectionResetError(10054, "An existing connection was forcibly closed by the remote host")
        return {"version": pe.VERSION}
    with mock.patch.object(pe, "http_json", http):
        assert pe.fetch_update("http://erp.test", "x") == {"version": pe.VERSION} and len(calls) == 2
    def refused(*a):
        calls.append(1); raise RuntimeError("ERP 401: bad token")
    calls.clear()
    with mock.patch.object(pe, "http_json", refused):
        try: pe.fetch_update("http://erp.test", "x"); assert False
        except RuntimeError: pass
    assert len(calls) == 1


if __name__ == "__main__":
    for n, f in list(globals().items()):
        if n.startswith("test_"):
            f(); print("OK", n, flush=True)
    sys.stdout.flush(); os._exit(0)

"""Isang login para sa ERP at Smart Encoder: nakikinig ito sa COMPUTER NA ITO lang (127.0.0.1). Ang ERP na bukas dito,
kahit sa karaniwang Chrome, ay nagsasabi kung sino ang naka-login; ang sagot ay ang PC ID ng computer na ito.
Kaya ang Auto Encode ay tumatakbo sa computer kung saan nakaupo ang staff.

Hindi ito humahawak ng password, token o detalye ng client, at ang website ng ERP lang ang sinasagot nito."""
from __future__ import annotations

import json
import re
import sys
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlsplit

PORT = 47813  # pareho sa src/utils/thisPc.ts ng ERP
RETRY_EVERY, RETRIES = 5.0, 24  # segundo, ulit (2 minuto)
BLANKS_FOR_LOGOUT = 3  # ilang sunod na blangkong basa ng ERP window bago ituring na nag-logout (hindi reload lang)


class Account:
    """Ang staff na naka-login sa PC na ito. Dalawa ang pinanggagalingan: ang ERP window ng Smart Encoder at ang ERP sa
    karaniwang Chrome. Ang HULING nag-login ang sinusunod; kapag nag-logout siya, ang natitirang naka-login (o wala)."""

    def __init__(self):
        self._lock = threading.Lock()
        self._seen = {"window": "", "browser": ""}
        self._blanks = 0
        self.current = ""

    def _set(self, source: str, email: str):
        old, self._seen[source] = self._seen[source], email
        if email:
            # Ang window ay binabasa nang paulit-ulit kahit walang gumagamit: bagong login lang ang binibilang
            if source == "browser" or email != old:
                self.current = email
        elif old and self.current == old:
            self.current = self._seen["browser" if source == "window" else "window"]

    def window(self, email: str) -> str:
        with self._lock:
            self._blanks = 0 if email else self._blanks + 1
            if email or self._blanks >= BLANKS_FOR_LOGOUT:
                self._set("window", email)
            return self.current

    def browser(self, email: str) -> str:
        with self._lock:
            self._set("browser", email)
            return self.current


def origin_of(url: str) -> str:
    u = urlsplit(url)
    return f"{u.scheme}://{u.netloc}".lower()


def start(erp_url: str, account: Account, runner_id, version: str = "", port: int = PORT):
    """runner_id: function na nagbabalik ng PC ID ngayon. Ibinabalik ang server, o None kapag hindi pa mabuksan."""
    origin = origin_of(erp_url)

    class Handler(BaseHTTPRequestHandler):
        timeout = 5

        def log_message(self, *_):
            pass

        def _allowed(self) -> bool:
            # Host: bantay sa DNS rebinding. Origin: ang ERP lang.
            host = (self.headers.get("Host") or "").lower()
            mine = self.server.server_address[1]
            return (host in (f"127.0.0.1:{mine}", f"localhost:{mine}") and self.path == "/this-pc"
                    and (self.headers.get("Origin") or "").lower() == origin)

        def _send(self, code: int, body: dict | None = None, cors: bool = False):
            data = json.dumps(body).encode() if body is not None else b""
            self.send_response(code)
            if cors:
                self.send_header("Access-Control-Allow-Origin", origin)
                self.send_header("Access-Control-Allow-Methods", "POST")
                self.send_header("Access-Control-Allow-Headers", "content-type")
                self.send_header("Access-Control-Allow-Private-Network", "true")
                self.send_header("Vary", "Origin")
            self.send_header("Content-Type", "application/json")
            self.send_header("Cache-Control", "no-store")
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)

        def do_OPTIONS(self):
            ok = self._allowed()
            self._send(204 if ok else 403, cors=ok)

        def do_POST(self):
            if not self._allowed():
                return self._send(403)
            try:
                size = int(self.headers.get("Content-Length") or 0)
                if not 0 < size <= 2048:
                    raise ValueError
                user = json.loads(self.rfile.read(size)).get("user")
            except Exception:
                return self._send(400, cors=True)
            user = str(user or "").strip()
            if user and not re.fullmatch(r"[^\s@<>\"']{1,64}@[^\s@<>\"']{1,120}", user):
                return self._send(400, cors=True)
            account.browser(user)
            self._send(200, {"app": "primadz-smart-encoder", "runnerId": runner_id(), "version": version}, cors=True)

    class Server(ThreadingHTTPServer):
        daemon_threads = True
        # Windows: ang True ay pakikihati sa port ng ibang program. Mac/Linux: kailangan para makapag-restart agad.
        allow_reuse_address = sys.platform != "win32"

    def serve(tries: int):
        for n in range(tries):
            try:
                server = Server(("127.0.0.1", port), Handler)
                threading.Thread(target=server.serve_forever, daemon=True).start()
                return server
            except OSError as e:
                error = e
                if n + 1 < tries:
                    time.sleep(RETRY_EVERY)
        if tries > 1:
            print(f"[!] Hindi mabuksan ang link sa ERP ng computer na ito (port {port}): {error}")
        return None

    server = serve(1)
    if server is None:  # hawak pa ng lumang Smart Encoder na isinasara: susubukan ulit sa likod
        threading.Thread(target=serve, args=(RETRIES,), daemon=True).start()
    return server

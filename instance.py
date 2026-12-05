"""Isang Smart Encoder lang bawat PC (isang icon sa notification area).

Kapag binuksan ulit ang Smart Encoder habang may bukas pa (hal. naisara ang Chromium):
- Kung WALANG ine-encode ang dati: isinasara ang dati at ito ang magpapatuloy (bagong ERP window).
- Kung MAY ine-encode pa ang dati: hindi ito ginagalaw; ipinapakita ang terminal nito at isinasara ang bago.
Nag-uusap ang dalawa sa 127.0.0.1 (sa PC lang na ito). Ang talaan: logs/smart-encoder.instance.
"""
from __future__ import annotations

import atexit
import json
import os
import socket
import threading
import time
from pathlib import Path

LOCK = "smart-encoder.instance"


def _path(here: Path) -> Path:
    return here / "logs" / LOCK


def _ask(port, msg: str, timeout: float = 3.0) -> str | None:
    if not port:
        return None
    try:
        with socket.create_connection(("127.0.0.1", int(port)), timeout=timeout) as s:
            s.sendall((msg + "\n").encode())
            s.settimeout(timeout)
            return s.recv(64).decode().strip() or None
    except Exception:
        return None


def _serve(here: Path, is_busy, on_takeover, on_show):
    srv = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    srv.bind(("127.0.0.1", 0))
    srv.listen(4)
    port = srv.getsockname()[1]

    def handle(conn):
        with conn:
            try:
                conn.settimeout(3)
                msg = conn.recv(64).decode().strip()
            except Exception:
                return
            if msg == "ping":
                conn.sendall(b"pong\n")
            elif msg == "takeover":
                if is_busy():
                    conn.sendall(b"busy\n")
                    on_show()
                else:
                    conn.sendall(b"ok\n")
                    on_takeover()

    def loop():
        while True:
            try:
                conn, _ = srv.accept()
            except Exception:
                return
            threading.Thread(target=handle, args=(conn,), daemon=True).start()

    threading.Thread(target=loop, daemon=True, name="single-instance").start()
    p = _path(here)
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps({"pid": os.getpid(), "port": port}), encoding="utf-8")

    def cleanup():
        try:
            if json.loads(p.read_text(encoding="utf-8")).get("pid") == os.getpid():
                p.unlink()
        except Exception:
            pass
    atexit.register(cleanup)
    return port


def claim(here: Path, is_busy, on_takeover, on_show, wait_seconds: float = 60) -> str:
    """'run': ito ang tatakbo (isinara ang dati kung mayroon). 'other': may ine-encode pa ang dati; isara ang bago."""
    p = _path(here)
    try:
        info = json.loads(p.read_text(encoding="utf-8"))
    except Exception:
        info = None
    if info and info.get("pid") != os.getpid():
        port = info.get("port")
        ans = _ask(port, "takeover")
        if ans == "busy":
            return "other"
        if ans == "ok":
            print("[i] May bukas pang Smart Encoder sa PC na ito: isinasara ito para iisa lang ang tumatakbo...")
            end = time.time() + wait_seconds
            while time.time() < end and _ask(port, "ping", timeout=1) == "pong":
                time.sleep(0.5)
            time.sleep(2)  # para tuluyang magsara ang dating ERP window (iisang profile folder)
    _serve(here, is_busy, on_takeover, on_show)
    return "run"

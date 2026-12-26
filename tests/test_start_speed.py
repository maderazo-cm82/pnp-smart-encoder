"""Pagbukas ng Smart Encoder: hindi hinihintay ng ERP window ang mga sagot ng ERP, at nagsasara agad ang program na
naghihintay ng login kapag binuksan ulit ang Smart Encoder."""
import json, sys, tempfile, threading, time
from pathlib import Path
from unittest import mock
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import pnp_encoder as pe

SLOW = 0.4  # bawat sagot ng ERP


class Page:
    url = "http://erp.test"
    def __init__(self, email): self.email = email
    def evaluate(self, js, *a): return self.email if js == pe.ERP_LOGIN_JS else True
    def wait_for_timeout(self, ms): time.sleep(ms / 1000)


def run_main(email, on_window=lambda: None, fail=""):
    events = []
    here = Path(tempfile.mkdtemp())
    cfg = {"erp_url": "http://erp.test", "runner_token": "x" * 30, "runner_id": "T", "watch_seconds": 3,
           "run_nbi": False, "primeone_off": True, "site_watch": False}
    (here / "config.json").write_text(json.dumps(cfg))

    def http(method, url, token, body=None):
        name = url.split("/")[-1].split("?")[0]
        time.sleep(SLOW)
        events.append(name)
        if name == fail:
            raise RuntimeError("ERP 500: down")
        return {"item": None, "record": {}, "onlineInBranch": True}

    def window(pw, h, url):
        events.append("WINDOW")
        on_window()
        return mock.Mock(pages=[Page(email)])

    pe.STOP_EVENT.clear()
    with mock.patch.object(pe, "__file__", str(here / "pnp_encoder.py")), mock.patch.object(pe.sys, "argv", ["x"]), \
         mock.patch.object(pe, "http_json", http), mock.patch.object(pe, "self_update"), \
         mock.patch.object(pe, "single_instance", return_value=True), mock.patch.object(pe, "ensure_launcher"), \
         mock.patch.object(pe, "open_erp_window", window), mock.patch.object(pe.erp_link, "start"), \
         mock.patch.object(pe, "hide_terminal", lambda *a: events.append("HIDE")), \
         mock.patch.object(pe, "ask_retry", lambda m: events.append("ASK")), \
         mock.patch("playwright.sync_api.sync_playwright", mock.MagicMock()), \
         mock.patch.object(pe, "run_parallel", lambda *a, **k: events.append("RUN")):
        t = time.time()
        pe.main()
    pe.STOP_EVENT.clear()
    return events, time.time() - t


def test_window_does_not_wait_for_erp():
    ev, _ = run_main("a@b.c")
    assert ev[:2] == ["HIDE", "WINDOW"], ev  # nakatago na ang terminal paglabas ng ERP window
    # bago mag-encode: tapos na ang session-start (hindi kusang ie-encode ang mga naiwan) at ang unang claim
    assert ev.index("session-start") < ev.index("claim") < ev.index("RUN"), ev


def test_terminal_has_one_icon_and_comes_back():
    import tray
    shown = []
    icons = []

    class Icon:
        visible = True
        def __init__(self, *a): icons.append(self)
        def run(self, setup): setup(self)
        def notify(self, *a): pass
        def stop(self): pass
    fake = mock.Mock(Icon=Icon)
    def show(v): shown.append(v); tray._state["hidden"] = not v
    with mock.patch.dict(sys.modules, {"pystray": fake}), mock.patch.object(tray.sys, "platform", "win32"), \
         mock.patch.object(tray, "_console", return_value=1), mock.patch.object(tray, "set_console_icon"), \
         mock.patch.object(tray, "_load_pystray", return_value=True), mock.patch.object(tray, "_image"), \
         mock.patch.object(tray, "_show", show):
        pe.hide_terminal(Path("."), {}); pe.show_terminal(); pe.hide_terminal(Path("."), {}); pe.show_terminal(stop=True)
    assert shown == [False, True, False, True] and len(icons) == 1, (shown, len(icons))


def test_reopen_while_waiting_for_login_closes_now():
    ev, took = run_main("", on_window=lambda: threading.Timer(3, pe.STOP_EVENT.set).start())
    assert "RUN" not in ev and took < 6, (ev, took)


def test_erp_down_is_still_reported():
    ev, _ = run_main("a@b.c", fail="claim")
    assert "ASK" in ev and "RUN" not in ev, ev


if __name__ == "__main__":
    for n, f in list(globals().items()):
        if n.startswith("test_"):
            f(); print("OK", n)

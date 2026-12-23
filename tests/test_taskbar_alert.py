"""Naka-minimize na window: kumukurap nang pula sa taskbar habang hinihintay ang encoder, at humihinto pagkatapos.
Ang mismong pagkurap (Windows API) ay pinapalitan dito; ang pagkakasunod-sunod lang ang sinusubukan."""
import sys, tempfile, threading, time
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import captcha_watch, pnp_encoder as pe, taskbar_alert as ta
from playwright.sync_api import sync_playwright


class Book:
    pass


def run(state="minimized", platform="win32", hwnd=77, background=False):
    calls, stops = [], []
    ta.window_state = lambda page: state
    ta.sys = type("S", (), {"platform": platform})
    ta._find_window = lambda token: calls.append("find") or hwnd
    ta._blink = lambda h, stop: (calls.append(f"blink {h}"), stop.wait(10), stops.append(stop.is_set()))
    captcha_watch.bring_to_front = lambda page: calls.append("front")
    captcha_watch._beep = lambda n: None
    enc = pe.Encoder(Book(), "T", Path(tempfile.mkdtemp()))
    enc.client, enc.background = "Juan Cruz", background
    page.goto("about:blank"); page.evaluate("document.title = 'PNP Clearance'")
    titles, end = [], time.time() + 1

    def done():
        titles.append(page.title())
        return time.time() > end
    res = enc.wait_for(page, done, "k", "Suriin", "", [], poll=0.1)
    time.sleep(0.2)
    return res, calls, stops, titles, page.title()


with sync_playwright() as p:
    b = p.chromium.launch(); page = b.new_page()
    res, calls, stops, titles, after = run()
    assert res == "done" and calls == ["find", "blink 77"] and stops == [True], (res, calls, stops)
    assert titles[-1] == "🔴 ENCODER NEEDED - Juan Cruz" and after == "PNP Clearance", (titles, after)
    print("PASS minimized: kumukurap, pangalan sa taskbar, humihinto pagkatapos")
    assert run(state="normal")[1] == [], "bukas na ang window"
    print("PASS bukas na ang window: walang kurap")
    assert run(hwnd=None)[1][-1] == "front"
    assert run(platform="darwin")[1] == ["front"]
    print("PASS hindi makakurap (o Mac): inilalabas ang window")
    b.close()
print("PASS test_taskbar_alert")

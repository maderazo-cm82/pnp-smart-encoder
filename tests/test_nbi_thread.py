"""NBI sa loob ng Smart Encoder: parehong PC ID ng PNP, hindi namamatay sa error o STOP,
at bubukas lang ang browser kapag may NBI."""
import sys
import tempfile
import time
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import nbi_encoder as ne

events, results, claims_by = [], [], []
ITEMS = [None, {"id": "a", "customerName": "A"}, None, {"id": "b", "customerName": "B"},
         {"id": "c", "customerName": "C"}, None]


def claim(self, exclude=None):
    claims_by.append(self.runner_id)
    if not ITEMS:
        raise KeyboardInterrupt  # tapos na ang test
    return ITEMS.pop(0)


class FakePage:
    def __init__(self, ctx): self.ctx = ctx
    def is_closed(self): return False
    def screenshot(self, **k): pass
    def close(self): self.ctx.pages.remove(self)


class FakeCtx:
    def __init__(self): self.pages = []; self.pages.append(FakePage(self)); events.append("open")
    def new_page(self):
        pg = FakePage(self); self.pages.append(pg); events.append("tab"); return pg
    def close(self): events.append("close"); self.pages.clear()


def fake_process(nb, q, item):
    events.append("process:" + item["id"])
    if item["id"] == "b":
        raise RuntimeError("site changed")
    if item["id"] == "c":
        raise ne.StopAll("Pinindot ang STOP")
    q.result(item["id"], "PAID", "")


here = Path(tempfile.mkdtemp())
cfg = {"erp_url": "http://x", "runner_token": "t" * 30, "branch": "san_pablo"}
logs = []
with mock.patch.object(ne, "launch", lambda pw, h, slot=0, slow_mo=0: FakeCtx()), \
     mock.patch.object(ne, "process", fake_process), \
     mock.patch.object(ne.NbiQueue, "claim", claim), \
     mock.patch.object(ne.NbiQueue, "result", lambda self, i, st, rem="": results.append((i, st))), \
     mock.patch.object(ne, "POLL_SECONDS", 0), mock.patch.object(ne, "IDLE_CLOSE_SECONDS", 0), \
     mock.patch.object(ne.time, "sleep", lambda s: None):
    q = ne.NbiQueue(cfg["erp_url"], cfg["runner_token"], "HOST-ab12cd", "SAN_PABLO")
    try:
        ne.run_loop(q, here, logs.append)
    except KeyboardInterrupt:
        pass

print(events, results, logs)
assert set(claims_by) == {"HOST-ab12cd"}, "same PC ID as the PNP encoder"
assert events[:3] == ["open", "tab", "process:a"], "no browser until an NBI item arrives"
assert events.count("open") == 2, "Chrome stays open between clients (new tab), reopened only after idle close"
assert ("a", "PAID") in results
assert ("b", "ERROR") in results, "error is sent to the ERP and the loop keeps going"
assert ("c", "ERROR") in results, "STOP does not put it back in the queue (no endless loop)"
assert "process:c" in events, "still running after an error"
assert any("Naghihintay" in l and "HOST-ab12cd" in l for l in logs)

# start_in_background: hindi namamatay kahit pumalya ang run_loop
calls = []


def boom(q, h, log, should_stop=lambda: False, **kw):
    if kw.get("slot", 0) == 0:
        calls.append(q.runner_id)
    if len(calls) < 2:
        raise RuntimeError("playwright failed to start")
    time.sleep(3600)


with mock.patch.object(ne, "run_loop", boom):
    real_sleep = ne.time.sleep
    with mock.patch.object(ne.time, "sleep", lambda s: real_sleep(0.01) if s == 10 else real_sleep(min(s, 0.2))):
        t = ne.start_in_background("HOST-ab12cd", cfg, here, log_print=lambda *_: None)
        for _ in range(100):
            if len(calls) >= 2:
                break
            real_sleep(0.02)
assert calls[:2] == ["HOST-ab12cd", "HOST-ab12cd"], calls
assert t.daemon and t.is_alive(), "restarts after an unexpected error"

# Sabay-sabay: dalawang window ng iisang PC ay magkaibang client ang kinukuha
import threading
ids = ["x1", "x2", None, None, None, None, None, None]
taken, lock = [], threading.Lock()
started = threading.Barrier(2, timeout=10)


def claim2(self, exclude=None):
    with lock:
        if not ids:
            raise KeyboardInterrupt
        for i, x in enumerate(ids):
            if x is None or x not in (exclude or []):
                ids.pop(i)
                return {"id": x, "customerName": x} if x else None
        return None


def proc2(nb, q, item):
    taken.append(item["id"])
    started.wait()  # parehong client ay sabay na ine-encode


busy, bl = set(), threading.Lock()
with mock.patch.object(ne, "launch", lambda pw, h, slot=0, slow_mo=0: FakeCtx()), \
     mock.patch.object(ne, "process", proc2), mock.patch.object(ne.NbiQueue, "claim", claim2), \
     mock.patch.object(ne.NbiQueue, "result", lambda *a, **k: None), mock.patch.object(ne, "POLL_SECONDS", 0):
    qq = ne.NbiQueue("http://x", "t", "PC1")

    def run(slot):
        try:
            ne.run_loop(qq, here, lambda m: None, slot=slot, busy=busy, busy_lock=bl)
        except KeyboardInterrupt:
            pass
    ts = [threading.Thread(target=run, args=(i,)) for i in range(2)]
    [t.start() for t in ts]
    [t.join(20) for t in ts]
assert sorted(taken) == ["x1", "x2"], taken
print("PASS test_nbi_thread")

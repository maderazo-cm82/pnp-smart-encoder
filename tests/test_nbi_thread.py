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


def claim(self):
    claims_by.append(self.runner_id)
    if not ITEMS:
        raise KeyboardInterrupt  # tapos na ang test
    return ITEMS.pop(0)


class FakePage:
    def is_closed(self): return False
    def screenshot(self, **k): pass


class FakeCtx:
    def __init__(self): self.pages = [FakePage()]; events.append("open")
    def close(self): events.append("close")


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
with mock.patch.object(ne, "launch", lambda pw, h: FakeCtx()), \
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
assert events[0] == "open" and events[1] == "process:a", "no browser until an NBI item arrives"
assert ("a", "PAID") in results
assert ("b", "ERROR") in results, "error is sent to the ERP and the loop keeps going"
assert ("c", "ERROR") in results, "STOP does not put it back in the queue (no endless loop)"
assert "process:c" in events, "still running after an error"
assert any("Naghihintay" in l and "HOST-ab12cd" in l for l in logs)

# start_in_background: hindi namamatay kahit pumalya ang run_loop
calls = []


def boom(q, h, log, should_stop=lambda: False):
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
print("PASS test_nbi_thread")

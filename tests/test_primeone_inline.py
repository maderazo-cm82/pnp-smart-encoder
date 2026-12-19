"""PrimeOne kasama sa run.bat (2026.12.5.17): tumatakbo sa loob ng Smart Encoder, runner ID = "<PC>-TPL",
ang STOP ay nagtitigil lang ng TPL na iyon (Error sa ERP, hindi ibinabalik sa pila), at BUSY habang may ine-encode."""
import sys, tempfile, threading
from pathlib import Path
from unittest import mock
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import primeone_encoder as po

events, results, busy_seen = [], [], []


class FakePage:
    def is_closed(self): return False
    def screenshot(self, **k): pass


class FakeCtx:
    def __init__(self): self.pages = [FakePage()]
    def close(self): pass


CLAIMS = [({"id": "t1", "customerName": "Ana"}, None), ({"id": "t2", "customerName": "Ben"}, None), (None, None)]
done = threading.Event()


def claim(self):
    events.append(("claim", self.runner_id))
    if not CLAIMS:
        done.set()
        raise SystemExit  # ihinto ang thread sa test
    return CLAIMS.pop(0)


def fake_process(p, q, item):
    busy_seen.append(set(po.BUSY))
    if item["id"] == "t1":
        raise po.StopAll("Pinindot ang STOP")


here = Path(tempfile.mkdtemp())
with mock.patch.object(po, "launch", lambda pw, h: FakeCtx()), \
     mock.patch.object(po.PrimeOne, "ensure_login", lambda self: None), \
     mock.patch.object(po, "process", fake_process), \
     mock.patch.object(po.TplQueue, "claim", claim), \
     mock.patch.object(po.TplQueue, "result", lambda self, i, st, rem="", **k: results.append((i, st))), \
     mock.patch.object(po, "POLL_SECONDS", 0), mock.patch.object(po, "IDLE_CLOSE_SECONDS", 0):
    assert po.start_in_background("KAREN", {"erp_url": "http://x", "runner_token": "t"}, here, lambda m: None)
    assert done.wait(20), "thread did not reach the end of the fake queue"
print(events, results, busy_seen)
assert events[0] == ("claim", "KAREN-TPL"), "runner ID ay <PC ID>-TPL (tugma sa ERP Encode ng PC na ito)"
assert ("t1", "ERROR") in results and ("t1", "QUEUED") not in results, "STOP: Error, hindi ibinabalik sa pila"
assert busy_seen[1] == {"t2"}, "tumuloy sa susunod na TPL pagkatapos ng STOP, at BUSY habang ine-encode"
assert not po.BUSY, "BUSY nalinis"
assert (here / "primeone.lock").exists(), "hawak ang lock para walang pangalawang PrimeOne sa PC"
print("PASS test_primeone_inline")

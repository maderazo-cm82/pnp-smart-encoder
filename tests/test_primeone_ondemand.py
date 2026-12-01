"""PrimeOne: walang browser hangga't walang Encode; bubukas kapag may dumating, diretso sa automation,
at isinasara kapag wala nang nakapila. Kapag isinara ng encoder ang browser, Error sa ERP (hindi uulit)."""
import sys, tempfile
from pathlib import Path
from unittest import mock
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import primeone_encoder as po

events = []


class FakePage:
    def __init__(self): self.closed = False
    def is_closed(self): return self.closed
    def screenshot(self, **k): pass


class FakeCtx:
    def __init__(self): self.pages = [FakePage()]; events.append("open")
    def close(self): events.append("close")


ITEM = {"id": "t1", "customerName": "Ana", "primeOne": {}}
CLAIMS = [(None, None), (None, None), (ITEM, None), (None, None), (None, None),
          ({**ITEM, "id": "t2"}, None), (None, None)]
results = []


def claim(self):
    if not CLAIMS:
        raise KeyboardInterrupt
    events.append("claim:" + (CLAIMS[0][0]["id"] if CLAIMS[0][0] else "-"))
    return CLAIMS.pop(0)


def fake_process(p, q, item):
    events.append("process:" + item["id"])
    if item["id"] == "t2":
        raise po.StopAll("Isinara ang browser")


here = Path(tempfile.mkdtemp())
(here / "config.json").write_text('{"erp_url": "http://x", "runner_token": "' + "x" * 30 + '", "primeone_runner_id": "PC-TPL"}')
with mock.patch.object(po, "launch", lambda pw, h: FakeCtx()), \
     mock.patch.object(po.PrimeOne, "ensure_login", lambda self: events.append("login")), \
     mock.patch.object(po, "process", fake_process), \
     mock.patch.object(po.TplQueue, "claim", claim), \
     mock.patch.object(po.TplQueue, "result", lambda self, i, st, rem="", **k: results.append((i, st))), \
     mock.patch.object(po, "self_update", lambda *a, **k: None), \
     mock.patch.object(po, "POLL_SECONDS", 0), mock.patch.object(po, "IDLE_CLOSE_SECONDS", 0), \
     mock.patch.object(po.Path, "resolve", lambda self: here / "primeone_encoder.py"):
    po.main()
print(events, results)
first_open = events.index("open")
assert events[:first_open] == ["claim:-", "claim:-", "claim:t1"], "walang browser bago ang Encode"
assert events[first_open + 1:first_open + 3] == ["login", "process:t1"], "diretso sa login at automation"
assert "close" in events[first_open:events.index("claim:t2")], "isinasara kapag wala nang nakapila"
assert events.count("open") == 2, "bubukas ulit sa susunod na Encode"
assert ("t2", "ERROR") in results, "isinara ng encoder ang browser: Error, hindi uulit"
print("PASS test_primeone_ondemand")

"""Umagang pagsusuri ng mga website: totoong Chromium laban sa PEKENG site (lokal). Walang totoong NBI/PNP."""
import http.server
import socketserver
import sys
import tempfile
import threading
from datetime import datetime, timezone
from pathlib import Path

from playwright.sync_api import sync_playwright

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import site_watch as sw

# ---- iskedyul (walang browser) ----
st = {"lastRunDate": ""}
utc = lambda y, m, d, h, mi=0: datetime(y, m, d, h, mi, tzinfo=timezone.utc)
assert not sw.should_run(utc(2026, 12, 3, 21, 59), st), "05:59 Maynila: maaga pa"
assert sw.should_run(utc(2026, 12, 3, 22, 0), st), "06:00 Maynila (22:00 UTC kahapon... 12/4 06:00)"
assert sw.should_run(utc(2026, 12, 4, 3, 0), st)
assert not sw.should_run(utc(2026, 12, 4, 3, 0), {"lastRunDate": "2026-12-04"}), "tapos na ngayong araw"
assert sw.should_run(utc(2026, 12, 4, 3, 0), {"lastRunDate": "2026-12-03"}), "bagong araw"

PAGE = {"html": ""}
FLAKY = {"fails": 0}


def page_v1(extra_popup=False, fee="160", field=True, button="SIGN IN", years="2026"):
    return f"""<html><head><title>Fake NBI</title></head><body>
<h1>NBI Clearance Online</h1>
<div class=modal id=m1 style="display:block"><h4 class=modal-title>DATA PRIVACY CONTENT</h4><p>Privacy text</p><button id=b1>I Agree</button></div>
{('<div class=modal id=m2 style="display:none"><h4 class=modal-title>HOLIDAY NOTICE</h4><p>Closed on Dec 25</p><button id=b2>Close</button></div>') if extra_popup else ''}
<form><input name=email>{'<input name=mobile>' if field else ''}<input type=hidden name=csrf value=RANDOM{fee}>
<select name=birth_date_year><option>{years}</option></select>
<select name=civil_status><option>SINGLE</option><option>MARRIED</option></select>
<button type=button>{button}</button></form>
<p>Convenience fee: ₱{fee}.00</p>
<script>
document.getElementById('b1').onclick = () => {{ m1.style.display='none'; const n=document.getElementById('m2'); if(n) setTimeout(()=>n.style.display='block', 700); }};
const b2=document.getElementById('b2'); if(b2) b2.onclick = () => {{ m2.style.display='none'; }};
</script></body></html>"""


class H(http.server.BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path.startswith("/down"):
            self.send_response(503); self.end_headers(); return
        if self.path.startswith("/blocked"):
            self.send_response(403); self.end_headers(); return
        if self.path.startswith("/flaky") and FLAKY["fails"] > 0:
            FLAKY["fails"] -= 1
            self.send_response(500); self.end_headers(); return
        body = PAGE["html"].encode()
        self.send_response(200); self.send_header("Content-Type", "text/html; charset=utf-8"); self.end_headers(); self.wfile.write(body)

    def log_message(self, *a): pass


class TS(socketserver.TCPServer):
    allow_reuse_address = True


srv = TS(("127.0.0.1", 0), H)
port = srv.server_address[1]
threading.Thread(target=srv.serve_forever, daemon=True).start()
URL = f"http://127.0.0.1:{port}/"
SITE = {"id": "nbi", "name": "NBI Clearance", "pages": [URL]}
DOWN = {"id": "pnp", "name": "PNP Clearance", "pages": [f"http://127.0.0.1:{port}/down"]}
FLAKY_SITE = {"id": "pnp", "name": "PNP Clearance", "pages": [f"http://127.0.0.1:{port}/flaky"]}
BLOCKED = {"id": "webmail", "name": "Hostinger Webmail", "pages": [f"http://127.0.0.1:{port}/blocked"], "blocked_ok": [403]}
slept = []

logs = []
posted = []
tmp = Path(tempfile.mkdtemp())
state = sw.State(tmp / "state.json")


def run(sites, runner="HOST-A", now=None, post=None):
    with sync_playwright() as pw:
        b = sw.launch_browser(pw)
        res = sw.check_all(b, sites=sites, log=logs.append, sleep=slept.append)
        b.close()
    sw.run_daily_check(state, res, runner, post or posted.append, logs.append, sites=sites, now=now)


# 1) Unang takbo: walang abiso, may baseline
PAGE["html"] = page_v1()
run([SITE], now=utc(2026, 12, 3, 23))
assert posted == [], "unang takbo: baseline lang, walang ulat"
assert state.data["lastRunDate"] == "2026-12-04"
fp = state.data["baseline"]["nbi"][URL]
assert fp["modals"] == [{"title": "DATA PRIVACY CONTENT", "hash": fp["modals"][0]["hash"]}], fp["modals"]
assert "input:text:mobile" in fp["inputs"] and not any("csrf" in i for i in fp["inputs"]), fp["inputs"]
assert "birth_date_year" not in fp["selects"] and "civil_status" in fp["selects"]
assert fp["fees"] == ["₱160.00"] and "SIGN IN" in fp["buttons"]

# 2) Pareho ang site (iba ang taon sa dropdown, iba ang hidden csrf): walang ulat
PAGE["html"] = page_v1(years="2027")
run([SITE], now=utc(2026, 12, 4, 23))
assert posted == [], posted

# 3) May nagbago: bagong popup, nawalang field, bagong bayad, bagong button, bagong option
PAGE["html"] = page_v1(extra_popup=True, fee="200", field=False, button="LOG IN")
run([SITE], now=utc(2026, 12, 5, 23))
assert len(posted) == 1, posted
rep = posted[0]
texts = " | ".join(f"{c['kind']}:{c['text']}" for c in rep["changes"])
for want in ["ADDED:/: popup 'HOLIDAY NOTICE'", "REMOVED:/: field 'input:text:mobile'", "ADDED:/: amount '₱200.00'",
             "REMOVED:/: amount '₱160.00'", "ADDED:/: button 'LOG IN'", "REMOVED:/: button 'SIGN IN'"]:
    assert want in texts, (want, texts)
assert rep["siteId"] == "nbi" and rep["siteName"] == "NBI Clearance" and len(rep["hash"]) == 32 and rep["runnerId"] == "HOST-A"

# 4) Hindi na inuulit ang parehong pagbabago kinabukasan
run([SITE], now=utc(2026, 12, 6, 23))
assert len(posted) == 1

# 5) Ang ibang PC na may parehong BAGONG estado ay may parehong hash (isang abiso lang sa ERP)
other = sw.State(tmp / "other.json")
PAGE["html"] = page_v1()
with sync_playwright() as pw:
    b = sw.launch_browser(pw)
    res_old = sw.check_all(b, sites=[SITE], log=logs.append)
    other.data["baseline"]["nbi"] = res_old["nbi"]["fps"]
    PAGE["html"] = page_v1(extra_popup=True, fee="200", field=False, button="LOG IN")
    res_new = sw.check_all(b, sites=[SITE], log=logs.append)
    b.close()
sent = []
sw.run_daily_check(other, res_new, "HOST-B", sent.append, logs.append, sites=[SITE], now=utc(2026, 12, 5, 23))
assert len(sent) == 1 and sent[0]["hash"] == rep["hash"] and sent[0]["runnerId"] == "HOST-B"

# 6) ERP hindi maabot: nananatili sa pending at naipapadala sa susunod
PAGE["html"] = page_v1(extra_popup=True, fee="250", field=False, button="LOG IN")
fails = {"n": 0}
def flaky(rep):
    fails["n"] += 1
    raise RuntimeError("ERP offline")
run([SITE], now=utc(2026, 12, 7, 23), post=flaky)
assert len(state.data["pending"]) == 1 and fails["n"] == 1
sent2 = []
assert sw.flush_pending(state, sent2.append, logs.append) is True
assert len(sent2) == 1 and state.data["pending"] == []
assert sw.State(tmp / "state.json").data["baseline"]["nbi"][URL]["fees"] == ["₱250.00"], "naka-save ang baseline"

# 7) Hindi mabuksan ang site: ERROR (isang ulat bawat araw), hindi sinisira ang baseline
posted.clear()
run([DOWN], now=utc(2026, 12, 8, 23))
assert len(posted) == 1 and posted[0]["changes"][0]["kind"] == "ERROR" and ("503" in posted[0]["changes"][0]["text"] or "could not be opened" in posted[0]["changes"][0]["text"]), posted
h1 = posted[0]["hash"]
run([DOWN], now=utc(2026, 12, 9, 23))
assert len(posted) == 2 and posted[1]["hash"] != h1, "bagong araw = bagong ulat"
assert "still down after 3 tries over 12 min" in posted[1]["changes"][0]["text"], posted[1]
assert slept[-2:] == [120, 600], slept

# 8) Saglit na pag-down (HTTP 500 sa unang subok, maayos sa retry): walang ulat
posted.clear(); slept.clear()
PAGE["html"] = page_v1()
FLAKY["fails"] = 1
run([FLAKY_SITE], now=utc(2026, 12, 10, 23))
assert posted == [] and slept == [120] and FLAKY["fails"] == 0, (posted, slept)
assert f"http://127.0.0.1:{port}/flaky" in state.data["baseline"]["pnp"], "nabuksan sa retry: may baseline"
FLAKY["fails"] = 2  # palya sa unang 2 subok, maayos sa ika-3
run([FLAKY_SITE], now=utc(2026, 12, 11, 23))
assert posted == [] and slept == [120, 120, 600], (posted, slept)

# 9) Webmail: hinaharang ng Hostinger (HTTP 403) = hindi problema, walang retry, walang ulat
slept.clear()
run([BLOCKED], now=utc(2026, 12, 12, 23))
assert posted == [] and slept == [], (posted, slept)
assert sw.SITES[-1]["id"] == "webmail" and 403 in sw.SITES[-1]["blocked_ok"]
print("OK: umagang pagsusuri ng mga website")

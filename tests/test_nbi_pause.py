"""NBI: PAUSE / RESUME, checkpoint bago SAVE INFORMATION, at dalawang window (walang totoong NBI site)."""
import http.server
import json
import os
import socketserver
import sys
import threading
import time

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import nbi_encoder as ne
from playwright.sync_api import sync_playwright

STATE = {"win2_done": False}
EVENTS = []

PAGE = """<!doctype html><html><body>
<form><input name="bplace"><input name="father_name"><input name="mother_name">
<button type="button" onclick="save()">SAVE INFORMATION</button></form>
<div id="done"></div>
<script>
const mode = new URLSearchParams(location.search).get('mode') || '';
window.__saves = 0;
const ev = o => fetch('/event', {method: 'POST', body: JSON.stringify(Object.assign({mode}, o))});
const val = n => document.querySelector('[name=' + n + ']').value;
const panelText = () => (document.getElementById('pnp-enc-panel') || {}).innerText || '';
function save() { window.__saves++; ev({e: 'save'});
  if (mode === 'checkpoint') { document.querySelector('form').style.display = 'none'; document.getElementById('done').textContent = 'Application Type: NEW'; } }
// ginagaya ang encoder: pinindot ang PAUSE pagkatapos ng bplace
if (mode === 'pause' || mode === 'win1') {
  document.querySelector('[name=bplace]').addEventListener('blur', () => { window.__pnpAction = 'pause'; }, {once: true});
  const t = setInterval(async () => {
    if (!panelText().toUpperCase().includes('PAUSED')) return;
    clearInterval(t);
    ev({e: 'paused', father: val('father_name')});
    document.querySelector('[name=mother_name]').value = 'BINAGO NG ENCODER';  // inayos habang naka-pause
    if (mode === 'win1') {  // hintayin matapos ang ibang window bago mag-RESUME
      while (!(await (await fetch('/win2')).json()).done) await new Promise(r => setTimeout(r, 200));
    } else { await new Promise(r => setTimeout(r, 1500)); }
    ev({e: 'before-resume', father: val('father_name')});
    window.__pnpAction = 'resume';
  }, 150);
}
// checkpoint: hindi dapat pindutin ang SAVE INFORMATION hangga't hindi pinipindot ang SAVE sa panel
if (mode === 'checkpoint') {
  const t = setInterval(() => {
    if (!panelText().toUpperCase().includes('CHECK BEFORE SAVING')) return;
    clearInterval(t);
    setTimeout(() => { ev({e: 'checkpoint', saves: window.__saves}); window.__pnpAction = 'save'; }, 1200);
  }, 150);
}
</script></body></html>"""


class H(http.server.BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def do_GET(self):
        body = json.dumps({"done": STATE["win2_done"]}).encode() if self.path.startswith("/win2") else PAGE.encode()
        self.send_response(200)
        self.send_header("Content-Type", "application/json" if self.path.startswith("/win2") else "text/html")
        self.end_headers()
        self.wfile.write(body)

    def do_POST(self):
        EVENTS.append(json.loads(self.rfile.read(int(self.headers.get("Content-Length", 0)))))
        self.send_response(200)
        self.end_headers()


srv = socketserver.ThreadingTCPServer(("127.0.0.1", 0), H)
srv.daemon_threads = True
threading.Thread(target=srv.serve_forever, daemon=True).start()
BASE = f"http://127.0.0.1:{srv.server_address[1]}"
FORM = {"birthPlace": "SAN PABLO CITY LAGUNA", "fatherName": "PEDRO DELA CRUZ", "motherName": "MARIA SANTOS"}
ne.profile_plan = lambda f: [("bplace", "text", f["birthPlace"]), ("father_name", "text", f["fatherName"]),
                             ("mother_name", "text", f["motherName"])]
OPTS = {"type_delay_ms": 10, "field_gap_ms": 50}


def ev(name, mode):
    return [e for e in EVENTS if e.get("e") == name and e.get("mode") == mode]


def wait_events(name, mode, secs=10):
    end = time.time() + secs
    while time.time() < end and not ev(name, mode):
        time.sleep(0.1)
    return ev(name, mode)


with sync_playwright() as pw:
    b = pw.chromium.launch(slow_mo=20)
    # (a)+(b) PAUSE: walang tina-type habang naka-pause; hindi pinapatungan ang binago ng encoder
    page = b.new_page()
    page.goto(BASE + "/?mode=pause")
    logs = []
    nb = ne.Nbi(page, logs.append, OPTS)
    nb.client_name = "JUAN"
    probs = nb.fill_profile(FORM)
    assert not probs, probs
    paused, before = wait_events("paused", "pause"), wait_events("before-resume", "pause")
    assert paused and before, EVENTS
    assert paused[0]["father"] == "" and before[0]["father"] == "", "walang tina-type habang naka-pause"
    assert page.locator("[name=bplace]").input_value() == "SAN PABLO CITY LAGUNA"
    assert page.locator("[name=father_name]").input_value() == "PEDRO DELA CRUZ", "tuloy pagka-RESUME"
    assert page.locator("[name=mother_name]").input_value() == "BINAGO NG ENCODER", "hindi pinatungan ang inayos"
    assert any(l.startswith("Paused: JUAN") for l in logs) and any(l.startswith("Resumed: JUAN") for l in logs), logs
    assert nb.paused is False

    # (c) Checkpoint: SAVE INFORMATION lang kapag pinindot ang SAVE sa panel
    page2 = b.new_page()
    page2.goto(BASE + "/profile/?mode=checkpoint")
    nb2 = ne.Nbi(page2, logs.append, dict(OPTS, profile_checkpoint=True))
    _calls = []
    # Ang unang tanong (bantay sa simula ng process: naiwang login ng dating client) ay HINDI naka-login; pagkatapos, naka-login.
    nb2.logged_in = lambda: bool(_calls.append(1) or len(_calls) > 1)
    nb2.branch_chosen = lambda: True
    results = []

    class Q:
        def result(self, i, stage, remarks=""):
            results.append((i, stage, remarks))

    ne.SITE = BASE
    orig_goto = page2.goto

    def goto(url, **k):  # pagkatapos ng profile: tapusin agad (sinusubok lang ang checkpoint)
        if "/appointment" in url:
            raise ne.PauseErrorAction("tapos ang test")
        return orig_goto(url, **k)

    page2.goto = goto
    ne.process(nb2, Q(), {"id": "c1", "customerName": "JUAN", "nbiForm": FORM})
    cp = wait_events("checkpoint", "checkpoint")
    assert cp and cp[0]["saves"] == 0, ("hindi pinindot bago ang SAVE", EVENTS)
    assert page2.evaluate("window.__saves") == 1, "isang beses pinindot pagka-SAVE"
    assert results == [("c1", "ERROR", "tapos ang test")], results
    b.close()

# (d) Dalawang window (magkahiwalay na thread at browser): naka-pause ang window 1, tuloy ang window 2
errs = []


def run(win):
    try:
        with sync_playwright() as pw:
            br = pw.chromium.launch()
            pg = br.new_page()
            pg.goto(BASE + f"/?mode={'win1' if win == 1 else 'normal'}")
            if win == 2:
                time.sleep(1.5)  # magsimula habang naka-pause na ang window 1
            n = ne.Nbi(pg, lambda m: None, OPTS)
            n.fill_profile(FORM)
            assert pg.locator("[name=father_name]").input_value() == "PEDRO DELA CRUZ"
            if win == 2:
                STATE["win2_done"] = True
            br.close()
    except Exception as e:  # noqa: BLE001
        errs.append((win, e))


ts = [threading.Thread(target=run, args=(w,)) for w in (1, 2)]
[t.start() for t in ts]
[t.join(120) for t in ts]
assert not errs, errs
w1 = wait_events("before-resume", "win1")
assert w1 and w1[0]["father"] == "", "naka-pause pa ang window 1 nang matapos ang window 2"
srv.shutdown()
print("PASS test_nbi_pause")

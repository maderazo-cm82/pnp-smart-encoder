"""NBI activation link mula sa ERP: nabubuksan, at webmail ang backup sa bawat pagpalya (pekeng NBI at webmail, lokal)."""
import http.server
import re
import sys
import threading
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import nbi_encoder as ne

# ---- anong link ang puwedeng buksan ----
OK = "https://alpha-ws.nbi-clearance.io/api/v1/activate/12/ab?expires=1&token=t&signature=s"
assert ne.ACTIVATION_LINK_RE.match(OK)
for bad in ("http://alpha-ws.nbi-clearance.io/api/v1/activate/1/a", "https://nbi-clearance.io.evil.test/activate/1",
            "https://evil.test/https://nbi-clearance.io/activate/1", "https://evilnbi-clearance.io/activate/1",
            "https://user@evil.test/activate/", "https://nbi-clearance.io/login?x=/activate/", "javascript:alert(1)"):
    assert not ne.ACTIVATION_LINK_RE.match(bad), bad

PAGES = {
    "/": "<form><input name=email><input name=password type=password><button type=button "
         "onclick=\"document.title='signed'\">SIGN IN</button></form><p>We sent an ACTIVATION LINK to your EMAIL.</p>",
    "/activate/good": "<script>location.href='/email-verification?success=1'</script>",
    "/activate/expired": "<p>Link expired</p>",
    "/email-verification": "<p>Verified</p>",
    "/webmail/": "<p>webmail</p>",
}


class H(http.server.BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def do_GET(self):
        body = PAGES.get(self.path.split("?")[0], "").encode()
        self.send_response(200 if body else 404)
        self.send_header("Content-Type", "text/html")
        self.end_headers()
        self.wfile.write(body)


srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), H)
threading.Thread(target=srv.serve_forever, daemon=True).start()
SITE = f"http://127.0.0.1:{srv.server_address[1]}"
ne.WEBMAIL = SITE + "/webmail/"
ne.ACTIVATION_LINK_RE = re.compile(re.escape(SITE) + "/activate/")
ne.ERP_LINK_POLL_SECONDS, ne.ERP_LINK_WEBMAIL_AFTER_SECONDS, ne.ERP_LINK_OPEN_SECONDS = 0.2, 3, 2

from playwright.sync_api import sync_playwright


def erp(*answers):
    """Sunod-sunod na sagot ng ERP; inuulit ang huli."""
    left = list(answers)

    def ask():
        a = left.pop(0) if len(left) > 1 else left[0]
        if isinstance(a, Exception):
            raise a
        return a
    return ask


def run(browser, source, seconds=6, past_webmail=False):
    ctx = browser.new_context()
    page = ctx.new_page()
    page.goto(SITE + "/")
    logs = []
    nb = ne.Nbi(page, logs.append, {})
    nb.mail_password = "office-pass"
    nb.link_source = source
    end = time.time() + seconds
    while time.time() < end and not nb.activated and (past_webmail or nb._webmail is None):
        nb.watch_activation("ana@primadz.com")
        page.wait_for_timeout(100)
    out = {"activated": nb.activated, "webmail": nb._webmail is not None, "logs": logs, "title": page.title(),
           "email": page.input_value("[name=email]"), "tabs": len(ctx.pages)}
    ctx.close()
    assert not any("/activate/" in line for line in logs), "hindi ini-log ang link"
    return out


with sync_playwright() as pw:
    b = pw.chromium.launch()
    # Wala pang email, may isang pumalyang tanong, tapos dumating ang link
    r = run(b, erp("", RuntimeError("ERP 502: mail"), "", SITE + "/activate/good"))
    assert r["activated"] and not r["webmail"], r
    assert (r["title"], r["email"], r["tabs"]) == ("signed", "ana@primadz.com", 1), r
    # Matagal ang email: bukas na ang webmail, pero ang link ng ERP ang nauna. Sarado ang webmail pagkatapos.
    late = time.time() + 4
    r = run(b, lambda: SITE + "/activate/good" if time.time() > late else "", seconds=8, past_webmail=True)
    assert r["activated"] and any("Binuksan ang webmail" in line for line in r["logs"]), r
    assert (r["title"], r["tabs"]) == ("signed", 1), r
    # Bawat pagpalya: webmail
    for name, source in {
        "lumang ERP": erp(RuntimeError("ERP 404: Not Found")),
        "walang naka-set na mailbox": erp(RuntimeError("ERP 503: not set up")),
        "offline ang ERP": erp(OSError("timed out")),
        "walang dumating na email": erp(""),
        "hindi NBI ang link": erp("https://evil.test/activate/1"),
        "expired ang link": erp(SITE + "/activate/expired"),
        "walang ERP": None,
    }.items():
        r = run(b, source)
        assert r["webmail"] and not r["activated"], (name, r)
    b.close()
srv.shutdown()
print("PASS test_nbi_erp_link")

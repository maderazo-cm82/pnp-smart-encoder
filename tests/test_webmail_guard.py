"""Webmail login: isang beses lang nagsu-submit; humihinto kapag 'suspended'; may 30-min cooldown."""
import os, sys, tempfile
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
tempfile.tempdir = tempfile.mkdtemp()
import webmail as wm
from playwright.sync_api import sync_playwright

HTML = """<form onsubmit="event.preventDefault();window.n=(window.n||0)+1;
document.getElementById('e').textContent='Access to this mailbox is suspended. Please contact your email administrator.'">
<input type=email name=user><input type=password name=pw><button type=submit>Log in</button></form><div id=e></div>"""

with sync_playwright() as p:
    b = p.chromium.launch(); pg = b.new_page()
    pg.route("https://webmail.hostinger.com/**", lambda r: r.fulfill(body=HTML, content_type="text/html"))
    pg.goto(wm.WEBMAIL_URL)
    assert wm.login(pg, "x-secret") is False
    assert pg.evaluate("window.n") == 1, pg.evaluate("window.n")
    assert "suspended" in wm.LAST_ERROR.lower(), wm.LAST_ERROR
    assert wm.blocked_reason()
    pg.goto(wm.WEBMAIL_URL)  # bagong subok: harang ng cooldown, walang submit
    assert wm.login(pg, "x-secret") is False and not pg.evaluate("window.n")
    assert wm.submit_once(pg, "x", user="other@primadz.com").startswith("hindi")
    b.close()
print("PASS test_webmail_guard")

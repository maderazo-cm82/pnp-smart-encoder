"""Mga popup ng NBI: sunod-sunod na lumalabas (Data Privacy -> Advisory -> Delivery). Dapat NAUNA silang
mapindot bago mag-encode, kahit mabagal lumabas ang susunod. Totoong Chromium, pekeng page (walang totoong NBI)."""
import sys
import time
from pathlib import Path

from playwright.sync_api import sync_playwright

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import nbi_encoder as ne

HTML = """<html><body><input name=first_name>
<div class=modal id=m1 style="display:block"><h4 class=modal-title>DATA PRIVACY CONTENT</h4><button id=b1>I Agree</button></div>
<div class=modal id=m2 style="display:none"><h4 class=modal-title>ADVISORY</h4><button id=b2>Close</button></div>
<div class=modal id=m3 style="display:none"><h4 class=modal-title>NBI Clearance Delivery now available!</h4><button id=b3>Close</button></div>
<div class=modal id=m4 style="display:none"><h4 class=modal-title>SOMETHING ELSE</h4><button id=b4>Close</button></div>
<script>
const show = (id, ms) => setTimeout(() => document.getElementById(id).style.display = 'block', ms);
document.getElementById('b1').onclick = () => { m1.style.display = 'none'; show('m2', 900); };   // mabagal ang susunod
document.getElementById('b2').onclick = () => { m2.style.display = 'none'; show('m3', 900); };
document.getElementById('b3').onclick = () => { m3.style.display = 'none'; window.allClosed = true; };
</script></body></html>"""

logs = []
with sync_playwright() as pw:
    b = pw.chromium.launch()
    page = b.new_page()
    page.set_content(HTML)
    nb = ne.Nbi(page, logs.append)
    t0 = time.time()
    nb.clear_popups()
    took = time.time() - t0
    assert page.evaluate("window.allClosed === true"), "hindi napindot ang lahat ng popup"
    assert not nb.modal_visible()
    assert [l for l in logs if "Popup:" in l] == [
        "Popup: I AGREE | DATA PRIVACY CONTENT", "Popup: CLOSE | ADVISORY", "Popup: CLOSE | NBI Clearance Delivery now available!"], logs
    assert took < 15, took

    # Hindi alam na modal: hindi pinipindot, at hindi rin umaabot sa dulo nang hindi naghihintay (max_seconds)
    page.evaluate("document.getElementById('m4').style.display='block'")
    t0 = time.time()
    nb.clear_popups(quiet=0.5, max_seconds=2)
    assert nb.modal_visible() and 1.8 < time.time() - t0 < 4, "dapat maghintay hanggang max_seconds, hindi pipindot ng hindi kilala"

    # Walang modal: mabilis (quiet lang)
    page.evaluate("document.getElementById('m4').style.display='none'")
    t0 = time.time()
    nb.clear_popups(quiet=0.6, min_wait=0)
    assert time.time() - t0 < 3
    # Default: naghihintay muna (min_wait 3s) kasi may mga popup na lumalabas nang huli pagkatapos mag-load
    t0 = time.time()
    nb.clear_popups(quiet=0.6)
    assert time.time() - t0 >= 3, "dapat maghintay muna ng hindi bababa sa 3s bago sabihing walang popup"
    b.close()
print("OK: nauuna ang pagpindot sa lahat ng popup bago mag-encode")

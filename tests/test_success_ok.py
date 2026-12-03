"""PNP Clearance: ang "Success ... OK" popup ay kusang pinipindot; ang "Are you sure?" at ang may error ay hindi.
Totoong Chromium, pekeng page."""
import sys
from pathlib import Path

from playwright.sync_api import sync_playwright

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import pnp_encoder as pe

def pop(title, text, confirm="OK"):
    return (f'<div class="swal2-container"><div class="swal2-popup" style="display:block">'
            f'<h2 class="swal2-title">{title}</h2><div class="swal2-html-container">{text}</div>'
            f'<button class="swal2-confirm" onclick="this.closest(\'.swal2-container\').remove(); window.clicked=(window.clicked||0)+1">{confirm}</button>'
            f'</div></div>')

with sync_playwright() as pw:
    b = pw.chromium.launch()
    page = b.new_page()

    # 1. Success (galing sa totoong screenshot)
    page.set_content("<html><body><button>SAVE PROFILE</button>" + pop("Success", "Applicant Profile Successfully Updated!") + "</body></html>")
    got = pe.dismiss_success_ok(page)
    assert got and "Successfully Updated" in got, got
    assert page.evaluate("window.clicked") == 1
    assert page.locator(".swal2-popup").count() == 0
    assert pe.dismiss_success_ok(page) is None  # wala nang popup

    # 2. "Are you sure?" ay hindi pinipindot
    page.set_content("<html><body>" + pop("Are you sure?", "Save appointment?", "Save") + "</body></html>")
    assert pe.dismiss_success_ok(page) is None
    assert page.locator(".swal2-popup").count() == 1

    # 3. May error (kahit may "success" sa teksto) ay hindi pinipindot
    page.set_content("<html><body>" + pop("Error", "Registration failed. Email already exists.") + "</body></html>")
    assert pe.dismiss_success_ok(page) is None
    page.set_content("<html><body>" + pop("Success", "Saved but invalid mobile number") + "</body></html>")
    assert pe.dismiss_success_ok(page) is None
    assert page.locator(".swal2-popup").count() == 1

    # 4. Ang click_visible ay hindi na natatabunan: Success popup sa ibabaw ng SAVE PROFILE button
    page.set_content("""<html><body><button id=sp onclick="window.saved=1">SAVE PROFILE</button>
      <div id=cover style="position:fixed;inset:0;background:rgba(0,0,0,.4)"></div>""" + pop("Success", "Applicant Profile Successfully Updated!") +
      "<script>document.querySelector('.swal2-confirm').addEventListener('click',()=>document.getElementById('cover').remove())</script></body></html>")
    enc = pe.Encoder.__new__(pe.Encoder)
    enc.take_action = lambda p: None
    pe.STOP_EVENT.clear()
    enc.click_visible(page, enc.btn(page, r"^\s*save profile\s*$"), 8, "SAVE PROFILE")
    assert page.evaluate("window.saved === 1"), "hindi napindot ang SAVE PROFILE"
    b.close()
print("OK")

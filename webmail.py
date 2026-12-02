"""Hostinger webmail (webmail.hostinger.com) para sa catch-all na all.mail@primadz.com.

Ginagamit sa pag-reset ng password ng PNP (Forgot Password) at puwede rin sa NBI activation.
Hindi alam ang eksaktong HTML ng webmail, kaya hinahanap ang mga field ayon sa karaniwang ayos
(password field, "Search mail", subject ng email, link sa loob ng email na maaaring nasa iframe).
Ang password ay hindi kailanman ini-log.
"""
from __future__ import annotations

import re
import time

WEBMAIL_URL = "https://webmail.hostinger.com/"
WEBMAIL_USER = "all.mail@primadz.com"


def _frames(page):
    return [page.main_frame] + [f for f in page.frames if f is not page.main_frame]


def all_text(page) -> str:
    out = []
    for fr in _frames(page):
        try:
            out.append(fr.locator("body").inner_text(timeout=2000) or "")
        except Exception:
            continue
    return "\n".join(out)


def login(page, password: str, user: str = WEBMAIL_USER, timeout: float = 60) -> bool:
    """Nagla-login kapag may login form; True kapag nasa inbox na (may Search o listahan ng email)."""
    if WEBMAIL_URL.split("//")[1].split("/")[0] not in (page.url or ""):
        page.goto(WEBMAIL_URL, wait_until="commit", timeout=60000)
    end = time.time() + timeout
    submitted = False
    while time.time() < end:
        pw = page.locator("input[type=password]:visible")
        if pw.count() and not submitted:
            u = page.locator("input[type=email]:visible, input[name*=user i]:visible, input[name*=email i]:visible, "
                             "input[name*=login i]:visible").first
            if u.count():
                u.fill(user)
            pw.first.fill(password)
            btn = page.locator("button[type=submit]:visible, input[type=submit]:visible").or_(
                page.get_by_role("button", name=re.compile(r"^(log ?in|sign ?in|continue)$", re.I))).first
            if btn.count():
                btn.click()
            else:
                pw.first.press("Enter")
            submitted = True
        elif search_box(page) is not None:
            return True
        page.wait_for_timeout(700)
    return search_box(page) is not None


def search_box(page):
    for fr in _frames(page):
        box = fr.locator("input[type=search]:visible, input[placeholder*=search i]:visible, "
                         "input[aria-label*=search i]:visible, input[name*=search i]:visible").first
        try:
            if box.count():
                return box
        except Exception:
            continue
    return None


def search(page, query: str) -> bool:
    box = search_box(page)
    if box is None:
        return False
    box.fill(query)
    box.press("Enter")
    page.wait_for_timeout(1500)
    return True


def open_message(page, subject: re.Pattern, timeout: float = 20) -> bool:
    """Binubuksan ang pinakabagong email na may ganitong text (subject o preview)."""
    end = time.time() + timeout
    while time.time() < end:
        for fr in _frames(page):
            try:
                m = fr.get_by_text(subject)
                if m.count():
                    m.first.click()
                    page.wait_for_timeout(1500)
                    return True
            except Exception:
                continue
        page.wait_for_timeout(700)
    return False


def find_link(page, text: re.Pattern, timeout: float = 15) -> str | None:
    """URL ng link sa loob ng bukas na email (hal. "Click here to change your password")."""
    from urllib.parse import urljoin
    end = time.time() + timeout
    while time.time() < end:
        for fr in _frames(page):
            try:
                a = fr.locator("a").filter(has_text=text)
                if a.count():
                    href = a.first.get_attribute("href") or ""
                    if href and not href.lower().startswith(("javascript:", "#")):
                        return urljoin(fr.url, href)
            except Exception:
                continue
        page.wait_for_timeout(700)
    return None


def norm_name(s: str) -> str:
    return re.sub(r"[^A-Z]", "", (s or "").upper().replace("Ñ", "N"))

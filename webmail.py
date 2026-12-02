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


# Mga error sa login ng webmail: kapag lumabas, HUMINTO agad (huwag ulitin; nagla-lock ang Hostinger)
LOGIN_ERROR_RE = re.compile(
    r"mailbox is suspended|contact your email administrator|too many|try again later|temporarily|"
    r"captcha|verify you are human|invalid (credentials|username|password|email|login)|"
    r"incorrect (password|username|email)|authentication failed|wrong password|login failed",
    re.I,
)
COOLDOWN_SECONDS = 30 * 60  # pagkatapos pumalya ang login: walang login sa PC na ito nang 30 minuto
POST_SUBMIT_SECONDS = 12    # kapag nandiyan pa ang password field pagkalipas nito: pumalya ang login
_GUARD_FILE = None


def _guard_file():
    import tempfile
    from pathlib import Path
    return Path(tempfile.gettempdir()) / "primadz_webmail_guard.json"


def blocked_reason() -> str:
    """May naunang pumalyang login sa PC na ito (sa loob ng 30 minuto)? Ibinabalik ang dahilan, o ''."""
    import json
    try:
        d = json.loads(_guard_file().read_text(encoding="utf-8"))
        if time.time() < float(d.get("until", 0)):
            mins = int((float(d["until"]) - time.time()) // 60) + 1
            return f"{d.get('reason', 'pumalyang login')} (maghintay ng {mins} minuto, o mag-login nang mano-mano)"
    except Exception:
        pass
    return ""


def _trip(reason: str):
    import json
    try:
        _guard_file().write_text(json.dumps({"reason": reason[:120], "until": time.time() + COOLDOWN_SECONDS}),
                                 encoding="utf-8")
    except Exception:
        pass


def clear_guard():
    try:
        _guard_file().unlink()
    except Exception:
        pass


def login_error(page) -> str:
    """Text ng error sa login (hal. "Access to this mailbox is suspended..."), o '' kapag wala."""
    m = LOGIN_ERROR_RE.search(all_text(page) or "")
    return m.group(0) if m else ""


def _user_field(page):
    return page.locator("input[type=email]:visible, input[name*=user i]:visible, input[name*=email i]:visible, "
                        "input[name*=login i]:visible").first


def submit_once(page, password: str, user: str = WEBMAIL_USER) -> str:
    """ISANG beses lang nagla-login. Ibinabalik: 'submitted', o ang dahilan kung bakit hindi nag-login."""
    if user.strip().lower() != WEBMAIL_USER:
        return f"hindi {WEBMAIL_USER} ang username"
    if not password:
        return "walang password"
    why = blocked_reason()
    if why:
        return why
    err = login_error(page)
    if err:
        _trip(err)
        return err
    pw = page.locator("input[type=password]:visible")
    u = _user_field(page)
    if not pw.count():
        return "walang login form"
    if not u.count():
        return "walang username field (hindi magla-login para hindi magamit ang ibang email na naka-save)"
    u.fill("")
    u.fill(WEBMAIL_USER)
    try:
        if (u.input_value() or "").strip().lower() != WEBMAIL_USER:
            return "hindi mailagay ang username"
    except Exception:
        pass
    pw.first.fill(password)
    btn = page.locator("button[type=submit]:visible, input[type=submit]:visible").or_(
        page.get_by_role("button", name=re.compile(r"^(log ?in|sign ?in|continue)$", re.I))).first
    if btn.count():
        btn.click()
    else:
        pw.first.press("Enter")
    return "submitted"


def login(page, password: str, user: str = WEBMAIL_USER, timeout: float = 60) -> bool:
    """Nagla-login nang ISANG beses lang. True kapag nasa inbox na. Kapag pumalya (error, o nandiyan pa ang
    password field pagkalipas ng ilang segundo): huminto agad at walang login sa PC na ito nang 30 minuto."""
    global LAST_ERROR
    LAST_ERROR = ""
    if WEBMAIL_URL.split("//")[1].split("/")[0] not in (page.url or ""):
        page.goto(WEBMAIL_URL, wait_until="commit", timeout=60000)
    # Naka-login na (naaalala ng Chrome profile)? Huwag nang mag-login.
    end = time.time() + 10
    while time.time() < end:
        if search_box(page) is not None:
            clear_guard()
            return True
        if page.locator("input[type=password]:visible").count():
            break
        page.wait_for_timeout(500)
    res = submit_once(page, password, user)
    if res != "submitted":
        LAST_ERROR = res
        return False
    at = time.time()
    end = time.time() + timeout
    while time.time() < end:
        if search_box(page) is not None:
            clear_guard()
            return True
        err = login_error(page)
        if err or (time.time() - at > POST_SUBMIT_SECONDS and page.locator("input[type=password]:visible").count()):
            LAST_ERROR = err or "pumalya ang login (nandiyan pa ang password field)"
            _trip(LAST_ERROR)
            return False
        page.wait_for_timeout(700)
    LAST_ERROR = "hindi nakapasok sa inbox"
    return False


LAST_ERROR = ""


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

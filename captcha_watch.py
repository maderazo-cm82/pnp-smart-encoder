"""CAPTCHA na may tao (human in the loop): kapag may CAPTCHA, HUMIHINTO ang program, inaalerto ang encoder
(tunog, kumikislap na title, inuuna ang window, pulang panel at pulang kahon sa paligid ng CAPTCHA), at hinihintay
na ang ENCODER mismo ang sumagot. Pagkasagot, kusang tumutuloy ang program.

HINDI sinasagutan, nilalaktawan o ipinapasa sa ibang serbisyo ng program ang CAPTCHA. Walang extension (hal. Buster)
at walang auto-solve: tinitingnan lang kung may CAPTCHA at kung nasagot na.

Kilala: Google reCAPTCHA (v2 at Enterprise, checkbox at image challenge), hCaptcha, Cloudflare Turnstile at ang
buong-pahinang "Verify you are human / Just a moment..." ng Cloudflare. Ang invisible reCAPTCHA (v3, badge lang
sa sulok) ay hindi binibilang: walang kailangang gawin ang tao roon.
"""
from __future__ import annotations

import subprocess
import sys
import threading
import time

TITLE_MARK = "⚠ CAPTCHA -"
REMIND_EVERY = 30.0   # segundo: paalala (tunog) habang hindi pa nasasagot
MAX_REMINDERS = 10    # pagkatapos nito: kislap ng title at panel na lang (walang tunog)
CHECK_EVERY = 1.5     # segundo: gaano kadalas tinitingnan ang page sa mga hakbang na automatic

# Sa loob ng page. Ibinabalik: {kind, solved, challenge, interstitial, needs} o null kapag walang CAPTCHA.
#   needs = kailangan ng tao ngayon (may CAPTCHA na hindi pa nasasagot, bukas ang image challenge, o
#           buong-pahina ng Cloudflare). Wala itong kini-click: tinitingnan lang.
# Kapag mark=true: may pulang kahon sa paligid ng CAPTCHA at "⚠ CAPTCHA - " sa title; kapag false: inaalis.
CAPTCHA_JS = r"""
(mark) => {
  const MARK = '⚠ CAPTCHA -';  // walang space sa dulo: tinatanggal ng browser kapag blangko ang title
  const shown = el => {
    if (!el) return false;
    const r = el.getBoundingClientRect();
    if (r.width < 8 || r.height < 8) return false;
    if (r.bottom < -50 || r.right < -50 || r.top > innerHeight + 2000) return false;
    const cs = getComputedStyle(el);
    return cs.visibility !== 'hidden' && cs.display !== 'none' && parseFloat(cs.opacity || '1') > 0.05;
  };
  const frames = [...document.querySelectorAll('iframe')];
  const src = f => (f.getAttribute('src') || '');
  const val = sel => [...document.querySelectorAll(sel)].some(e => (e.value || '').trim().length > 0);
  let kind = null, solved = false, challenge = false, widget = null;

  const rcAnchor = frames.filter(f => /\/recaptcha\/(api2|enterprise)\/anchor/.test(src(f)) && !/size=invisible/.test(src(f)) && shown(f));
  const rcChallenge = frames.filter(f => /\/recaptcha\/(api2|enterprise)\/bframe/.test(src(f)) && shown(f));
  const hcBox = frames.filter(f => /hcaptcha\.com/.test(src(f)) && /frame=checkbox/.test(src(f)) && shown(f));
  const hcChallenge = frames.filter(f => /hcaptcha\.com/.test(src(f)) && /frame=challenge/.test(src(f)) && shown(f));
  const ts = frames.filter(f => /challenges\.cloudflare\.com/.test(src(f)) && shown(f));

  if (rcAnchor.length || rcChallenge.length) {
    kind = 'reCAPTCHA';
    solved = val('textarea[name="g-recaptcha-response"], textarea.g-recaptcha-response');
    challenge = rcChallenge.length > 0;
    widget = rcAnchor[0] || rcChallenge[0];
  } else if (hcBox.length || hcChallenge.length) {
    kind = 'hCaptcha';
    solved = val('textarea[name="h-captcha-response"], textarea[name="g-recaptcha-response"]');
    challenge = hcChallenge.length > 0;
    widget = hcBox[0] || hcChallenge[0];
  } else if (ts.length) {
    kind = 'Cloudflare';
    solved = val('input[name="cf-turnstile-response"]');
    widget = ts[0];
  }
  const body = ((document.body && document.body.innerText) || '').slice(0, 3000);
  const title = document.title.startsWith(MARK) ? document.title.slice(MARK.length).trim() : document.title;
  const interstitial = !!document.querySelector('#challenge-form, #challenge-stage, #cf-challenge-running')
    || /^just a moment/i.test(title)
    || (/verify (that )?you are (a )?human|checking (if the site connection is secure|your browser)/i.test(body)
        && !!document.querySelector('script[src*="challenge-platform"], iframe[src*="challenges.cloudflare.com"]'));
  if (interstitial && !kind) kind = 'Cloudflare';
  if (!kind) {
    if (document.title.startsWith(MARK)) document.title = title;
    return null;
  }
  const needs = interstitial ? !solved : (challenge || !solved);

  // Pulang kahon sa paligid ng CAPTCHA (hindi ito kini-click; para lang makita agad ng encoder)
  const OUT = '__pnpCaptchaOutline';
  const old = window[OUT];
  if (mark && needs && widget) {
    const box = widget.parentElement || widget;
    if (old && old !== box) { old.style.outline = ''; old.style.outlineOffset = ''; }
    box.style.outline = '4px solid #E00000';
    box.style.outlineOffset = '4px';
    window[OUT] = box;
    if (!window.__pnpCaptchaScrolled) {
      try { box.scrollIntoView({block: 'center'}); } catch (e) {}
      window.__pnpCaptchaScrolled = true;
    }
  } else if (old) {
    old.style.outline = ''; old.style.outlineOffset = '';
    window[OUT] = null; window.__pnpCaptchaScrolled = false;
  }
  if (mark && needs) { if (!document.title.startsWith(MARK)) document.title = MARK + ' ' + title; }
  else if (document.title.startsWith(MARK)) document.title = title;
  return {kind, solved, challenge, interstitial, needs};
}
"""


def check(page, mark: bool = False) -> dict | None:
    """Tingnan ang page (at hindi nagki-click). None = walang CAPTCHA o hindi mabasa ang page."""
    try:
        if page is None or page.is_closed():
            return None
        return page.evaluate(CAPTCHA_JS, bool(mark))
    except Exception:
        return None  # nagna-navigate pa ang page


def describe(st: dict | None) -> str:
    if not st:
        return ""
    if st.get("interstitial"):
        return "Cloudflare: Verify you are human"
    if st.get("challenge"):
        return f"{st.get('kind')}: picture challenge"
    return f"{st.get('kind')}: I'm not a robot"


def banner_html(st: dict | None) -> str:
    """Pulang bahagi sa itaas ng panel habang naghihintay ng CAPTCHA (English ang text sa screen)."""
    what = describe(st)
    return ("<div style='background:#C00000;color:#fff;padding:8px;border-radius:6px;margin-bottom:6px;"
            "font-size:15px'><b>⚠ CAPTCHA - your turn</b><br>"
            f"{what}. Click it and answer it yourself (it has a red box). "
            "The program waits and continues by itself once it is solved.</div>")


# ---------------------------------------------------------------------------
# Alerto: tunog + inuuna ang window
# ---------------------------------------------------------------------------
def _beep(times: int = 3):
    def run():
        try:
            if sys.platform == "win32":
                import winsound
                for _ in range(times):
                    winsound.Beep(1200, 220)
                    time.sleep(0.12)
            elif sys.platform == "darwin":
                for _ in range(max(1, times - 1)):
                    subprocess.run(["afplay", "/System/Library/Sounds/Glass.aiff"], timeout=5,
                                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            else:
                for _ in range(times):
                    sys.stdout.write("\a")
                    sys.stdout.flush()
                    time.sleep(0.3)
        except Exception:
            pass
    threading.Thread(target=run, daemon=True).start()


def _raise_windows(title_part: str) -> bool:
    """Windows: hanapin ang window na may '⚠ CAPTCHA' sa title, i-restore at iuna (may Alt trick para payagan
    ng Windows ang SetForegroundWindow), at pakislapin sa taskbar."""
    try:
        import ctypes
        from ctypes import wintypes
        user32 = ctypes.windll.user32
        found = []

        @ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)
        def enum(hwnd, _):
            n = user32.GetWindowTextLengthW(hwnd)
            if n and user32.IsWindowVisible(hwnd):
                buf = ctypes.create_unicode_buffer(n + 1)
                user32.GetWindowTextW(hwnd, buf, n + 1)
                if title_part in buf.value:
                    found.append(hwnd)
            return True

        user32.EnumWindows(enum, 0)
        if not found:
            return False
        hwnd = found[0]
        if user32.IsIconic(hwnd):
            user32.ShowWindow(hwnd, 9)  # SW_RESTORE
        VK_MENU, KEYUP = 0x12, 0x0002
        user32.keybd_event(VK_MENU, 0, 0, 0)
        user32.keybd_event(VK_MENU, 0, KEYUP, 0)
        user32.SetWindowPos(hwnd, -1, 0, 0, 0, 0, 0x0001 | 0x0002)  # TOPMOST, NOSIZE|NOMOVE
        user32.SetWindowPos(hwnd, -2, 0, 0, 0, 0, 0x0001 | 0x0002)  # NOTOPMOST
        user32.SetForegroundWindow(hwnd)

        class FLASHWINFO(ctypes.Structure):
            _fields_ = [("cbSize", wintypes.UINT), ("hwnd", wintypes.HWND), ("dwFlags", wintypes.DWORD),
                        ("uCount", wintypes.UINT), ("dwTimeout", wintypes.DWORD)]
        fi = FLASHWINFO(ctypes.sizeof(FLASHWINFO), hwnd, 0x3 | 0xC, 0, 0)  # ALL | TIMERNOFG
        user32.FlashWindowEx(ctypes.byref(fi))
        return True
    except Exception:
        return False


def bring_to_front(page) -> None:
    """Inuuna ang tab at window ng CAPTCHA (hindi nagki-click sa page)."""
    try:
        page.bring_to_front()
    except Exception:
        pass
    try:  # naka-minimize: ibalik (CDP, gumagana sa Windows at Mac)
        cdp = page.context.new_cdp_session(page)
        try:
            win = cdp.send("Browser.getWindowForTarget")["windowId"]
            st = cdp.send("Browser.getWindowBounds", {"windowId": win}).get("bounds", {}).get("windowState")
            if st == "minimized":
                cdp.send("Browser.setWindowBounds", {"windowId": win, "bounds": {"windowState": "normal"}})
        finally:
            cdp.detach()
    except Exception:
        pass
    if sys.platform == "win32":
        time.sleep(0.2)  # hintayin ang bagong title ("⚠ CAPTCHA - ...")
        _raise_windows(TITLE_MARK.strip())
    elif sys.platform == "darwin":
        try:
            name = (page.context.browser.browser_type.name if page.context.browser else "")
        except Exception:
            name = ""
        apps = ["Google Chrome for Testing", "Chromium", "Google Chrome"] if name == "chromium" else ["Google Chrome"]
        for app in apps:
            try:
                r = subprocess.run(["osascript", "-e", f'if application "{app}" is running then '
                                    f'tell application "{app}" to activate'], timeout=5,
                                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
                if r.returncode == 0:
                    break
            except Exception:
                break


def alert(page, first: bool = True) -> None:
    """Unang alerto: iuna ang window + 3 tunog. Paalala: 1 tunog lang (hindi na inaagaw ang window)."""
    if first:
        bring_to_front(page)
        _beep(3)
    else:
        _beep(1)


class Watch:
    """Bantay sa isang page. Tawagin ang poll() nang paulit-ulit (sa loob ng mga loop ng program).
    Ibinabalik ang status kapag kailangan ng tao, None kapag wala/nasagot na."""

    def __init__(self, log=print):
        self.log = log
        self.active = False   # may hinihintay na CAPTCHA ngayon
        self.since = 0.0
        self.last_alert = 0.0
        self.reminders = 0
        self.last_check = 0.0
        self.last_state: dict | None = None
        self.solved_count = 0  # ilang beses nang nasagot (para sa "kusang tumuloy" pagkatapos)

    def poll(self, page, force: bool = False) -> dict | None:
        now = time.time()
        if not force and not self.active and now - self.last_check < CHECK_EVERY:
            return None
        self.last_check = now
        st = check(page, mark=True)
        needs = bool(st and st.get("needs"))
        if needs and not self.active:
            self.active, self.since, self.last_alert, self.reminders = True, now, now, 0
            self.log(f"CAPTCHA: {describe(st)} - waiting for the encoder")
            alert(page, first=True)
        elif needs and now - self.last_alert >= REMIND_EVERY and self.reminders < MAX_REMINDERS:
            self.last_alert, self.reminders = now, self.reminders + 1
            alert(page, first=False)
        elif not needs and self.active:
            self.active = False
            self.solved_count += 1
            self.log(f"CAPTCHA: solved by the encoder after {int(now - self.since)}s - continuing")
        self.last_state = st if needs else None
        return self.last_state

    def wait(self, page, show_panel, keepalive=None, should_stop=None, poll: float = 0.7, blocking=None) -> float:
        """Kapag may CAPTCHA: HUMINTO rito hanggang masagot ng encoder. Ibinabalik kung ilang segundo naghintay
        (0 kapag walang CAPTCHA). show_panel(status) = ipakita ang panel; keepalive() = heartbeat sa ERP;
        should_stop() = itaas ang exception kapag pinindot ang STOP o isinara ang browser.
        blocking(status) = kailan humihinto (default: habang kailangan ng tao)."""
        blocking = blocking or (lambda _st: True)
        st = self.poll(page, force=True)
        if not st or not blocking(st):
            return 0.0
        start = last_ka = time.time()
        while st:
            if should_stop:
                should_stop()
            try:
                show_panel(st)
            except Exception:
                pass
            if keepalive and time.time() - last_ka > 30:
                try:
                    keepalive()
                except Exception:
                    pass
                last_ka = time.time()
            time.sleep(poll)
            st = self.poll(page, force=True)
            if st and not blocking(st):
                break
        time.sleep(0.8)  # hayaang tapusin ng site ang pagsagot (hal. nagsasara ang challenge)
        return time.time() - start

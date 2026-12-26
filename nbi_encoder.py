"""
NBI Clearance Smart Encoder (clearance.nbi.gov.ph)
==================================================
Kinukuha sa ERP ang client na **NPC + NBI** (pagkatapos matapos ang PNP sa parehong PC) at
pinupunan ang NBI: register, profile, NBI branch, hanggang sa QR / Reference # ng GCash.

Mga patakaran (desisyon ni Christian, 2026-12-02; docs/nbi-flow.md):
- **Naka-install na Google Chrome** ang ginagamit (pumapasa roon ang reCAPTCHA).
- Automatic ang mga popup (I AGREE, Close, AGREE, Not now), **maliban sa PROFILE PREVIEW** (encoder ang SUBMIT).
- Ang ENCODER ang sumasagot ng reCAPTCHA at naglalagay ng OTP (SMS).
- Activation link: galing sa ERP; webmail ang backup (tingnan ang Nbi.watch_activation).
- GCash + Proceed lang ang pinipindot ng program para lumabas ang QR / Reference #. **Hindi kailanman
  nagbabayad ang program.** Ang encoder ang magbabayad sa GCash app, tapos pipindot ng **PAID**.
- Ang eksaktong value ng bawat field ay galing sa ERP (nbiForm), ayon sa src/utils/pnpNbi.ts.

Kusang binubuksan ng run.bat / run.command (hiwalay na window). Bubukas lang ang Chrome kapag may NBI.
"""
from __future__ import annotations

import re
import sys
import time
from datetime import datetime
from pathlib import Path

import captcha_watch
import work_hint
from pnp_encoder import PANEL_JS, PANEL_LOGO, VERSION, PendingResults, esc, http_json, load_config, post_result, with_sandbox

SITE = "https://clearance.nbi.gov.ph"
POLL_SECONDS = 6
IDLE_CLOSE_SECONDS = 30  # isinasara ang Chrome kapag wala nang NBI na nakapila
LOCK_NAME = "nbi.lock"
WEBMAIL = "https://webmail.hostinger.com/"
WEBMAIL_USER = "online@primadz.com"  # catch-all: dito pumapasok ang activation email ng lahat ng client
# Ang activation link ay galing sa ERP (binabasa nito ang online@). Kapag matagal ang email, sabay na ang webmail.
ERP_LINK_POLL_SECONDS = 1.5
ERP_LINK_WEBMAIL_AFTER_SECONDS = 10  # wala pang link: buksan na rin ang webmail, tuloy pa rin ang tanong sa ERP
ERP_LINK_GIVE_UP_SECONDS = 180       # titigil na sa pagtatanong sa ERP
ERP_LINK_OPEN_SECONDS = 20           # nabuksan ang link pero walang "success=1": webmail
ACTIVATION_LINK_RE = re.compile(
    r"https://([a-z0-9-]+\.)*(nbi-clearance\.(io|com)|clearance\.nbi\.gov\.ph)/([^?#]*/)?activate/", re.I)
ACTIVATION_RE = re.compile(r"ACTIVATION LINK|ACCOUNT ACTIVATION", re.I)


class StopAll(Exception):
    pass


BUSY: set = set()  # mga NBI client na ginagawa ngayon sa PC na ito
# Side by side: itinatakda ng pnp_encoder. PNP_OPEN = ilang PNP (NPC) Chromium ang bukas ngayon.
# Kapag may bukas na NPC: ang NBI ay sa KALIWANG kalahati (ang NPC ay nasa kanan); kapag wala: maximized.
SIDE_BY_SIDE = True
PNP_OPEN = 0
_ARRANGED: dict = {}  # id(context) -> "left" | "max" (huling ginawa)


def arrange_window(page, slot: int = 0) -> None:
    """Inaayos ang NBI window ayon sa kung may bukas na NPC (sa parehong thread ng page lang tinatawag)."""
    try:
        if page is None or page.is_closed():
            return
        want = "left" if (SIDE_BY_SIDE and PNP_OPEN > 0) else "max"
        key = id(page.context)
        if _ARRANGED.get(key) == want:
            return
        cdp = page.context.new_cdp_session(page)
        try:
            win = cdp.send("Browser.getWindowForTarget")["windowId"]
            if want == "max":
                cdp.send("Browser.setWindowBounds", {"windowId": win, "bounds": {"windowState": "maximized"}})
            else:
                from pnp_encoder import screen_size
                w, h = screen_size()
                off = 40 * max(0, slot)
                cdp.send("Browser.setWindowBounds", {"windowId": win, "bounds": {"windowState": "normal"}})
                cdp.send("Browser.setWindowBounds", {"windowId": win, "bounds": {
                    "left": off, "top": off, "width": max(600, w // 2 - off), "height": max(500, h - off)}})
        finally:
            try:
                cdp.detach()
            except Exception:
                pass
        _ARRANGED[key] = want
    except Exception:
        pass  # hindi kritikal: mananatili lang ang dating laki ng window


# ---------------------------------------------------------------------------
# Data (walang browser, may test)
# ---------------------------------------------------------------------------
def _norm(s: str) -> str:
    return re.sub(r"[^A-Z0-9]", "", str(s or "").upper())


def choose_option(options: list[tuple[str, str]], want: str) -> str | None:
    """Value ng <option> na tugma sa gusto (value o text, hindi pansin ang laki ng titik at bantas)."""
    w = _norm(want)
    if not w:
        return None
    for value, text in options:
        if _norm(value) == w or _norm(text) == w:
            return value
    return None


def branch_pick(option_texts: list[str], wanted: str) -> int | None:
    """Index ng NBI branch na pipiliin: eksaktong pangalan (unang linya ng option), o ang nag-iisang lumabas."""
    names = [t.strip().splitlines()[0].strip() if t.strip() else "" for t in option_texts]
    exact = [i for i, n in enumerate(names) if _norm(n) == _norm(wanted)]
    if len(exact) == 1:
        return exact[0]
    if len(names) == 1 and names[0]:
        return 0
    return None


# Mga field ng /profile: (name=, uri, key sa nbiForm). Ang naka-lock (abo) ay nilalaktawan.
PROFILE_FIELDS: list[tuple[str, str, str]] = [
    ("mname", "text", "middleName"),
    ("civil_status", "select", "civilStatusProfile"),
    ("bplace", "text", "birthPlace"),
    ("citizenship", "select", "citizenship"),
    ("address", "text", "address"),
    ("mobile", "text", "mobile"),
    ("husband_surname", "text", "husbandSurname"),
    ("spouse_name", "text", "spouseName"),
    ("spouse_bplace", "text", "spouseBirthPlace"),
    ("father_name", "text", "fatherName"),
    ("father_bplace", "text", "fatherBirthPlace"),
    ("mother_name", "text", "motherName"),
    ("mother_bplace", "text", "motherBirthPlace"),
    ("education", "select", "education"),
    ("occupation", "text", "occupation"),
    ("religion", "select", "religion"),
    ("height", "text", "height"),
    ("weight", "text", "weight"),
    ("complexion", "select", "complexion"),
]


def profile_plan(form: dict) -> list[tuple[str, str, str]]:
    plan = []
    for name, kind, key in PROFILE_FIELDS:
        val = str(form.get(key) or "").strip()
        if name == "mname" and not val:
            val = "NA"  # "(Type NA if no Middle Name)"
        if not val:
            continue
        plan.append((name, kind, val))
    return plan


def register_plan(form: dict) -> list[tuple[str, str, str]]:
    bd = str(form.get("birthDate") or "")
    return [
        ("gender", "select", form.get("gender") or ""),
        ("civil_status", "select", form.get("civilStatusRegister") or ""),
        ("birth_date_year", "select", bd[:4]),
        ("birth_date_month", "select", bd[5:7]),
        ("birth_date_day", "select", bd[8:10]),
        ("first_name", "text", form.get("firstName") or ""),
        ("middle_name", "text", form.get("middleName") or ""),
        ("last_name", "text", form.get("lastName") or ""),
        # Babaeng may asawa / dating may asawa: lumalabas pagkapili ng Gender + Civil Status
        ("husband_last_name", "text", form.get("husbandLastName") or ""),
        ("mobile", "text", form.get("mobile") or ""),
        ("email", "text", form.get("email") or ""),
    ]


REF_RE = re.compile(r"REFERENCE\s*(?:NUMBER|NO\.?|#)\s*[:\-]?\s*([A-Z0-9]{6,14})", re.I)


def find_reference(text: str) -> str | None:
    m = REF_RE.search(text or "")
    return m.group(1).upper() if m else None


def summary_html(item: dict) -> str:
    f = item.get("nbiForm") or {}
    rows = [
        ("Name", f"{f.get('firstName', '')} {f.get('middleName', '')} {f.get('lastName', '')}"),
        ("Email", f.get("email")), ("Mobile", f.get("mobile")), ("Birth Place", f.get("birthPlace")),
        ("Address", f.get("address")), ("Father", f"{f.get('fatherName')} / {f.get('fatherBirthPlace')}"),
        ("Mother", f"{f.get('motherName')} / {f.get('motherBirthPlace')}"),
        ("Occupation", f.get("occupation")), ("NBI Branch", f.get("branch")),
    ]
    if f.get("spouseName"):
        rows.insert(6, ("Spouse", f"{f.get('spouseName')} / {f.get('spouseBirthPlace')}"))
    return "<table style='font-size:12px'>" + "".join(
        f"<tr><td style='color:#555;padding-right:6px'>{esc(k)}</td><td><b>{esc(v)}</b></td></tr>" for k, v in rows
    ) + "</table>"


class NbiQueue:
    def __init__(self, base: str, token: str, runner_id: str, branch: str = "", machine_id: str = ""):
        self.machine_id = machine_id
        self.base = base.rstrip("/")
        self.token = token
        self.runner_id = runner_id
        self.branch = branch

    def claim(self, exclude: list | None = None) -> dict | None:
        r = http_json("POST", f"{self.base}/api/pnp-runner/nbi/claim", self.token,
                      {"runnerId": self.runner_id, "machineId": self.machine_id, "branch": self.branch,
                       "excludeIds": list(exclude or [])})
        return r.get("item")

    # Mga NBI update na hindi naitala (mabagal o offline ang ERP): ipinapadala ulit, hindi nawawala.
    pending = PendingResults(Path(__file__).resolve().parent / "logs" / "pending-nbi-results.json")

    def result(self, item_id: str, stage: str, remarks: str = "") -> bool:
        """Hindi nag-e-error: kapag hindi maabot ang ERP, ise-save at ipapadala ulit (flush_pending)."""
        return post_result(f"{self.base}/api/pnp-runner/nbi/result", self.token,
                           {"id": item_id, "runnerId": self.runner_id, "stage": stage, "remarks": remarks},
                           label=f"NBI {item_id} -> {stage}", pending=self.pending)

    def flush_pending(self) -> int:
        return self.pending.flush(self.token)

    def activation_link(self, item_id: str) -> str:
        """Activation link ng client mula sa ERP, o "" kapag wala pang email. RuntimeError kapag hindi maibigay ng ERP."""
        r = http_json("POST", f"{self.base}/api/pnp-runner/nbi/activation-link", self.token,
                      {"id": item_id, "runnerId": self.runner_id, "machineId": self.machine_id})
        return str(r.get("link") or "")


# ---------------------------------------------------------------------------
# Browser
# ---------------------------------------------------------------------------
# Mga popup na pinipindot ng program, ayon sa TITLE ng modal (galing sa trial, tools/nbi_trial.py).
# HINDI kasama: PROFILE PREVIEW (SUBMIT), "A REMINDER" ng GCash (Proceed: program lang kapag oras na),
# Payment (Accept), CHANGE PASSWORD, DECLINE.
AUTO_MODAL_JS = r"""
() => {
  const RULES = [
    {btn: 'I AGREE', title: /DATA PRIVACY/i},
    {btn: 'CLOSE', title: /ADVISORY/i},
    {btn: 'CLOSE', title: /DELIVERY NOW AVAILABLE/i},
    {btn: 'AGREE', title: /TERMS/i},
    {btn: 'CLOSE', title: /IMPORTANT REMINDER/i},
  ];
  const vis = el => !!(el.offsetWidth || el.offsetHeight || el.getClientRects().length);
  const modals = [...document.querySelectorAll('.modal, [role=dialog], .modal-dialog, .swal2-popup')].filter(vis);
  for (const m of modals) {
    if (m.closest('#pnp-enc-panel')) continue;
    const title = ((m.querySelector('h1,h2,h3,h4,h5,.modal-title') || {}).innerText || '').trim();
    for (const b of m.querySelectorAll('button, a')) {
      const t = (b.innerText || '').trim().toUpperCase();
      if (RULES.some(r => r.btn === t && r.title.test(title)) && vis(b) && !b.disabled) {
        b.click();
        return t + ' | ' + title.slice(0, 60);
      }
    }
  }
  for (const b of document.querySelectorAll('button, a, span, div')) {
    if (b.closest('#pnp-enc-panel')) continue;
    if (b.children.length === 0 && (b.innerText || '').trim().toUpperCase() === 'NOT NOW' && vis(b)) {
      b.click();
      return 'NOT NOW | Update your password';
    }
  }
  return null;
}
"""

# Pindutin ang button na eksaktong ganito ang text, sa loob ng modal na may ganitong title (o kahit saan).
CLICK_JS = r"""
([txt, titleRe]) => {
  const vis = el => !!(el.offsetWidth || el.offsetHeight || el.getClientRects().length);
  const want = txt.trim().toUpperCase();
  let roots = [document];
  if (titleRe) {
    const re = new RegExp(titleRe, 'i');
    roots = [...document.querySelectorAll('.modal, [role=dialog], .modal-dialog')].filter(vis)
      .filter(m => re.test(((m.querySelector('h1,h2,h3,h4,h5,.modal-title') || {}).innerText || '')));
  }
  for (const r of roots) {
    for (const b of r.querySelectorAll('button, a, [role=button], label, span, div')) {
      if (b.closest('#pnp-enc-panel')) continue;
      const leaf = b.children.length === 0 || b.tagName === 'BUTTON';
      if (leaf && (b.innerText || '').trim().toUpperCase() === want && vis(b) && !b.disabled) {
        b.click();
        return true;
      }
    }
  }
  return false;
}
"""


class PauseErrorAction(Exception):
    """Pinindot ang ERROR sa panel habang nagpupuno o naka-pause."""


def _cfg_int(cfg: dict, key: str, default: int) -> int:
    val = cfg.get(key)
    if val is None or str(val).strip() == "":
        return default
    try:
        return max(0, int(val))
    except (TypeError, ValueError):
        return default


def _cfg_bool(cfg: dict, key: str, default: bool) -> bool:
    val = cfg.get(key)
    if val is None or str(val).strip() == "":
        return default
    if isinstance(val, bool):
        return val
    return str(val).strip().lower() not in ("0", "false", "no", "off")


# Lumang default (bago 2026.12.5.13) na mas mabagal kaysa NPC. Kapag ito pa ang nasa config.json, binabalewala:
# pareho na ang bilis ng NBI at NPC (pace_ms ng NPC, fill agad gaya ng NPC, walang dagdag na hintay bawat field).
_LEGACY_NBI_SPEED = {"nbi_pace_ms": 500, "nbi_type_delay_ms": 67, "nbi_field_gap_ms": 500}


def _speed(cfg: dict, key: str, default: int) -> int:
    v = _cfg_int(cfg, key, default)
    return default if v == _LEGACY_NBI_SPEED.get(key) else v


def nbi_options(cfg: dict) -> dict:
    """Bilis at pause ng NBI (config). Default: kapareho ng NPC (pace_ms 300, fill agad, walang field gap)."""
    pace = _cfg_int(cfg, "pace_ms", 300)
    return {
        "slow_mo": _speed(cfg, "nbi_pace_ms", pace),
        "type_delay_ms": _speed(cfg, "nbi_type_delay_ms", 0),
        "field_gap_ms": _speed(cfg, "nbi_field_gap_ms", 0),
        "profile_checkpoint": _cfg_bool(cfg, "nbi_profile_checkpoint", True),
        "payment_checkpoint": _cfg_bool(cfg, "nbi_payment_checkpoint", False),
        # CAPTCHA: huminto + alerto (encoder ang sasagot). Sa Register: pagkasagot ng encoder sa reCAPTCHA,
        # kusang pipindutin ng program ang SIGN UP (kapag walang "Check" sa form).
        "captcha_alert": _cfg_bool(cfg, "captcha_alert", True),
        "captcha_auto_signup": _cfg_bool(cfg, "nbi_captcha_auto_signup", True),
    }


def _is_cascade_trigger(name: str) -> bool:
    """Mga field na nagpapalabas ng ibang field (Gender, Civil Status, Birth Date): mas mahabang hintay."""
    n = (name or "").lower()
    return any(t in n for t in ("gender", "civil", "birth_date"))


PAUSE_BTN = {"id": "pause", "label": "PAUSE", "color": "#B45309"}
RESUME_BTN = {"id": "resume", "label": "RESUME", "color": "#2E7D32"}
ERR_BTN = {"id": "error", "label": "ERROR (send to ERP)", "color": "#C00000"}
STOP_BTN = {"id": "stop", "label": "STOP", "color": "#595959"}

IDLE_JS = """() => {
  const panel = document.getElementById('pnp-enc-panel');
  const hidden = el => { const st = getComputedStyle(el);
    return st.display === 'none' || st.visibility === 'hidden' || parseFloat(st.opacity) === 0; };
  for (const el of document.querySelectorAll('[aria-busy="true"], [role="progressbar"], .spinner, .loading, .loader, .fa-spin')) {
    if (panel && panel.contains(el)) continue;
    if (!hidden(el) && el.getBoundingClientRect().width > 0) return true;
  }
  let t = document.body ? document.body.innerText || '' : '';
  if (panel) t = t.replace(panel.innerText || '', '');
  return /\\bloading\\b|please wait/i.test(t);
}"""


class Nbi:
    def __init__(self, page, log, opts: dict | None = None):
        self.page = page
        self.log = log
        o = opts or {}
        self.type_delay_ms = max(0, int(o.get("type_delay_ms", 0)))
        self.field_gap_ms = max(0, int(o.get("field_gap_ms", 0)))
        self.profile_checkpoint = bool(o.get("profile_checkpoint", True))
        self.payment_checkpoint = bool(o.get("payment_checkpoint", False))
        self.paused = False  # nasa Python (hindi nawawala kapag nag-reload ang page)
        self.client_name = ""
        self.step = ""
        self.captcha_on = bool(o.get("captcha_alert", True))
        self.captcha_auto_signup = bool(o.get("captcha_auto_signup", True))
        self.captcha = captcha_watch.Watch(log=lambda m: self.log(m))
        self._captcha_checked = 0.0

    # ---------- CAPTCHA (human in the loop: ang encoder ang sumasagot, hindi ang program) ----------
    def on_register(self) -> bool:
        try:
            return bool(self.page.evaluate(
                "() => !!document.querySelector('#password_confirmation, input[name=password_confirmation]')"))
        except Exception:
            return False

    def captcha_gate(self) -> float:
        """Sa mga hakbang na automatic: kapag may CAPTCHA na kailangang sagutan, HUMINTO, alertuhin ang encoder at
        hintaying masagot. Sa Register, ang "I'm not a robot" ay hakbang ng encoder sa dulo (hindi humihinto habang
        nagpupuno); humihinto lang kapag bukas ang picture challenge."""
        if not self.captcha_on or time.time() - self._captcha_checked < captcha_watch.CHECK_EVERY:
            return 0.0
        self._captcha_checked = time.time()
        st = captcha_watch.check(self.page)
        if not st or not st.get("needs"):
            return 0.0
        def blocking(cur) -> bool:
            return bool(cur.get("challenge") or cur.get("interstitial")) or not self.on_register()

        if not blocking(st):
            return 0.0
        who = self.client_name

        def show(cur):
            self.panel("nbi-captcha", "NBI: CAPTCHA - your turn",
                       (f"<b>{esc(who)}</b><br>" if who else "") + captcha_watch.banner_html(cur)
                       + "Nothing else to press here. After the CAPTCHA, the program continues the same step.",
                       [STOP_BTN])

        def stop():
            if self.page.is_closed():
                raise StopAll("Isinara ang browser")
            if self.poll_action() == "stop":
                raise StopAll("Pinindot ang STOP")

        return self.captcha.wait(self.page, show, None, stop, blocking=blocking)

    def captcha_solved_now(self) -> bool:
        """May CAPTCHA sa page at nasagot na (hindi nagki-click; tinitingnan lang)."""
        st = captcha_watch.check(self.page, mark=False)
        return bool(st and st.get("solved") and not st.get("needs"))

    def auto_sign_up(self, problems: list) -> bool:
        """Pagkasagot ng encoder sa reCAPTCHA ng Register: pindutin ang SIGN UP (isang beses lang).
        Hindi pinipindot kapag may "Check" sa form, may bukas na popup, o blangko ang form."""
        if not self.captcha_auto_signup or problems or self.modal_visible() or self.blank("first_name"):
            return False
        self.page.wait_for_timeout(600)
        if not self.captcha_solved_now():
            return False
        ok = self.click("SIGN UP")
        self.log("CAPTCHA solved: program pressed SIGN UP" if ok else "CAPTCHA solved: SIGN UP button not found")
        return ok

    def auto_modals(self):
        try:
            hit = self.page.evaluate(AUTO_MODAL_JS)
        except Exception:
            return
        if hit:
            self.log(f"Popup: {hit}")

    def modal_visible(self) -> bool:
        """May nakikitang modal ng NBI site (hindi kasama ang panel ng encoder)?"""
        try:
            return bool(self.page.evaluate(
                "() => [...document.querySelectorAll('.modal, [role=dialog], .modal-dialog, .swal2-popup')]"
                ".some(m => !m.closest('#pnp-enc-panel') && !!(m.offsetWidth || m.offsetHeight || m.getClientRects().length))"))
        except Exception:
            return False

    def clear_popups(self, quiet: float = 3.0, max_seconds: float = 45, min_wait: float = 3.0):
        """UNA ito bago mag-encode: pinipindot ang mga popup (I AGREE, CLOSE, ...) hanggang wala nang lumalabas
        sa loob ng `quiet` segundo. Sunod-sunod kasi silang lumalabas (Data Privacy, Advisory, Delivery),
        kaya hindi sapat ang isang pindot lang."""
        start = time.time()
        end = start + max_seconds
        last_activity = start
        while time.time() < end:
            self.pause_point()
            try:
                hit = self.page.evaluate(AUTO_MODAL_JS)
            except Exception:
                hit = None
            if hit:
                self.log(f"Popup: {hit}")
                last_activity = time.time()
            elif self.modal_visible():
                last_activity = time.time()  # may modal na hindi alam ng program: hintayin ang encoder / mawala
            elif time.time() - last_activity >= quiet and time.time() - start >= min_wait:
                return
            self.page.wait_for_timeout(450)

    def panel(self, key, title, html, buttons):
        try:
            self.page.evaluate(PANEL_JS, {"key": key, "title": title, "html": html, "buttons": buttons,
                                          "logo": PANEL_LOGO})
        except Exception:
            pass

    def poll_action(self):
        try:
            return self.page.evaluate("() => { const a = window.__pnpAction || null; window.__pnpAction = null; return a; }")
        except Exception:
            return None

    def pause_point(self, step: str = "", restore=None, scope=None, names=None, edited: set | None = None):
        """Ligtas na hintuan: kapag pinindot ang PAUSE, hindi ginagalaw ng program ang page hanggang RESUME.
        Ang mga field na binago ng encoder habang naka-pause ay hindi na papatungan (idinadagdag sa `edited`)."""
        if self.page.is_closed():
            raise StopAll("Isinara ang browser")
        label = step or self.step or "NBI"
        if not self.paused:
            self.captcha_gate()
            a = self.poll_action()
            if a == "stop":
                raise StopAll("Pinindot ang STOP")
            if a == "error":
                raise PauseErrorAction(f"Stopped by the encoder ({label})")
            if a != "pause":
                return
            self.paused = True
        before = self.read_values(scope, names) if scope is not None and names else {}
        who = self.client_name
        self.log(f"Paused: {who} ({label})" if who else f"Paused ({label})")
        html = ((f"<b>{esc(who)}</b><br>" if who else "")
                + "<b>PAUSED</b> - the program is not touching the page. Fix anything you want, then press <b>RESUME</b>.")
        while self.paused:
            if self.page.is_closed():
                raise StopAll("Isinara ang browser")
            self.panel("nbi-paused", "NBI: PAUSED", html, [RESUME_BTN, ERR_BTN, STOP_BTN])
            a = self.poll_action()
            if a == "stop":
                raise StopAll("Pinindot ang STOP")
            if a == "error":
                self.paused = False
                raise PauseErrorAction(f"Stopped by the encoder while paused ({label})")
            if a == "resume":
                self.paused = False
                break
            time.sleep(0.5)
        self.log(f"Resumed: {who} ({label})" if who else f"Resumed ({label})")
        if before and edited is not None:
            after = self.read_values(scope, names)
            for n in names:
                a_val = (after.get(n) or "").strip()
                if a_val and a_val != (before.get(n) or "").strip():
                    edited.add(n)
        if restore:
            self.panel(*restore)

    def wait_action(self, key, title, html, buttons, done=None, on_captcha_solved=None):
        """on_captcha_solved(): tinatawag nang isang beses kapag nasagot na ng encoder ang CAPTCHA sa page."""
        fired = False
        btns = list(buttons)
        if not any(b.get("id") == "pause" for b in btns):
            btns.insert(max(0, len(btns) - 2), PAUSE_BTN)
        self.step = title
        while True:
            if self.page.is_closed():
                raise StopAll("Isinara ang browser")
            if self.paused:
                self.pause_point(title, restore=(key, title, html, btns))
                continue
            self.auto_modals()
            arrange_window(self.page, getattr(self, "slot", 0))
            # CAPTCHA: alerto + pulang bahagi sa panel (hindi binibilang habang may popup ng site, hal. OTP)
            cap = self.captcha.poll(self.page) if self.captcha_on and not self.modal_visible() else None
            if cap:
                self.panel(f"{key}-captcha", title, captcha_watch.banner_html(cap) + html, btns)
            else:
                self.panel(key, title, html, btns)
            if on_captcha_solved and not fired and not cap and self.captcha_solved_now():
                fired = True
                try:
                    on_captcha_solved()
                except Exception as e:
                    self.log(f"CAPTCHA: {e}")
            a = self.poll_action()
            if a == "stop":
                raise StopAll("Pinindot ang STOP")
            if a == "pause":
                self.paused = True
                self.pause_point(title, restore=(key, title, html, btns))
                continue
            if a:
                return a
            try:
                if done and done():
                    return "done"
            except Exception:
                pass
            time.sleep(0.6)

    def text(self) -> str:
        try:
            return self.page.inner_text("body")
        except Exception:
            return ""

    def click(self, txt: str, title_re: str | None = None) -> bool:
        try:
            return bool(self.page.evaluate(CLICK_JS, [txt, title_re]))
        except Exception:
            return False

    def settle(self, seconds: float = 3):
        end = time.time() + seconds
        while time.time() < end:
            t0 = time.time()
            self.pause_point()
            end += time.time() - t0 if time.time() - t0 > 1 else 0  # ang oras ng pause ay hindi kasama
            self.auto_modals()
            arrange_window(self.page, getattr(self, "slot", 0))
            self.page.wait_for_timeout(400)

    def wait_until_idle(self, seconds: float = 15):
        """Bago pumindot ng SAVE INFORMATION / GCash / Proceed: hinihintay mawala ang loading (max 15 s)."""
        self.settle(0.4)
        end = time.time() + min(15.0, seconds)
        while time.time() < end:
            self.pause_point()
            try:
                busy = bool(self.page.evaluate(IDLE_JS))
            except Exception:
                busy = False
            if not busy:
                return
            self.auto_modals()
            self.page.wait_for_timeout(400)

    # ---- fields ----
    def set_field(self, scope, name: str, kind: str, value: str) -> str | None:
        """Pinupunan ang field ayon sa name=. Ibinabalik ang problema (o None kapag ayos/naka-lock)."""
        loc = scope.locator(f"{'select' if kind == 'select' else 'input'}[name={name}]")
        if loc.count() == 0:
            return None  # wala sa page na ito (hal. husband_surname sa lalaki)
        el = loc.first
        try:
            if not el.is_visible() or el.is_disabled():
                return None
            if kind == "select":
                opts = el.evaluate("s => [...s.options].map(o => [o.value, o.text.trim()])")
                v = choose_option([tuple(o) for o in opts], value)
                if v is None and name == "religion":
                    v = choose_option([tuple(o) for o in opts], "OTHER")
                    if v is not None:
                        el.select_option(v)
                        self.page.wait_for_timeout(max(100, self.field_gap_ms))
                        return f"Religion: walang {value} sa NBI, OTHER ang napili"
                if v is None:
                    return f"{name}: walang '{value}' sa pagpipilian"
                el.select_option(v)
                self.page.wait_for_timeout(max(100, self.field_gap_ms))
            else:
                # Gaya ng NPC: fill agad (isang galaw), Tab para tanggapin ng site (React) ang value.
                # Kapag may nbi_type_delay_ms sa config (> 0): dahan-dahang pag-type gaya ng dati.
                text = str(value)
                if self.type_delay_ms > 0:
                    el.click(timeout=5000)
                    el.fill("")
                    if text:
                        el.press_sequentially(text, delay=self.type_delay_ms)
                else:
                    el.fill(text, timeout=5000)
                el.press("Tab")
                if (el.input_value() or "").strip().upper() != text.strip().upper():
                    el.fill(text)  # fallback: hal. may mask ang field
                    el.press("Tab")
        except Exception as e:
            return f"{name}: {str(e).splitlines()[0][:80]}"
        return None

    def wait_for_field(self, css: str, seconds: float = 60) -> bool:
        """Hinihintay na lumabas ang form (mabagal minsan ang NBI site), habang pinipindot ang mga popup."""
        end = time.time() + seconds
        while time.time() < end:
            self.pause_point()
            self.auto_modals()
            try:
                if self.page.locator(css).count() > 0:
                    self.page.wait_for_timeout(800)  # para matapos ang render ng React
                    return True
            except Exception:
                pass
            self.page.wait_for_timeout(500)
        return False

    def blank(self, name: str) -> bool:
        """Nakikita ang field pero blangko (hal. lumabas lang ngayon ang form, o ni-reload ang page)."""
        try:
            loc = self.page.locator(f"input[name={name}]:visible")
            return loc.count() > 0 and loc.first.input_value().strip() == ""
        except Exception:
            return False

    def read_values(self, scope, names: list[str]) -> dict:
        out = {}
        for n in names:
            loc = scope.locator(f"[name={n}]")
            try:
                out[n] = loc.first.input_value() if loc.count() else None
            except Exception:
                out[n] = None
        return out

    def _fill_panel(self, key: str, title: str) -> tuple:
        return (key, title, f"<b>{esc(self.client_name)}</b><br>The program is filling the form. "
                "Press <b>PAUSE</b> to stop it and fix something.", [PAUSE_BTN, ERR_BTN, STOP_BTN])

    def _fill_plan(self, scope, plan, restore, problems: list, edited: set):
        names = [n for n, _, _ in plan]
        for n, k, v in plan:
            if not v:
                continue
            self.pause_point(restore=restore, scope=scope, names=names, edited=edited)
            if n in edited:
                continue  # binago ng encoder habang naka-pause
            if self.modal_visible():
                self.clear_popups(quiet=1.5, max_seconds=20, min_wait=0)  # may lumabas na popup: unahin itong pindutin
            if n == "husband_last_name" and scope.locator("input[name=husband_last_name]").count() == 0:
                problems.append("Husband's Surname: walang field (suriin ang Gender at Civil Status)")
                continue
            x = self.set_field(scope, n, k, v)
            if x:
                problems.append(x)
            # Gender / Civil Status / Birth Date: may lumalabas na ibang field, kaya may maikling hintay pa rin
            gap = max(self.field_gap_ms * 3, 600) if _is_cascade_trigger(n) else self.field_gap_ms
            if gap:
                self.page.wait_for_timeout(gap)

    def fill_register(self, form: dict) -> list[str]:
        p = self.page
        self.step = "Register"
        loading = ("loading", "NBI: Loading", "Waiting for the NBI page to load. The program fills the form by itself.",
                   [PAUSE_BTN, ERR_BTN, STOP_BTN])
        if p.locator("input[name=first_name]").count() == 0:
            self.panel(*loading)
        if not self.wait_for_field("input[name=first_name]"):
            return ["Register form not found on the page (slow site?). The program fills it as soon as it appears."]
        forms = p.locator("form").filter(has=p.locator("input[name=first_name]"))
        scope = forms.first if forms.count() else p.locator("body")
        restore = self._fill_panel("filling-reg", "NBI: Filling Register")
        self.panel(*restore)
        edited: set = set()
        problems = self._fill_register_once(scope, form, restore, edited)
        # Suriin kung napunan talaga (minsan binubura ng React ang value pagka-render); ulitin ang kulang
        plan = [(n, k, v) for n, k, v in register_plan(form) if v and k == "text" and n not in edited]
        got = self.read_values(scope, [n for n, _, _ in plan])
        missing = [(n, k, v) for n, k, v in plan if (got.get(n) or "").strip().upper() != str(v).strip().upper()]
        if missing:
            self.settle(1)
            self._fill_plan(scope, missing, restore, [], edited)
            got = self.read_values(scope, [n for n, _, _ in missing])
            still = [n for n, k, v in missing
                     if n not in edited and (got.get(n) or "").strip().upper() != str(v).strip().upper()]
            if still:
                problems.append("Not filled: " + ", ".join(still) + " (type them)")
        try:
            self.pause_point(restore=restore)
            cb = scope.locator("input[name=terms_of_service]")
            if cb.count() and not cb.first.is_checked():
                cb.first.check()  # lalabas ang Terms modal: AGREE (automatic)
                self.settle(2)
        except (StopAll, PauseErrorAction):
            raise
        except Exception:
            pass
        return problems

    def _fill_register_once(self, scope, form: dict, restore=None, edited: set | None = None) -> list[str]:
        problems: list[str] = []
        edited = edited if edited is not None else set()
        plan = list(register_plan(form))
        # hintayin ang mga field na lumalabas ayon sa Gender/Civil Status bago ang first_name
        self._fill_plan(scope, plan, restore, problems, edited)
        # Password ng NBI account = password ng office (pareho sa Sign In at sa PNP)
        if self.mail_password:
            for sel in ("#password", "#password_confirmation"):
                self.pause_point(restore=restore)
                try:
                    loc = scope.locator(sel)
                    if loc.count():
                        loc.first.fill(self.mail_password)
                except Exception:
                    pass
        return problems

    def fill_profile(self, form: dict) -> list[str]:
        self.step = "Profile"
        if self.page.locator("input[name=bplace]").count() == 0:
            self.panel("loading", "NBI: Loading", "Waiting for the profile page to load. The program fills it by itself.",
                       [PAUSE_BTN, ERR_BTN, STOP_BTN])
        if not self.wait_for_field("input[name=bplace]"):
            return ["Profile form not found on the page (slow site?). The program fills it as soon as it appears."]
        scope = self.page.locator("body")
        restore = self._fill_panel("filling-prof", "NBI: Filling Profile")
        self.panel(*restore)
        edited: set = set()
        problems: list[str] = []
        plan = list(profile_plan(form))
        self._fill_plan(scope, plan, restore, problems, edited)
        texts = [(n, k, v) for n, k, v in plan if k == "text" and v and n not in edited]
        got = self.read_values(scope, [n for n, _, _ in texts])
        retry = [(n, k, v) for n, k, v in texts if got.get(n) is not None and got[n].strip() == ""]
        self._fill_plan(scope, retry, restore, [], edited)
        return problems

    # ---- pages ----
    def logged_in(self) -> bool:
        return any(x in self.page.url for x in ("/profile", "/appointment", "/transactions"))

    activation_seen = False  # lumabas na ang "ACTIVATION LINK" sa page (tapos na ang OTP)
    activated = False
    link_source = None       # () -> link mula sa ERP, o "" kapag wala pa; None = webmail agad
    _erp_link = None         # {"link", "failed"}: isinusulat ng thread na nagtatanong sa ERP
    _erp_asked_at = 0.0
    _erp_opened_at = 0.0
    mail_password = ""  # password ng office (pareho sa PNP); hindi ini-log
    mail_user = WEBMAIL_USER
    _webmail = None
    _mail_tries = 0
    _mail_step = ""
    _mail_last = 0.0

    def watch_activation(self, email: str):
        """Pagka-OTP: hinihingi sa ERP ang activation link ng client at binubuksan sa bagong tab. Kapag hindi ito
        maibigay ng ERP, webmail ang gagamitin: binubuksan ang online@primadz.com (catch-all) gamit ang password ng
        office, hinahanap ang "Membership Confirmation" para sa email ng client (mula sa ERP) at pinipindot ang
        Activate Account. Kapag nakita ang /email-verification?success=1: isinasara ang tab na iyon, bumabalik sa NBI
        tab at nagsa-Sign In gamit ang email ng client at ang password ng office.
        Kapag may hindi magawa, ang encoder ang gagawa sa webmail tab."""
        p = self.page
        ctx = p.context
        if not self.activation_seen and ACTIVATION_RE.search(self.text() or ""):
            self.activation_seen = True
            if self.link_source is None:
                self._open_webmail()
            else:
                self._ask_erp_for_link()
        if self._erp_link is not None and not self.activated:
            self._erp_link_step()
        using_erp_link = self._erp_link is not None and self._erp_opened_at  # huwag sabayan ng webmail ang pag-activate
        if self._webmail is not None and not using_erp_link and not self.activated and time.time() - self._mail_last > 1.5:
            self._mail_last = time.time()
            try:
                self._webmail_step(email)
            except Exception as e:
                if self._mail_step != "error-logged":
                    self.log(f"Webmail: {str(e).splitlines()[0][:120]} (ang encoder na ang bahala sa webmail tab)")
                    self._mail_step = "error-logged"
        if not self.activated:
            for pg in list(ctx.pages):
                if pg is p:
                    continue
                try:
                    u = pg.url
                except Exception:
                    continue
                if "email-verification" in u and "success=1" in u:
                    self.activated = True
                    self._erp_link = None
                    self.log("Na-activate ang NBI account.")
                    for t in (pg, self._webmail):
                        try:
                            t and t.close()
                        except Exception:
                            pass
                    self._webmail = None
                    try:
                        p.bring_to_front()
                        # Sign In: email ng client + password ng office (pareho sa register)
                        sign = p.locator("input[name=email]").first  # una ay ang Sign In (ikalawa ang Register)
                        sign.fill(email)
                        pw = p.locator("input[name=password]").first
                        if self.mail_password and pw.count():
                            pw.fill(self.mail_password)
                            if not self.click("SIGN IN"):
                                pw.press("Enter")
                            self.log("Nag-Sign In sa NBI.")
                    except Exception:
                        pass
                    break

    def _open_webmail(self):
        if self._webmail is not None:
            return  # bukas na
        try:
            self._webmail = self.page.context.new_page()
            self._webmail.goto(WEBMAIL, wait_until="commit", timeout=60000)
            self._mail_step = "login"
            self.log("Binuksan ang webmail para sa activation link.")
        except Exception as e:
            self.log(f"Hindi mabuksan ang webmail: {str(e).splitlines()[0][:120]}")

    def _ask_erp_for_link(self):
        """Hiwalay na thread ang nagtatanong sa ERP para hindi tumigil ang panel. Walang Playwright sa thread na ito."""
        import threading
        state = {"link": "", "failed": ""}
        source, deadline = self.link_source, time.time() + ERP_LINK_GIVE_UP_SECONDS

        def ask():
            errors = 0
            while time.time() < deadline and self._erp_link is state:
                try:
                    link = source()
                    errors = 0
                except Exception as e:
                    errors += 1
                    why = (str(e).splitlines() or [e.__class__.__name__])[0][:120]
                    # 4xx at 503: hindi magbabago sa pag-ulit (lumang ERP, walang naka-set na mailbox, ibang PC)
                    if errors >= 2 or re.match(r"ERP (4\d\d|503)\b", why):
                        state["failed"] = why
                        return
                    link = ""
                if link:
                    if ACTIVATION_LINK_RE.match(link):
                        state["link"] = link
                    else:
                        state["failed"] = "hindi NBI ang link"
                    return
                time.sleep(ERP_LINK_POLL_SECONDS)

        self._erp_link, self._erp_asked_at = state, time.time()
        self.log("Hinihintay sa ERP ang activation link.")
        threading.Thread(target=ask, daemon=True).start()

    def _erp_link_step(self):
        """Hindi ini-log ang link: kahit sinong may hawak nito ay makakapag-activate."""
        now = time.time()
        if self._erp_opened_at:
            if now - self._erp_opened_at > ERP_LINK_OPEN_SECONDS:
                self.log("Nabuksan ang link mula sa ERP pero hindi nakumpirma ang activation; webmail na.")
                self._erp_link = None
                self._open_webmail()
            return
        state = self._erp_link
        if state["link"] and self._mail_step != "activating":
            self._erp_opened_at = now
            self.log("Nakuha sa ERP ang activation link; binubuksan.")
            try:
                self.page.context.new_page().goto(state["link"], wait_until="commit", timeout=60000)
            except Exception:
                self.log("Hindi mabuksan ang link mula sa ERP; webmail na.")
                self._erp_link = None
                self._open_webmail()
        elif state["failed"]:
            self.log(f"Walang activation link mula sa ERP ({state['failed']}); webmail na.")
            self._erp_link = None
            self._open_webmail()
        elif self._webmail is None and now - self._erp_asked_at > ERP_LINK_WEBMAIL_AFTER_SECONDS:
            self.log("Wala pang activation link sa ERP; bubuksan na rin ang webmail habang naghihintay.")
            self._open_webmail()

    def _frames(self, page):
        return [page.main_frame] + [f for f in page.frames if f is not page.main_frame]

    def _webmail_step(self, email: str):
        wm = self._webmail
        if wm is None or wm.is_closed():
            return
        # 1) Login: online@primadz.com + password ng office, ISANG beses lang (dati: inuulit bawat 1.5s habang
        #    nakikita ang password field, kaya puwedeng ma-lock ng Hostinger ang mailbox)
        import webmail as _wmod
        if self._mail_step not in ("gave-up", "activating") and wm.locator("input[type=password]:visible").count():
            if not getattr(self, "_login_submitted", False):
                res = _wmod.submit_once(wm, self.mail_password)
                if res != "submitted":
                    self._mail_step = "gave-up"
                    self.log(f"Webmail: hindi nag-login ({res}); ang encoder na ang bahala sa webmail tab.")
                    return
                self._login_submitted, self._login_at = True, time.time()
                self._mail_step = "search"
                return
            err = _wmod.login_error(wm)
            if err or time.time() - getattr(self, "_login_at", 0) > _wmod.POST_SUBMIT_SECONDS:
                why = err or "pumalya ang login"
                _wmod._trip(why)
                self._mail_step = "gave-up"
                self.log(f"Webmail: {why}. Hindi na uulitin; ang encoder na ang bahala sa webmail tab.")
            return
        if self._mail_step in ("gave-up", "activating"):
            return  # tapos na (o ang encoder na ang bahala)
        frames = self._frames(wm)
        # 2) Bukas na ang email: i-Activate lang kung para sa client na ito (nakasulat ang email niya)
        for fr in frames:
            try:
                a = fr.locator("a:has-text('Activate Account')")
                if not a.count():
                    continue
                shown = " ".join((f.locator("body").inner_text(timeout=2000) or "") for f in frames).lower()
                if email.lower() not in shown:
                    self.log("Webmail: hindi para sa client na ito ang nabuksang email; hinahanap ulit.")
                    self._mail_tries += 1
                    if self._mail_tries > 4:
                        self._mail_step = "gave-up"
                        self.log("Webmail: hindi makita ang email ng client; ang encoder na ang bahala sa webmail tab.")
                        return
                    wm.goto(WEBMAIL, wait_until="commit", timeout=60000)  # balik sa inbox, hanapin ulit
                    self._mail_step = "search"
                    return
                href = a.first.get_attribute("href") or ""
                if href and not href.lower().startswith(("javascript:", "#")):
                    from urllib.parse import urljoin
                    wm.context.new_page().goto(urljoin(fr.url, href), wait_until="commit", timeout=60000)
                else:
                    a.first.click()
                self._mail_step = "activating"
                self.log("Pinindot ang Activate Account sa webmail.")
                return
            except Exception:
                continue
        if self._mail_step == "activating":
            return
        # 3) Hanapin ang email ng client (search ng webmail)
        if self._mail_step in ("search", "login"):
            for fr in frames:
                box = fr.locator("input[type=search]:visible, input[placeholder*=search i]:visible, "
                                 "input[aria-label*=search i]:visible, input[name*=search i]:visible").first
                try:
                    if box.count():
                        box.fill(email)
                        box.press("Enter")
                        self._mail_step = "pick"
                        return
                except Exception:
                    continue
            self._mail_step = "pick"  # walang search box: hahanapin sa listahan
        # 4) Buksan ang "Membership Confirmation" (pinakabago; ang naka-search ay para sa client)
        if self._mail_step == "pick":
            for fr in frames:
                try:
                    m = fr.get_by_text(re.compile(r"Membership Confirmation", re.I))
                    if m.count():
                        m.first.click()
                        return
                except Exception:
                    continue

    def profile_done(self) -> bool:
        t = self.text().upper()
        return "APPLICATION TYPE" in t and self.page.locator("input[name=bplace]:visible").count() == 0

    def pick_branch(self, form: dict) -> bool:
        p = self.page
        ctl = p.locator(".Select-control").first
        ctl.click(timeout=15000)
        inp = p.locator(".Select-input input").first
        inp.fill("")
        inp.type(form.get("branchSearch") or form.get("branch") or "", delay=60)
        p.wait_for_timeout(1500)
        opts = p.locator(".Select-option")
        idx = branch_pick(opts.all_inner_texts(), form.get("branch") or "")
        if idx is None:
            return False
        opts.nth(idx).click()
        p.wait_for_timeout(800)
        return True

    def branch_chosen(self) -> bool:
        return self.page.locator(".Select-value-label").count() > 0


def process(nb: Nbi, q: NbiQueue, item: dict):
    f = item.get("nbiForm") or {}
    name = item.get("customerName", "")
    p = nb.page
    stop_btn, err_btn = STOP_BTN, ERR_BTN
    nb.client_name = name
    nb.paused = False
    nb.link_source = lambda: q.activation_link(item["id"])
    nb.log(f"NBI: {name}")
    try:
        # Bawat client ay sariling tab: nasa sessionStorage ng tab ang login ng NBI ("token"; walang cookie,
        # sinuri 2026-12-05). Pangalawang bantay: burahin ang anumang naiwang login bago magsimula.
        try:
            if p.url.startswith(SITE):
                p.evaluate("() => { try { sessionStorage.clear(); } catch (e) {} }")
                if nb.logged_in():  # naka-login pa ang dating client sa tab na ito: balik sa simula
                    p.goto(SITE + "/", wait_until="commit", timeout=90000)
        except Exception:
            pass

        # 1) Register (bagong account). Kapag may account na: encoder ang magsa-sign in.
        if not nb.logged_in():
            if not (p.url.startswith(SITE) and p.locator("input[name=first_name]").count()):
                p.goto(SITE + "/", wait_until="commit", timeout=90000)
            nb.settle(1)
            refill = 0
            while True:
                nb.clear_popups()  # una ang mga popup, saka mag-encode (kasama kapag nag-reload ang page)
                problems = nb.fill_register(f)
                nb.log("Register: " + ("; ".join(problems) if problems else "filled"))
                warn = ("<div style='background:#FFF4CE;padding:6px;margin:6px 0;border-radius:6px'><b>Check:</b><br>"
                        + "<br>".join(esc(x) for x in problems) + "</div>") if problems else ""
                a = nb.wait_action(
                f"reg-{item['id']}-{refill}", "NBI: Register",
                f"<b>{esc(name)}</b>{warn}<ol style='padding-left:18px;margin:6px 0'>"
                + ("<li>Answer the <b>reCAPTCHA</b> (I'm not a robot). The program then presses <b>SIGN UP</b> "
                   "by itself.</li>" if nb.captcha_auto_signup and not problems else
                   "<li>Answer the <b>reCAPTCHA</b>, then press <b>SIGN UP</b>.</li>") +
                "<li>Type the <b>OTP</b> from the customer's SMS, then <b>SUBMIT</b>.</li>"
                "<li>The program gets the <b>activation link</b> sent to "
                f"<b>{esc(f.get('email', ''))}</b> from the ERP, opens it and signs in here by itself. "
                "If it takes long, the program also opens the <b>webmail</b> (online@primadz.com) and looks there. "
                "If that also fails, do it in the webmail tab (the link expires in about 10 minutes).</li></ol>"
                "If the email already has an NBI account, just <b>sign in</b>. The program continues by itself after sign in.<hr>"
                + summary_html(item),
                [err_btn, stop_btn],
                done=lambda: nb.watch_activation(f.get("email", "")) or nb.logged_in()
                or (refill < 3 and not nb.activation_seen and nb.blank("first_name")),
                on_captcha_solved=lambda: nb.auto_sign_up(problems))
                if a != "done" or nb.logged_in():
                    break
                refill += 1  # blangko ulit ang form (ni-reload o nag-render ulit ang site): punan ulit nang kusa
            if a == "error":
                q.result(item["id"], "ERROR", "; ".join(problems) or "Stopped by the encoder at Register")
                return
        nb.settle(3)

        # 2) Profile
        if "/profile" not in p.url:
            p.goto(SITE + "/profile", wait_until="commit", timeout=90000)
            nb.settle(3)
        if not nb.profile_done():
            refill = 0
            while True:
                nb.clear_popups()
                problems = nb.fill_profile(f)
                nb.log("Profile: " + ("; ".join(problems) if problems else "filled"))
                warn = ("<div style='background:#FFF4CE;padding:6px;margin:6px 0;border-radius:6px'><b>Check:</b><br>"
                        + "<br>".join(esc(x) for x in problems) + "</div>") if problems else ""
                if not any("not found" in x for x in problems):
                    cp = "save"
                    if nb.profile_checkpoint and not nb.profile_done():
                        # PAUSE bago i-save: ang encoder ang magsasabing SAVE (gaya ng profile checkpoint ng NPC)
                        cp = nb.wait_action(
                            f"prof-cp-{item['id']}-{refill}", "NBI: Check before saving",
                            f"<b>{esc(name)}</b>{warn}Check the profile on the page, then press <b>SAVE</b> "
                            "(the program presses <b>SAVE INFORMATION</b>). You can also fix it on the page first.<hr>"
                            + summary_html(item),
                            [{"id": "save", "label": "SAVE", "color": "#2E7D32"}, err_btn, stop_btn],
                            done=nb.profile_done)
                        if cp == "error":
                            q.result(item["id"], "ERROR", "; ".join(problems) or "Stopped by the encoder at Profile")
                            return
                    if cp == "save" and not nb.profile_done():
                        nb.wait_until_idle(15)
                        nb.click("SAVE INFORMATION")
                        nb.settle(2)
                a = nb.wait_action(
                f"prof-{item['id']}-{refill}", "NBI: Check the profile",
                f"<b>{esc(name)}</b>{warn}Check the details in <b>PROFILE PREVIEW</b>. If correct, press <b>SUBMIT</b> "
                "(if there is no preview, press <b>SAVE INFORMATION</b>). The program continues by itself.<hr>"
                + summary_html(item),
                [{"id": "next", "label": "NEXT (profile submitted)", "color": "#1F3864"}, err_btn, stop_btn],
                done=lambda: nb.profile_done() or (refill < 3 and nb.blank("bplace")))
                if a != "done" or nb.profile_done():
                    break
                refill += 1
            if a == "error":
                q.result(item["id"], "ERROR", "; ".join(problems) or "Stopped by the encoder at Profile")
                return

        # 3) Appointment: NBI branch
        p.goto(SITE + "/appointment", wait_until="commit", timeout=90000)
        nb.settle(4)
        nb.step = "Branch"
        nb.clear_popups()
        if not nb.branch_chosen():
            nb.pause_point("Branch")
            try:
                picked = nb.pick_branch(f)
            except (StopAll, PauseErrorAction):
                raise
            except Exception:
                picked = False
            if not picked:
                a = nb.wait_action(
                    f"branch-{item['id']}", "NBI: Pick the branch",
                    f"<b>{esc(name)}</b><br>Pick <b>{esc(f.get('branch'))}</b> in <b>Select NBI Branch</b>. "
                    "The program continues by itself.", [err_btn, stop_btn], done=nb.branch_chosen)
                if a == "error":
                    q.result(item["id"], "ERROR", f"NBI branch not found: {f.get('branch')}")
                    return
        nb.settle(2)

        # 4) GCash + Proceed (lalabas ang QR at Reference #). Hindi nagbabayad ang program.
        def qr_shown() -> bool:
            return bool(find_reference(nb.text())) and "PAYMENT" in nb.text().upper()

        nb.step = "Payment"
        if nb.payment_checkpoint and not qr_shown():
            cp = nb.wait_action(
                f"pay-cp-{item['id']}", "NBI: Before payment",
                f"<b>{esc(name)}</b><br>Check the branch and schedule, then press <b>CONTINUE TO PAYMENT</b> "
                "(the program presses <b>GCash</b> and <b>Proceed</b>).",
                [{"id": "continue", "label": "CONTINUE TO PAYMENT", "color": "#2E7D32"}, err_btn, stop_btn],
                done=qr_shown)
            if cp == "error":
                q.result(item["id"], "ERROR", "Stopped by the encoder before Payment")
                return
        if not qr_shown():
            nb.wait_until_idle(15)
            nb.click("GCASH")
            nb.settle(2)
            nb.wait_until_idle(15)
            nb.click("PROCEED", r"REMINDER")
            for _ in range(30):
                if qr_shown():
                    break
                nb.pause_point("Payment")
                nb.page.wait_for_timeout(700)
        if qr_shown():
            q.result(item["id"], "QR_READY", "Pay PHP 160 with GCash (QR on the encoder's screen)")
            nb.log(f"QR ready: {name}")
        a = nb.wait_action(
            f"pay-{item['id']}", "NBI: Pay with GCash",
            f"<b>{esc(name)}</b><br>"
            + ("" if qr_shown() else "<div style='background:#FFF4CE;padding:6px;border-radius:6px'>Press <b>GCash</b>, "
               "then <b>Proceed</b>, to show the QR.</div>")
            + "Scan the <b>QR</b> or use the <b>Reference Number</b> in the <b>GCash app</b> (total <b>PHP 160.00</b>). "
            "The program never pays. When paid, press <b>PAID</b>.",
            [{"id": "paid", "label": "PAID", "color": "#2E7D32"},
             {"id": "later", "label": "PAY LATER (next client)", "color": "#1F3864"}, err_btn, stop_btn])
        if a == "paid":
            q.result(item["id"], "PAID", "Paid (GCash)")
            nb.log(f"PAID: {name}")
        elif a == "later":
            q.result(item["id"], "QR_READY", "Not paid yet: mark PAID in the ERP when paid")
            nb.log(f"Pay later: {name}")
        elif a == "error":
            q.result(item["id"], "ERROR", "Stopped by the encoder at Payment")
    except PauseErrorAction as e:
        q.result(item["id"], "ERROR", str(e))
        nb.log(f"ERROR (encoder): {name}")
    finally:
        nb.paused = False
        nb.client_name = ""


# ---------------------------------------------------------------------------
# Takbo
# ---------------------------------------------------------------------------
# Mas mabilis na pag-load: hindi kinukuha ang Google Fonts, video at mga tracker (ang icon ng site ay hindi ginagalaw). Ang mga request na ito lang ang
# hinaharang (hindi dumadaan sa program ang ibang request). Hindi ginagalaw ang larawan (QR ng GCash),
# ang mga script ng site at ang Google reCAPTCHA.
SLOW_URL = re.compile(r"\.(mp4|webm|mp3)(\?|$)|google-analytics\.com|googletagmanager\.com|"
                      r"doubleclick\.net|connect\.facebook\.net|hotjar|clarity\.ms|fonts\.googleapis\.com|"
                      r"fonts\.gstatic\.com|youtube\.com/embed", re.I)


def launch(pw, here: Path, slot: int = 0, slow_mo: int = 0):
    """Naka-install na Google Chrome (pumapasa roon ang reCAPTCHA); Edge kapag walang Chrome.
    Bawat sabay na window ay may sariling profile (nbi-profile, nbi-profile-2, ...)."""
    folder = here / ("nbi-profile" if slot == 0 else f"nbi-profile-{slot + 1}")
    for channel in (["chrome"] if sys.platform == "darwin" else ["chrome", "msedge"]):
        try:
            ctx = with_sandbox(
                pw.chromium.launch_persistent_context, str(folder), channel=channel, headless=False, no_viewport=True,
                slow_mo=max(0, int(slow_mo or 0)), args=["--start-maximized"])
            ctx.on("page", lambda pg: pg.on("dialog", lambda d: None))
            try:
                ctx.route(SLOW_URL, lambda route: route.abort())
            except Exception:
                pass
            return ctx
        except Exception as e:
            print(f"Hindi mabuksan ang {channel}: {str(e).splitlines()[0]}")
    return None


def hold_single_instance(here: Path) -> bool:
    import threading
    lock = here / LOCK_NAME
    try:
        if lock.exists() and time.time() - lock.stat().st_mtime < 90:
            return False
        lock.write_text(str(datetime.now()), encoding="utf-8")
    except OSError:
        return True

    def touch():
        while True:
            time.sleep(30)
            try:
                lock.write_text(str(datetime.now()), encoding="utf-8")
            except OSError:
                pass
    threading.Thread(target=touch, daemon=True).start()
    return True


def run_loop(q: NbiQueue, here: Path, log, should_stop=lambda: False, slot: int = 0, busy: set | None = None,
             busy_lock=None, prewarm: bool = False, mail_password: str = "", opts: dict | None = None):
    """Pila ng NBI (isang window). Bubukas ang Chrome kapag may NPC + NBI para sa PC na ito, at nananatiling bukas
    habang may kasunod (bagong tab bawat client: mas mabilis kaysa magbukas ulit ng Chrome). Ang `busy` ay ang mga
    client na hawak ng ibang window ng PC na ito (sabay-sabay na encode). Hindi ito namamatay sa error."""
    import threading
    from playwright.sync_api import sync_playwright
    busy = busy if busy is not None else set()
    busy_lock = busy_lock or threading.Lock()
    log_dir = here / "logs"
    log_dir.mkdir(exist_ok=True)
    with sync_playwright() as pw:
        ctx = page = nb = None
        ready = None  # naka-load na NBI page para sa susunod na client (mas mabilis)
        idle_since = None
        waiting = False

        def close_browser():
            nonlocal ctx, page, nb, ready
            ready = None
            if ctx is not None:
                try:
                    ctx.close()
                except Exception:
                    pass
            ctx = page = nb = None

        def browser_alive() -> bool:
            try:
                return ctx is not None and bool(ctx.pages)  # isinara ng encoder ang Chrome: walang page
            except Exception:
                return False

        def make_ready():
            """Binubuksan at nilo-load na ang NBI (at isinasara ang mga popup) bago pa dumating ang client."""
            nonlocal ready
            try:
                blank = [pg for pg in ctx.pages if pg.url in ("about:blank", "")]
                ready = blank[0] if blank else ctx.new_page()
                ready.goto(SITE + "/", wait_until="commit", timeout=90000)
            except Exception as e:
                log(f"Hindi ma-preload ang NBI: {str(e).splitlines()[0][:120]}")

        if prewarm:
            ctx = launch(pw, here, slot, slow_mo=(opts or {}).get("slow_mo", 300))
            if ctx is not None:
                make_ready()
                log("Nakahanda na ang Google Chrome sa NBI (mas mabilis pagdating ng client).")

        try:
            last_flush = 0.0
            while not should_stop():
                if time.time() - last_flush > 15:
                    last_flush = time.time()
                    try:
                        q.flush_pending()
                    except Exception as e:
                        log(f"Hindi maipadala ang mga naiwang NBI update: {e}")
                try:
                    with busy_lock:
                        exclude = list(busy)
                    item = q.claim(exclude) if work_hint.should_ask("nbi") else None
                    if item:
                        with busy_lock:
                            busy.add(item["id"])
                except Exception as e:
                    log(f"Hindi makuha ang pila ng NBI sa ERP (susubukan ulit): {e}")
                    time.sleep(POLL_SECONDS * 3)
                    continue
                if not item:
                    if ready is not None:
                        try:
                            if not ready.is_closed():
                                arrange_window(ready, slot)
                                Nbi(ready, log).auto_modals()  # isinasara na ang mga popup habang naghihintay
                        except Exception:
                            pass
                    if not prewarm and ctx is not None and idle_since and time.time() - idle_since > IDLE_CLOSE_SECONDS:
                        close_browser()
                        log("Isinara ang NBI browser (wala nang nakapila).")
                    if not waiting and slot == 0:
                        log(f"Naghihintay ng NPC + NBI para sa PC na ito ({q.runner_id})...")
                    waiting = True
                    work_hint.sleep("nbi", POLL_SECONDS)
                    continue
                waiting = False
                idle_since = None
                try:
                    log(f"May NBI: {item.get('customerName', '')}.")
                    if not browser_alive():
                        close_browser()
                        ctx = launch(pw, here, slot, slow_mo=(opts or {}).get("slow_mo", 300))
                        if ctx is None:
                            q.result(item["id"], "ERROR", "Cannot open Google Chrome on this PC (install Google Chrome).")
                            log("[X] Hindi mabuksan ang Google Chrome. I-install ito.")
                            time.sleep(POLL_SECONDS * 3)
                            continue
                        old = list(ctx.pages)
                    else:
                        old = list(ctx.pages)
                    # Bagong tab bawat client (bagong login ng NBI; nasa tab lang ito), isara ang dati.
                    # Kapag may nakahandang naka-load na NBI page, iyon ang gagamitin.
                    if ready is not None and not ready.is_closed():
                        page = ready
                        old = [pg for pg in old if pg is not ready]
                    else:
                        page = ctx.new_page()
                    ready = None
                    for pg in old:
                        try:
                            pg.close()
                        except Exception:
                            pass
                    nb = Nbi(page, log, opts)
                    nb.slot = slot
                    arrange_window(page, slot)
                    nb.mail_password = mail_password
                    try:
                        process(nb, q, item)
                    except StopAll as e:
                        why = ("The NBI window was closed before it finished" if "Isinara" in str(e)
                               else "Stopped by the encoder")
                        _safe_result(q, item["id"], "ERROR", f"{why}; press Retry in the ERP.", log)
                        log(f"{why}: {item.get('customerName', '')}")
                    except Exception as e:
                        msg = str(e).splitlines()[0][:300] if str(e) else e.__class__.__name__
                        log(f"ERROR: {msg}")
                        try:
                            page.screenshot(path=str(log_dir / f"nbi_error_{datetime.now():%H%M%S}.png"))
                        except Exception:
                            pass
                        _safe_result(q, item["id"], "ERROR", msg, log)
                finally:
                    with busy_lock:
                        busy.discard(item["id"])
                idle_since = time.time()
                if prewarm and ctx is not None and ctx.pages:
                    make_ready()
        finally:
            close_browser()


def _safe_result(q: NbiQueue, item_id: str, stage: str, remarks: str, log):
    try:
        q.result(item_id, stage, remarks)
    except Exception as e:
        log(f"Hindi maipadala sa ERP ang NBI {stage}: {e}")


def start_in_background(store_runner_id: str, cfg: dict, here: Path, log_print=print, machine_id: str = ""):
    """Pinapatakbo ang NBI sa loob ng Smart Encoder (hindi hiwalay na window na puwedeng maisara)."""
    import threading
    log_file = here / "logs" / f"nbi_{datetime.now():%Y%m%d}.log"
    (here / "logs").mkdir(exist_ok=True)

    def log(msg: str):
        line = f"{datetime.now():%H:%M:%S} [NBI] {msg}"
        try:
            log_print(line)
        except Exception:
            pass
        try:
            with open(log_file, "a", encoding="utf-8") as fh:
                fh.write(line + "\n")
        except OSError:
            pass

    q = NbiQueue(cfg["erp_url"], cfg["runner_token"], store_runner_id, str(cfg.get("branch", "")).upper(), machine_id)

    windows = max(1, min(4, int(cfg.get("nbi_parallel") or cfg.get("max_parallel") or 2)))
    # Webmail ng client (Hostinger): pareho ang password sa PNP (desisyon ni Christian 2026-12-02)
    mail_password = str(cfg.get("webmail_password") or cfg.get("pnp_password") or "")
    opts = nbi_options(cfg)
    log(f"NBI bilis: {opts['slow_mo']} ms bawat galaw; profile checkpoint: {'ON' if opts['profile_checkpoint'] else 'OFF'}")
    busy: set = BUSY  # nakikita ng Smart Encoder (hindi isinasara kapag may NBI na ginagawa)
    busy_lock = threading.Lock()

    def worker(slot: int):
        if slot:
            time.sleep(slot * 2)  # huwag sabay-sabay ang unang tanong sa ERP
        while True:  # kapag may hindi inaasahang error, magsisimula ulit pagkalipas ng ilang segundo
            try:
                run_loop(q, here, log, slot=slot, busy=busy, busy_lock=busy_lock,
                         prewarm=slot == 0 and bool(cfg.get("nbi_prewarm", False)), mail_password=mail_password,
                         opts=opts)
            except Exception as e:
                log(f"Nag-restart ang NBI dahil sa error: {str(e).splitlines()[0][:200] if str(e) else e}")
            time.sleep(10)

    threads = [threading.Thread(target=worker, args=(i,), daemon=True, name=f"nbi-{i + 1}") for i in range(windows)]
    for t in threads:
        t.start()
    return threads[0]


def main():
    here = Path(__file__).resolve().parent
    if not hold_single_instance(here):
        print("Bukas na ang NBI encoder sa ibang window.")
        time.sleep(5)
        return
    cfg = load_config(here)
    runner_id = str(cfg.get("runner_id") or cfg.get("encoder_name") or "")
    if not (cfg.get("erp_url") and cfg.get("runner_token") and runner_id):
        print("[X] Kulang ang config.json (erp_url, runner_token, runner_id). Patakbuhin muna ang run.bat / run.command.")
        time.sleep(10)
        return
    print(f"NBI Clearance Smart Encoder bersyon {VERSION} (PC: {runner_id})")
    q = NbiQueue(cfg["erp_url"], cfg["runner_token"], runner_id, str(cfg.get("branch", "")).upper())
    (here / "logs").mkdir(exist_ok=True)
    log_file = here / "logs" / f"nbi_{datetime.now():%Y%m%d}.log"

    def log(msg: str):
        line = f"{datetime.now():%H:%M:%S} {msg}"
        print(line)
        with open(log_file, "a", encoding="utf-8") as fh:
            fh.write(line + "\n")

    try:
        from pnp_encoder import OFFICE_PNP_PASSWORD
        run_loop(q, here, log, mail_password=str(cfg.get("webmail_password") or cfg.get("pnp_password") or OFFICE_PNP_PASSWORD),
                 opts=nbi_options(cfg))
    except KeyboardInterrupt:
        print("Itinigil.")
    finally:
        try:
            (here / LOCK_NAME).unlink()
        except OSError:
            pass


if __name__ == "__main__":
    main()

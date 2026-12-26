"""
PrimeOne TPL Smart Encoder (primeone.com.ph)
============================================
Kinukuha sa ERP (TPL POS and Database > Encode) ang TPL na naka-pila, isa-isa, at pinupunan ang
Renewal / New Registration form ng PrimeOne.

HINDI kailanman pinipindot ng program ang Submit: may bayad ito sa wallet. Ang encoder ang
susuri at pipindot ng Submit, tapos DONE sa asul na panel. Babasahin ng program ang AUTH CODE
sa listahan ng Issuance at ibabalik sa ERP (para sa print ng COC).

Takbo:  run-primeone.bat (Windows) o run-primeone.command (Mac)
"""
from __future__ import annotations

import json
import re
import sys
import time
from datetime import datetime
from pathlib import Path

import captcha_watch
import work_hint
from pnp_encoder import PANEL_JS, PANEL_LOGO, VERSION, esc, http_json, load_config, self_update, with_sandbox

SITE = "https://primeone.com.ph"
POLL_SECONDS = 4
AUTH_CODE_WAIT_SECONDS = 180
IDLE_CLOSE_SECONDS = 60  # isinasara ang browser kapag wala nang nakapila nang ganito katagal


class StopAll(Exception):
    pass


# ---------------------------------------------------------------------------
# Data: ERP item -> mga field ng PrimeOne (walang browser, may test)
# ---------------------------------------------------------------------------
def ymd_to_mdy(ymd: str) -> str:
    m = re.match(r"^(\d{4})-(\d{2})-(\d{2})$", ymd or "")
    return f"{m.group(2)}/{m.group(3)}/{m.group(1)}" if m else ""


def branch_code(text: str) -> str:
    """'0420 - Cabuyao DO' -> '0420' (ang code ang hinahanap sa PrimeOne)."""
    m = re.match(r"^\s*(\d{3,4})\b", text or "")
    return m.group(1) if m else (text or "").strip()


# (label sa PrimeOne, uri, value) ; uri: text | select | search | date
def plan_fields(item: dict) -> list[tuple[str, str, str]]:
    d = item.get("primeOne") or {}
    renewal = (d.get("transactionType") or "RENEWAL") != "NEW"
    contact = str(item.get("contactNumber") or "").strip()
    if contact.upper() == "N/A":
        contact = ""
    f: list[tuple[str, str, str]] = []
    if renewal:
        f += [("Plate #", "search", (d.get("plateNo") or "").upper()),
              ("MV File #", "search", d.get("mvFileNo") or "")]
    else:
        f += [("Coverage", "select", f"{d.get('coverageYears') or 1} Year" + ("s" if d.get("coverageYears") == 3 else ""))]
    f += [
        ("Authentication Type", "select", "Digital" if d.get("authenticationType") == "DIGITAL" else "Manual"),
        ("Vehicle OR Trailer", "select", "Trailer" if d.get("vehicleOrTrailer") == "TRAILER" else "Vehicle"),
        ("Vehicle Type", "select", d.get("vehicleType") or ""),
        ("LTO MV Type", "select", d.get("ltoMvType") or ""),
        ("Inception Date", "date", d.get("inceptionDate") or ""),
        ("COC #", "search", d.get("cocNo") or ""),
        ("Policy #", "text", d.get("policyNo") or ""),
        ("OR #", "text", d.get("orNo") or ""),
        ("LTO Branch", "select", branch_code(d.get("ltoBranch") or "")),
        ("Motor/Engine #", "text", (d.get("engineNo") or "").upper()),
        ("Serial/Chassis #", "text", (d.get("chassisNo") or "").upper()),
        ("Make", "select", d.get("make") or ""),
        ("Model/Series", "select", d.get("model") or ""),
        ("Vehicle Year", "text", d.get("yearModel") or ""),
        ("Unladen Weight/GVW (KG)", "text", d.get("unladenWeightKg") or ""),
        ("Body Type", "select", d.get("bodyType") or ""),
        ("Authorized Capacity", "text", d.get("authorizedCapacity") or ""),
        ("Color", "text", d.get("color") or ""),
        ("Assured Name", "text", (item.get("customerName") or "").upper()),
        ("Assured Contact #", "text", contact),
        ("Email Address", "text", d.get("email") or ""),
        ("Assured Address", "text", (d.get("address") or "").upper()),
        ("TIN #", "text", d.get("tin") or ""),
    ]
    return [x for x in f if x[2]]


def summary_html(item: dict) -> str:
    rows = "".join(
        f"<tr><td style='color:#555;padding:1px 6px 1px 0'>{esc(lbl)}</td><td><b>{esc(val)}</b></td></tr>"
        for lbl, _, val in plan_fields(item))
    return f"<table style='font-size:12px'>{rows}</table>"


def find_issuance_row(rows: list[dict], coc_no: str) -> dict | None:
    """Hinahanap sa listahan ng Issuance ang row na may COC # na ito (pinakabago)."""
    want = re.sub(r"\D", "", coc_no or "")
    for r in rows:
        if want and re.sub(r"\D", "", r.get("coc", "")) == want:
            return r
    return None


NOTICE_RE = re.compile(r"Issuance ID:\s*(\d+)\s*\|\s*COC NO\.?:\s*([\w-]+)\s*-\s*\[Error\s*:\s*(\d+)\s*-\s*(.+?)\]?\s*$", re.I)

ERROR_HELP = {
    "604": "Wala sa LTO (LTMS) ang MV File No. Suriin ang MV File # sa OR/CR ng customer at itama sa ERP.",
    "603": "Hindi tugma ang Vehicle Type / LTO MV Type sa nakatala sa LTO. Itama sa ERP ayon sa nakasaad.",
}


def parse_notice(text: str) -> dict | None:
    """'Issuance ID: 67100906 | COC NO.: 06019755121 - [Error : 604-The MV File No. does not exist.]'"""
    m = NOTICE_RE.search((text or "").strip())
    if not m:
        return None
    return {"issuanceId": m.group(1), "coc": m.group(2), "code": m.group(3), "message": m.group(4).strip().rstrip("]")}


def notice_for_coc(texts: list[str], coc_no: str) -> dict | None:
    want = re.sub(r"\D", "", coc_no or "")
    for t in texts:
        n = parse_notice(t)
        if n and want and re.sub(r"\D", "", n["coc"]) == want:
            return n
    return None


def notice_remarks(n: dict) -> str:
    return f"PrimeOne Error {n['code']}: {n['message']} {ERROR_HELP.get(n['code'], '')}".strip()


# ---------------------------------------------------------------------------
# ERP
# ---------------------------------------------------------------------------
class TplQueue:
    def __init__(self, base: str, token: str, runner_id: str):
        self.base = base.rstrip("/")
        self.token = token
        self.runner_id = runner_id

    def claim(self) -> tuple[dict | None, dict | None]:
        r = http_json("POST", f"{self.base}/api/tpl-runner/claim", self.token, {"runnerId": self.runner_id})
        return r.get("item"), r.get("busy")

    def result(self, item_id: str, status: str, remarks: str = "", **found):
        body = {"id": item_id, "runnerId": self.runner_id, "status": status, "remarks": remarks}
        body.update({k: v for k, v in found.items() if v})
        return http_json("POST", f"{self.base}/api/tpl-runner/result", self.token, body)


# ---------------------------------------------------------------------------
# Browser
# ---------------------------------------------------------------------------
# Hinahanap ang field sa form ayon sa label (hindi alam ang id ng bawat field, at nagbabago ito).
FIELD_BY_LABEL_JS = r"""
([label]) => {
  const n = s => (s || '').replace(/[*:]/g, '').replace(/\s+/g, ' ').trim().toLowerCase();
  const want = n(label);
  const root = [...document.querySelectorAll('[role="dialog"]')].filter(d => d.offsetParent !== null).pop() || document;
  const labels = [...root.querySelectorAll('label')];
  const lab = labels.find(l => n(l.innerText) === want && l.offsetParent !== null);
  if (!lab) return null;
  // <div><div class="mb-2"><label/></div> FIELD </div>: hanapin lang sa lolo ng label (hindi sa ibang field)
  const box = lab.parentElement && lab.parentElement.parentElement;
  const input = box && [...box.querySelectorAll('input:not([type=hidden]),select,textarea')].find(e => e.offsetParent !== null);
  if (!input) return null;
  const tag = 'pnp-' + Math.random().toString(36).slice(2, 8);
  input.setAttribute('data-p1', tag);
  return {sel: '[data-p1="' + tag + '"]', tag: input.tagName, type: input.type,
          combo: !!input.closest('[class*="-container"]') || input.getAttribute('role') === 'combobox',
          disabled: input.disabled, value: input.value};
}
"""


class PrimeOne:
    def __init__(self, page, log):
        self.page = page
        self.log = log
        self.captcha = captcha_watch.Watch(log=lambda m: self.log(m))  # alerto lang; ang encoder ang sumasagot

    # ---- panel ----
    def panel(self, key, title, html, buttons):
        try:
            self.page.evaluate(PANEL_JS, {"key": key, "title": title, "html": html, "buttons": buttons,
                                          "logo": PANEL_LOGO})
        except Exception:
            pass

    def wait_action(self, key, title, html, buttons, done=None):
        while True:
            if self.page.is_closed():
                raise StopAll("Isinara ang browser")
            cap = self.captcha.poll(self.page)  # CAPTCHA: tunog + window sa harap + pulang bahagi sa panel
            if cap:
                self.panel(f"{key}-captcha", title, captcha_watch.banner_html(cap) + html, buttons)
            else:
                self.panel(key, title, html, buttons)
            try:
                a = self.page.evaluate("() => { const a = window.__pnpAction || null; window.__pnpAction = null; return a; }")
            except Exception:
                a = None
            if a == "stop":
                raise StopAll("Pinindot ang STOP")
            if a:
                return a
            try:
                if done and done():
                    return "done"
            except Exception:
                pass
            time.sleep(0.5)

    # ---- login ----
    def logged_in(self) -> bool:
        return "/login" not in self.page.url

    def ensure_login(self):
        """Ang ENCODER ang nagta-type ng username at password, sumasagot ng reCAPTCHA at pumipindot ng Login
        (desisyon 2026-12-01: walang automatic na pag-login). Naaalala ng browser profile ang login."""
        p = self.page
        if "primeone.com.ph" not in p.url:
            p.goto(f"{SITE}/issuance", wait_until="domcontentloaded")
            p.wait_for_timeout(2500)
        if self.logged_in():
            return
        self.wait_action(
            "login", "PrimeOne: mag-login",
            "I-type ang <b>username at password</b> ng PrimeOne, sagutin ang <b>reCAPTCHA</b> (I'm not a robot), "
            "at pindutin ang <b>Login</b>. Hinihintay ng program na makapasok ka.",
            [{"id": "stop", "label": "STOP", "color": "#595959"}],
            done=self.logged_in)
        p.wait_for_timeout(2000)

    # ---- form ----
    def open_form(self, renewal: bool):
        p = self.page
        if not p.url.rstrip("/").endswith("/issuance"):
            p.goto(f"{SITE}/issuance", wait_until="domcontentloaded")
        name = "Renewal" if renewal else "New Registration"
        p.get_by_role("button", name=name, exact=True).click(timeout=30000)
        p.locator('[role="dialog"]:visible').last.wait_for(timeout=15000)
        p.wait_for_timeout(1200)

    def field(self, label):
        return self.page.evaluate(FIELD_BY_LABEL_JS, [label])

    def pick_option(self, value: str, timeout_s: float = 8) -> bool:
        """Pinipili ang option na tugma sa value sa bukas na dropdown (react-select)."""
        p = self.page
        want = value.strip().lower()
        end = time.time() + timeout_s
        while time.time() < end:
            opts = p.locator('[class*="-option"]:visible')
            texts = [t.strip() for t in opts.all_inner_texts()]
            exact = [i for i, t in enumerate(texts) if t.lower() == want]
            starts = [i for i, t in enumerate(texts) if t.lower().startswith(want)]
            create = [i for i, t in enumerate(texts) if t.lower().startswith("create") and want in t.lower()]
            idx = (exact or starts or create or [None])[0]
            if idx is not None:
                opts.nth(idx).click()
                return True
            p.wait_for_timeout(400)
        return False

    def set_field(self, label: str, kind: str, value: str) -> str:
        """Ibinabalik ang '' kapag ok, o ang dahilan kapag hindi napunan."""
        p = self.page
        info = self.field(label)
        if not info:
            return ""  # wala ang field sa form ngayon (hal. itinatago ng PrimeOne ang Make/Model sa ilang uri): laktawan
        if info.get("disabled"):
            return f"naka-disable ang '{label}'"
        sel = info["sel"]
        if info["tag"] == "SELECT":
            # Muling hanapin ang field bawat subok: pinapalitan ng React ang element kapag nagbago ang
            # ibang field (hal. LTO MV Type ay depende sa Vehicle Type).
            seen = []
            for _ in range(20):
                info = self.field(label) or info
                got = p.evaluate(r"""([sel, text]) => {
                    const n = s => (s || '').replace(/\s+/g, ' ').trim().toLowerCase();
                    const el = document.querySelector(sel);
                    if (!el) return {gone: true};
                    const opts = [...el.options].filter(o => o.value !== '');
                    const o = opts.find(o => n(o.text) === n(text))
                      || opts.find(o => n(o.text).startsWith(n(text)))
                      || opts.find(o => n(text).length > 1 && n(o.text).includes(n(text)));
                    return {value: o ? o.value : null, opts: opts.slice(0, 12).map(o => o.text.trim())}; }""",
                                [info["sel"], value])
                if got.get("value") is not None:
                    p.select_option(info["sel"], value=got["value"])
                    return ""
                seen = got.get("opts") or seen
                p.wait_for_timeout(300)
            return f"walang '{value}' sa {label} (piliin nang mano-mano; mga pagpipilian: {', '.join(seen)})"
        if info.get("combo") or kind in ("select", "search"):
            p.click(sel)
            p.fill(sel, value)
            return "" if self.pick_option(value) else f"walang '{value}' sa {label} (piliin nang mano-mano)"
        if info.get("type") == "date" or kind == "date":
            if info.get("type") == "date":
                p.fill(sel, value)
            else:
                p.fill(sel, ymd_to_mdy(value))
                p.keyboard.press("Escape")
            return ""
        p.fill(sel, value)
        return ""

    def fill_form(self, item: dict) -> list[str]:
        problems = []
        for label, kind, value in plan_fields(item):
            try:
                why = self.set_field(label, kind, value)
            except Exception as e:
                why = f"{label}: {str(e).splitlines()[0][:120]}"
            if why:
                problems.append(why)
            self.page.wait_for_timeout(250)
        return problems

    def read_value(self, label: str) -> str | None:
        """Ang nakikitang laman ng field (pati ang napiling option ng select o react-select)."""
        return self.page.evaluate(r"""([label]) => {
          const n = s => (s || '').replace(/[*:]/g, '').replace(/\s+/g, ' ').trim().toLowerCase();
          const form = document.querySelector('[role="dialog"] form') || document;
          const lab = [...form.querySelectorAll('label')].find(l => n(l.innerText) === n(label));
          if (!lab || lab.offsetParent === null) return null;  // nakatago ang field
          // <div><div class="mb-2"><label/></div> FIELD </div>: ang field ay nasa lolo ng label lang
          const box = lab.parentElement && lab.parentElement.parentElement;
          if (!box) return '';
          const sel = box.querySelector('select');
          if (sel) return sel.selectedIndex > 0 ? sel.options[sel.selectedIndex].text.trim() : '';
          const single = box.querySelector('[class*="singleValue"]');
          if (single) return single.innerText.trim();
          if (box.querySelector('[class*="-container"]')) return '';
          const inp = [...box.querySelectorAll('input:not([type=hidden]),textarea')].find(e => e.offsetParent !== null);
          return inp ? inp.value : '';
        }""", [label])

    def verify_form(self, item: dict) -> list[str]:
        """Ikinukumpara ang laman ng form sa ERP; ibinabalik ang mga hindi tugma."""
        bad = []
        for label, kind, value in plan_fields(item):
            got = self.read_value(label)
            if got is None:
                continue  # wala ang field sa form: hindi kailangan
            got = got.strip()
            want = value.strip()
            if kind == "date":
                ok = got == want
            elif label == "LTO Branch":
                ok = got.startswith(want) or want.lower() in got.lower()
            elif kind in ("select", "search"):
                ok = bool(got) and (got.lower().startswith(want.lower()) or want.lower() in got.lower())
            else:
                ok = got.upper() == want.upper()
            if not ok:
                bad.append(f"{label}: nasa form '{got or '(blangko)'}', sa ERP '{want}'")
        return bad

    def dialog_open(self) -> bool:
        return self.page.locator('[role="dialog"]:visible').count() > 0

    def form_errors(self) -> str:
        try:
            txt = self.page.locator('[role="dialog"]:visible .text-danger, [role="alert"], .Toastify__toast').all_inner_texts()
            return " | ".join(t.strip() for t in txt if t.strip())[:400]
        except Exception:
            return ""

    # ---- result ----
    def read_issuance_rows(self) -> list[dict]:
        return self.page.evaluate(r"""() => {
          const t = [...document.querySelectorAll('table')].find(t => /COC/i.test(t.innerText) && /AUTH/i.test(t.innerText));
          if (!t) return [];
          const heads = [...t.querySelectorAll('thead th')].map(h => h.innerText.trim().toUpperCase());
          const col = k => heads.findIndex(h => h.includes(k));
          const ci = {coc: col('COC'), code: col('AUTH CODE'), status: col('STATUS'), type: col('TRAN')};
          return [...t.querySelectorAll('tbody tr')].map(r => {
            const c = [...r.querySelectorAll('td')].map(td => td.innerText.trim());
            return {coc: c[ci.coc] || '', authCode: c[ci.code] || '', status: c[ci.status] || '', type: c[ci.type] || ''};
          });
        }""")

    def notice_texts(self) -> list[str]:
        """Mga notification ng PrimeOne (hal. Error 604 / 603 pagkatapos ng Submit)."""
        p = self.page
        try:
            p.get_by_role("button", name="View notifications").click(force=True, timeout=5000)
            p.wait_for_timeout(1500)
        except Exception:
            pass
        try:
            texts = p.evaluate("""() => [...document.querySelectorAll('h5, p, div')]
                .filter(e => e.children.length === 0 && /Issuance ID:/i.test(e.innerText || ''))
                .map(e => e.innerText.trim())""")
        except Exception:
            texts = []
        try:
            p.keyboard.press("Escape")
        except Exception:
            pass
        return texts

    def wait_auth_code(self, coc_no: str) -> dict | None:
        """Hinihintay ang AUTH CODE ng COC; ibinabalik ang {'error': ...} kapag may Error notice (604/603)."""
        end = time.time() + AUTH_CODE_WAIT_SECONDS
        row = None
        while time.time() < end:
            self.page.goto(f"{SITE}/issuance", wait_until="domcontentloaded")
            self.page.wait_for_timeout(3000)
            notice = notice_for_coc(self.notice_texts(), coc_no)
            if notice:
                return {"error": notice}
            row = find_issuance_row(self.read_issuance_rows(), coc_no)
            if row and row.get("authCode") and row["authCode"] not in ("-", "N/A"):
                return row
            self.panel("waitcode", "PrimeOne: hinihintay ang AUTH CODE",
                       f"COC # <b>{esc(coc_no)}</b>: {esc((row or {}).get('status') or 'hinahanap sa listahan')}...",
                       [{"id": "stop", "label": "STOP", "color": "#595959"}])
            time.sleep(10)
        return row


def process(po: PrimeOne, q: TplQueue, item: dict):
    d = item.get("primeOne") or {}
    name = item.get("customerName", "")
    coc_no = d.get("cocNo", "")
    po.log(f"Ine-encode: {name} (COC {coc_no})")
    po.open_form((d.get("transactionType") or "RENEWAL") != "NEW")
    problems = po.fill_form(item)
    po.page.wait_for_timeout(800)
    mismatches = po.verify_form(item)
    problems += [m for m in mismatches if not any(m.split(":")[0] in p for p in problems)]
    warn = ("<div style='background:#FFF4CE;padding:6px;margin:6px 0;border-radius:6px'><b>Hindi napunan:</b><br>"
            + "<br>".join(esc(x) for x in problems) + "</div>") if problems else ""
    buttons = [
        {"id": "submitted", "label": "DONE (I submitted)", "color": "#2E7D32"},
        {"id": "requeue", "label": "BACK TO QUEUE", "color": "#1F3864"},
        {"id": "error", "label": "ERROR (send to ERP)", "color": "#C00000"},
        {"id": "stop", "label": "STOP", "color": "#595959"},
    ]
    html = (f"<b>{esc(name)}</b><br>{warn}"
            "Suriin ang form, lalo na ang <b>MV File #</b> (kapag wala ito sa LTO, Error 604 pagkatapos ng Submit). "
            "Kapag tama, <b>ikaw ang pipindot ng Submit</b> sa PrimeOne "
            "(may bayad sa wallet). Pagkatapos, pindutin ang <b>DONE</b>.<hr>" + summary_html(item))
    action = po.wait_action(f"form-{item['id']}", "PrimeOne TPL: suriin at i-Submit", html, buttons)
    if action == "requeue":
        q.result(item["id"], "QUEUED", "Ibinalik sa pila ng encoder")
        return
    if action == "error":
        remarks = po.form_errors() or ("; ".join(problems) if problems else "Itinigil ng encoder")
        q.result(item["id"], "ERROR", remarks)
        po.log(f"ERROR: {remarks}")
        return
    row = po.wait_auth_code(coc_no)
    if row and row.get("error"):
        n = row["error"]
        remarks = notice_remarks(n)
        q.result(item["id"], "ERROR", remarks, cocNo=coc_no)
        po.log(f"ERROR mula sa PrimeOne: {name}: {remarks}")
        po.wait_action(
            f"notice-{item['id']}", "PrimeOne: MAY ERROR ang issuance",
            f"<div style='background:#FDE7E9;padding:8px;border-radius:6px;color:#8A1C1C'><b>{esc(name)}</b><br>"
            f"COC # {esc(n['coc'])} (Issuance ID {esc(n['issuanceId'])})<br><b>Error {esc(n['code'])}:</b> {esc(n['message'])}</div>"
            f"<p>{esc(ERROR_HELP.get(n['code'], 'Tingnan ang detalye sa PrimeOne.'))}</p>"
            "<p>Naitala na ito sa ERP bilang <b>Error</b>. Itama ang detalye sa ERP (Details) at pindutin ulit ang Encode. "
            "Alamin din sa PrimeOne kung nabawasan ang wallet o nagamit ang COC.</p>",
            [{"id": "ok", "label": "OK (NEXT)", "color": "#1F3864"},
             {"id": "stop", "label": "STOP", "color": "#595959"}])
        return
    if row and row.get("authCode"):
        q.result(item["id"], "DONE", f"PrimeOne {row.get('status', '')}".strip(), cocNo=coc_no, authCode=row["authCode"])
        po.log(f"TAPOS: {name} AUTH CODE {row['authCode']}")
    else:
        q.result(item["id"], "DONE",
                 "Na-submit ayon sa encoder, pero wala pang AUTH CODE sa listahan; ilagay sa ERP Details kapag lumabas.",
                 cocNo=coc_no)
        po.log(f"TAPOS (walang AUTH CODE pa): {name}")


def setup_primeone(here: Path, cfg: dict) -> dict:
    changed = False
    if not cfg.get("erp_url"):
        cfg["erp_url"] = "https://erp.primadz.com"
        changed = True
    if not cfg.get("runner_token"):
        cfg["runner_token"] = input("I-paste ang PNP_RUNNER_TOKEN (galing sa admin): ").strip()
        changed = True
    # Hindi na nagse-save ng PrimeOne username/password; binubura ang dating naka-save (2026-12-01)
    for key in ("primeone_username", "primeone_password"):
        if key in cfg:
            del cfg[key]
            changed = True
    if not cfg.get("primeone_runner_id"):
        base = cfg.get("runner_id") or input("Pangalan ng PC na ito (hal. SP-PC1): ").strip() or "PC"
        cfg["primeone_runner_id"] = f"{base}-TPL"
        changed = True
    if changed:
        (here / "config.json").write_text(json.dumps(cfg, indent=2), encoding="utf-8")
        print("[OK] Na-save sa config.json")
    return cfg


def launch(pw, here: Path):
    # Google Chrome (o Edge) muna, hindi ang Chromium ng Playwright: mas madalas magbigay ng mahirap na
    # reCAPTCHA ang Google sa Chromium. Ang encoder pa rin ang sumasagot ng reCAPTCHA.
    for channel in (["chrome", None] if sys.platform == "darwin" else ["chrome", "msedge", None]):
        try:
            kw = {"headless": False, "no_viewport": True}
            if channel:
                kw["channel"] = channel
            ctx = with_sandbox(pw.chromium.launch_persistent_context, str(here / "primeone-profile"), **kw)
            ctx.on("page", lambda pg: pg.on("dialog", lambda d: None))
            return ctx
        except Exception as e:
            print(f"Hindi mabuksan ang {channel or 'chromium'}: {str(e).splitlines()[0]}")
    return None


BUSY: set = set()  # nakikita ng Smart Encoder: hindi isinasara habang may TPL na ine-encode


def hold_single_instance(here: Path) -> bool:
    """Isang PrimeOne lang bawat PC (iisang browser profile). Ang primeone.lock ay ina-update bawat 30s
    habang bukas; kapag sariwa pa, may bukas nang PrimeOne (sa Smart Encoder o sa run-primeone.bat)."""
    import threading
    lock = here / "primeone.lock"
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
    threading.Thread(target=touch, daemon=True, name="primeone-lock").start()
    return True


def make_logger(here: Path, log_print=print, prefix: str = ""):
    log_dir = here / "logs"
    log_dir.mkdir(exist_ok=True)

    def log(msg: str):
        line = f"{datetime.now():%H:%M:%S} {prefix}{msg}"
        try:
            log_print(line)
        except Exception:
            pass
        try:
            with open(log_dir / f"primeone_{datetime.now():%Y%m%d}.log", "a", encoding="utf-8") as f:
                f.write(line + "\n")
        except OSError:
            pass
    return log


def run_queue(here: Path, q: TplQueue, log, inline: bool = False):
    """Kinukuha sa ERP ang TPL na para sa PC na ito, isa-isa. Walang browser habang naghihintay.
    inline=True: tumatakbo sa loob ng Smart Encoder (run.bat); ang STOP ay hindi nagsasara ng program."""
    log_dir = here / "logs"
    from playwright.sync_api import sync_playwright
    with sync_playwright() as pw:
        # Walang browser hangga't walang Encode: bubukas lang ang PrimeOne kapag pinindot ang Encode sa ERP
        # (TPL POS and Database), tapos diretso sa automation. Isinasara ulit kapag wala nang nakapila.
        ctx = page = po = None
        idle_since = None
        waiting = False

        def close_browser():
            nonlocal ctx, page, po
            if ctx is not None:
                try:
                    ctx.close()
                except Exception:
                    pass
            ctx = page = po = None

        try:
            while True:
                try:
                    item, busy = q.claim() if work_hint.should_ask("tpl") else (None, None)
                except Exception as e:
                    log(f"Hindi makuha ang pila sa ERP (susubukan ulit): {e}")
                    time.sleep(POLL_SECONDS * 3)
                    continue
                if not item:
                    if ctx is not None and idle_since and time.time() - idle_since > IDLE_CLOSE_SECONDS:
                        close_browser()
                        log("Isinara ang PrimeOne browser (wala nang nakapila).")
                    if not waiting:
                        log(f"May ine-encode sa ibang PC ({busy.get('runnerId')}: {busy.get('customerName')})."
                            if busy else "Naghihintay ng Encode mula sa ERP (TPL POS and Database)...")
                        waiting = True
                    work_hint.sleep("tpl", POLL_SECONDS)
                    continue
                waiting = False
                idle_since = None
                BUSY.add(item["id"])
                try:
                    if ctx is None or page is None or page.is_closed():
                        close_browser()
                        ctx = launch(pw, here)
                        if ctx is None:
                            q.result(item["id"], "ERROR", "Hindi mabuksan ang browser sa PC na ito (i-install ang Google Chrome).")
                            log("[X] Hindi mabuksan ang browser. I-install ang Google Chrome.")
                            time.sleep(POLL_SECONDS * 3)
                            continue
                        page = ctx.pages[0] if ctx.pages else ctx.new_page()
                        po = PrimeOne(page, log)
                    po.ensure_login()
                    process(po, q, item)
                except StopAll as e:
                    if "Isinara" in str(e):
                        # Isinara ng encoder ang browser: hindi ito ie-encode ulit nang kusa (i-Encode ulit sa ERP)
                        q.result(item["id"], "ERROR", "Isinara ang PrimeOne browser bago matapos; i-Encode ulit.")
                        log(f"Isinara ang browser: {item.get('customerName', '')}")
                        close_browser()
                        continue
                    if inline:
                        # Sa loob ng Smart Encoder: STOP = itigil ang TPL na ito lang (hindi ibabalik sa pila)
                        q.result(item["id"], "ERROR", "Itinigil sa STOP; i-Encode ulit sa ERP kapag handa na.")
                        log(f"Itinigil (STOP): {item.get('customerName', '')}")
                        close_browser()
                        continue
                    q.result(item["id"], "QUEUED", "Itinigil ang program; ibinalik sa pila")
                    raise
                except Exception as e:
                    msg = str(e).splitlines()[0][:300] if str(e) else type(e).__name__
                    log(f"ERROR: {msg}")
                    try:
                        page.screenshot(path=str(log_dir / f"primeone_error_{datetime.now():%H%M%S}.png"))
                    except Exception:
                        pass
                    try:
                        q.result(item["id"], "ERROR", msg)
                    except Exception:
                        pass
                finally:
                    BUSY.discard(item["id"])
                idle_since = time.time()
        finally:
            close_browser()


def start_in_background(pc_runner_id: str, cfg: dict, here: Path, log_print=print) -> bool:
    """PrimeOne (TPL) sa loob ng Smart Encoder: kasama na sa run.bat, walang hiwalay na window.
    Runner ID = "<PC ID>-TPL", kaya ang Encode na pinindot sa ERP ng PC na ito ay dito lang mapupunta."""
    import threading
    if not hold_single_instance(here):
        log_print("PrimeOne (TPL): bukas na sa ibang window (run-primeone.bat); hindi na sinimulan dito.")
        return False
    log = make_logger(here, log_print, "[TPL] ")
    q = TplQueue(cfg["erp_url"], cfg["runner_token"], f"{pc_runner_id}-TPL")
    work_hint.tpl_runner_id = q.runner_id  # isasama sa heartbeat ng PNP

    def worker():
        while True:  # kapag may hindi inaasahang error, magsisimula ulit pagkalipas ng ilang segundo
            try:
                run_queue(here, q, log, inline=True)
            except Exception as e:
                log(f"Nag-restart ang PrimeOne dahil sa error: {str(e).splitlines()[0][:200] if str(e) else e}")
            time.sleep(10)

    threading.Thread(target=worker, daemon=True, name="primeone").start()
    return True


def main():
    """Lumang paraan (run-primeone.bat): hiwalay na window. Hindi na kailangan: kasama na ito sa run.bat."""
    here = Path(__file__).resolve().parent
    if not hold_single_instance(here):
        print("Bukas na ang PrimeOne TPL encoder (sa Smart Encoder o sa ibang window). Isara ito kung gusto mong buksan ulit.")
        time.sleep(5)
        return
    cfg = load_config(here)
    print(f"PrimeOne TPL Smart Encoder bersyon {VERSION}")
    self_update(cfg, here, entry="primeone_encoder.py")
    try:
        cfg = setup_primeone(here, cfg)
    except (EOFError, KeyboardInterrupt):
        return
    pc = str(cfg.get("runner_id") or "").strip()
    q = TplQueue(cfg["erp_url"], cfg["runner_token"], f"{pc}-TPL" if pc else cfg["primeone_runner_id"])
    try:
        run_queue(here, q, make_logger(here))
    except (StopAll, KeyboardInterrupt) as e:
        print("Itinigil:", e)
    finally:
        try:
            (here / "primeone.lock").unlink()
        except OSError:
            pass


if __name__ == "__main__":
    main()

"""NBI Clearance TRIAL: magbukas ng clearance.nbi.gov.ph sa naka-install na Google Chrome,
punan ang register form, at itala ang bawat page (screenshot + listahan ng field).

PATAKARAN (huwag baguhin):
- Awtomatikong pinipindot ang mga popup, ayon sa TITLE ng modal: I AGREE (Data Privacy),
  CLOSE (Advisory, Delivery promo), AGREE (Terms), at Not now (Update your password).
  HINDI ginagalaw ang modal ng SAVE INFORMATION (check details + SAVE): ang encoder ang bahala.
- Ang TAO ang sasagot ng reCAPTCHA, magta-type ng PASSWORD, maglalagay ng OTP,
  at magbubukas ng activation link. Hindi ito ginagawa ng script.
- HINDI pumipili ng payment at HINDI nagbabayad. May harang (route) na humaharang sa
  anumang hindi-GET na request na mukhang payment.
- Walang personal na detalye sa output na field list (pangalan/uri/options lang, hindi value).
  Ang screenshot ay MAY personal na detalye: nasa OUTPUT folder sa labas ng repo.

Gamit:
  python tools/nbi_trial.py --out <folder sa labas ng repo> [--customer <customer.json>]

Mga command (i-type sa terminal, o isulat sa <out>/cmd.txt, isang command bawat linya):
  reg            punan ang register form mula sa customer.json (walang password, walang click)
  snap <label>   screenshot + field list + page text ng kasalukuyang page
  branch <hanap> i-type sa 'Select NBI Branch' at ilista ang lumabas (hindi pumipili)
  find           hanapin sa page ang mga NBI branch na kailangan (San Pablo, Sta. Rosa, ...)
  click <text>   pindutin ang button/link na eksaktong ganito ang text (hindi payment)
  go <path>      pumunta sa https://clearance.nbi.gov.ph<path> (hal. go /profile)
  url            ipakita ang kasalukuyang URL
  quit           isara
"""
import argparse
import json
import queue
import re
import sys
import threading
import time
from datetime import datetime
from pathlib import Path

from playwright.sync_api import sync_playwright

SITE = "https://clearance.nbi.gov.ph"
BRANCH_WORDS = ["SAN PABLO", "STA. ROSA", "STA ROSA", "SANTA ROSA", "CALAMBA", "LLANAS", "V-MALL", "VMALL", "VISTA MALL"]
PAYMENT_RE = re.compile(r"pay|gcash|paymaya|maya|dragonpay|ecpay|seveneleven|7-eleven|checkout|otc", re.I)


def log(out: Path, msg: str) -> None:
    line = f"[{datetime.now():%H:%M:%S}] {msg}"
    print(line, flush=True)
    with open(out / "trial.log", "a", encoding="utf-8") as f:
        f.write(line + "\n")


ALLOW_PAYMENT_OPTION = False  # --allow-payment-option: puwedeng pumili ng payment option (GCash)


def block_payment(route, request):
    """Harang: walang hindi-GET na request na mukhang payment ang lalabas,
    maliban kung pinayagan ang pagpili ng payment option (hindi pa rin nagbabayad ang program)."""
    if not ALLOW_PAYMENT_OPTION and request.method != "GET" and PAYMENT_RE.search(request.url):
        print(f"!!! HINARANG ang payment request: {request.method} {request.url}", flush=True)
        return route.abort()
    return route.continue_()


FIELD_JS = """
() => {
  const vis = el => !!(el.offsetWidth || el.offsetHeight || el.getClientRects().length);
  const label = el => {
    if (el.id) { const l = document.querySelector(`label[for="${el.id}"]`); if (l) return l.innerText.trim(); }
    const p = el.closest('.form-group, .field, div');
    const l = p && p.querySelector('label');
    return l ? l.innerText.trim() : '';
  };
  const out = [];
  document.querySelectorAll('input, select, textarea, button').forEach(el => {
    if (!vis(el)) return;
    const o = {tag: el.tagName.toLowerCase(), type: el.type || '', name: el.name || '', id: el.id || '',
               placeholder: el.placeholder || '', required: !!el.required, label: label(el)};
    if (el.tagName === 'BUTTON') o.text = el.innerText.trim().slice(0, 80);
    if (el.tagName === 'SELECT') o.options = [...el.options].map(x => ({value: x.value, text: x.text.trim()}));
    out.push(o);
  });
  // react-select / listbox na bukas
  const opts = [...document.querySelectorAll('[role=option], [class*="option"]')]
      .filter(vis).map(e => e.innerText.trim()).filter(Boolean);
  const links = [...document.querySelectorAll('a')].filter(vis)
      .map(a => ({text: a.innerText.trim().slice(0, 60), href: a.getAttribute('href')})).filter(a => a.text);
  return {fields: out, listOptions: [...new Set(opts)], links};
}
"""


# Mga popup na awtomatikong pinipindot (desisyon ni Christian 2026-12-02).
# Hindi kasama: CHANGE PASSWORD, DECLINE, SUBMIT/SIGN UP, at anumang payment.
AUTO_MODAL_JS = """
() => {
  // Bawat button ay pinipindot LANG sa modal na tugma ang title. Ang CLOSE sa ibang modal
  // (hal. ang "check details" ng SAVE INFORMATION, na may SAVE button) ay HINDI ginagalaw.
  const RULES = [
    {btn: 'I AGREE', title: /DATA PRIVACY/i},
    {btn: 'CLOSE', title: /ADVISORY/i},
    {btn: 'CLOSE', title: /DELIVERY NOW AVAILABLE/i},
    {btn: 'AGREE', title: /TERMS/i},
  ];
  const vis = el => !!(el.offsetWidth || el.offsetHeight || el.getClientRects().length);
  const modals = [...document.querySelectorAll('.modal, [role=dialog], .modal-dialog, .swal2-popup')].filter(vis);
  for (const m of modals) {
    const title = ((m.querySelector('h1,h2,h3,h4,h5,.modal-title') || {}).innerText || '').trim();
    for (const b of m.querySelectorAll('button, a')) {
      const t = (b.innerText || '').trim().toUpperCase();
      if (RULES.some(r => r.btn === t && r.title.test(title)) && vis(b) && !b.disabled) {
        b.click();
        return t + ' | ' + title.trim().slice(0, 60);
      }
    }
  }
  // "Update your password" (sa /profile) ay hindi .modal: hanapin ang "Not now" kahit saan
  for (const b of document.querySelectorAll('button, a, span, div')) {
    if (b.children.length === 0 && (b.innerText || '').trim().toUpperCase() === 'NOT NOW' && vis(b)) {
      b.click();
      return 'NOT NOW | Update your password';
    }
  }
  return null;
}
"""

CLICK_TEXT_JS = """
([txt, allowGcash]) => {
  const vis = el => !!(el.offsetWidth || el.offsetHeight || el.getClientRects().length);
  const want = txt.trim().toUpperCase();
  // GCash + Proceed (lalabas ang Reference #) ay puwede lang kapag --allow-payment-option.
  // Ang ibang payment option ay laging harang. Hindi kailanman nagbabayad ang program.
  if ((want === 'GCASH' || want === 'PROCEED') && !allowGcash)
    return 'TINANGGIHAN (kailangan ng --allow-payment-option)';
  if (want !== 'GCASH' && want !== 'PROCEED' && /PAY|MAYA|PROCEED|CARD|BANK|ELEVEN|CASH PAYMENTS/.test(want))
    return 'TINANGGIHAN (payment)';
  for (const b of document.querySelectorAll('button, a, [role=button], span, div, label')) {
    if (b.children.length === 0 && (b.innerText || '').trim().toUpperCase() === want && vis(b)) {
      b.click(); return 'na-click: ' + txt;
    }
  }
  return 'walang nakita: ' + txt;
}
"""


def auto_modals(page, out: Path) -> None:
    try:
        hit = page.evaluate(AUTO_MODAL_JS)
    except Exception:
        return
    if hit:
        log(out, f"AUTO-CLICK popup: {hit}")


def snap(page, out: Path, label: str, n: list) -> None:
    n[0] += 1
    safe = re.sub(r"[^A-Za-z0-9_-]+", "-", label or "page").strip("-") or "page"
    base = out / f"{n[0]:02d}-{safe}"
    page.screenshot(path=str(base) + ".png", full_page=True)
    data = page.evaluate(FIELD_JS)
    data["url"] = page.url
    data["title"] = page.title()
    data["time"] = datetime.now().isoformat(timespec="seconds")
    (Path(str(base) + ".json")).write_text(json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8")
    (Path(str(base) + ".txt")).write_text(page.inner_text("body"), encoding="utf-8")
    log(out, f"SNAP {base.name}: {page.url} | {len(data['fields'])} field, {len(data['listOptions'])} list option")


def find_branches(page, out: Path) -> None:
    texts = page.evaluate(FIELD_JS)
    pool = texts["listOptions"][:]
    for f in texts["fields"]:
        pool += [o["text"] for o in f.get("options", [])]
    pool += page.inner_text("body").splitlines()
    hits = sorted({t.strip() for t in pool if any(w in t.upper() for w in BRANCH_WORDS)})
    log(out, "BRANCH na nakita: " + (" | ".join(hits) if hits else "(wala; buksan muna ang dropdown, tapos find ulit)"))


def branch_search(page, query: str, out: Path) -> None:
    """Buksan ang 'Select NBI Branch' (react-select), i-type ang hanap, at itala ang mga option.
    Hindi pumipili: gamitin ang 'click <eksaktong pangalan>' para pumili."""
    ctl = page.locator(".Select-control, [class*='-control'], [class*='select__control']").first
    ctl.click()
    inp = page.locator(".Select-input input, [class*='-control'] input, [class*='select__input'] input").first
    inp.fill("")
    inp.type(query, delay=60)
    page.wait_for_timeout(1200)
    opts = page.locator(".Select-option, [class*='-option'], [role=option]").all_inner_texts()
    log(out, f"BRANCH '{query}': " + (" || ".join(o.replace(chr(10), ' / ') for o in opts) or "(walang lumabas)"))


def fill_register(page, cust: dict, out: Path) -> None:
    """Pinupunan lang ang mga text/select. Walang password, walang checkbox, walang click."""
    form = page.locator("form").filter(has=page.locator("input[name=first_name]")).first
    sel = {
        "gender": cust["gender"].upper(),
        "civil_status": cust["civil_status"].upper(),
        "birth_date_year": cust["birth_date"][:4],
        "birth_date_month": cust["birth_date"][5:7],
        "birth_date_day": cust["birth_date"][8:10],
    }
    for name, val in sel.items():
        form.locator(f"select[name={name}]").select_option(val)
    texts = {
        "first_name": cust["first_name"].upper(),
        "middle_name": cust.get("middle_name", "").upper(),
        "last_name": cust["last_name"].upper(),
        "mobile": cust["mobile"],
        "email": cust["email"],
    }
    for name, val in texts.items():
        if val:
            form.locator(f"input[name={name}]").fill(val)
    log(out, "REG: napunan ang register form. TAO: password, Terms (AGREE), reCAPTCHA, SIGN UP, OTP.")


def stdin_reader(q: queue.Queue) -> None:
    for line in sys.stdin:
        q.put(line.strip())


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", required=True, help="folder ng output (sa LABAS ng repo)")
    ap.add_argument("--customer", help="customer.json (sa LABAS ng repo)")
    ap.add_argument("--start", default="/", help="unang path, hal. /profile kapag naka-login na")
    ap.add_argument("--profile", help="Chrome profile folder (default: <out>/chrome-profile)")
    ap.add_argument("--allow-payment-option", action="store_true",
                    help="payagan ang pagpili ng GCash para lumabas ang Reference # (encoder ang magbabayad)")
    a = ap.parse_args()
    global ALLOW_PAYMENT_OPTION
    ALLOW_PAYMENT_OPTION = a.allow_payment_option

    out = Path(a.out).resolve()
    repo = Path(__file__).resolve().parent.parent
    if repo in out.parents or out == repo:
        sys.exit("Ilagay ang --out sa LABAS ng repo (may personal na detalye ang screenshot).")
    out.mkdir(parents=True, exist_ok=True)
    profile = Path(a.profile) if a.profile else out / "chrome-profile"
    cmd_file = out / "cmd.txt"
    cmd_file.write_text("", encoding="utf-8")

    q: queue.Queue = queue.Queue()
    threading.Thread(target=stdin_reader, args=(q,), daemon=True).start()
    n = [len(list(out.glob("[0-9][0-9]-*.png")))]

    with sync_playwright() as p:
        ctx = p.chromium.launch_persistent_context(
            str(profile), channel="chrome", headless=False, no_viewport=True,
            args=["--start-maximized"],
        )
        ctx.route("**/*", block_payment)
        page = ctx.pages[0] if ctx.pages else ctx.new_page()
        ctx.on("page", lambda pg: log(out, f"BAGONG TAB: {pg.url}"))
        page.on("framenavigated", lambda fr: fr == page.main_frame and log(out, f"URL: {fr.url}"))
        try:
            page.goto(SITE + a.start, wait_until="domcontentloaded", timeout=90000)
        except Exception as e:
            log(out, f"Mabagal ang site ({e.__class__.__name__}); tuloy lang, tingnan ang Chrome.")
        log(out, "Bukas na ang NBI site. Mga command: reg | snap <label> | find | go <path> | url | quit")

        done = 0
        while True:
            # Pinakabagong tab ng NBI ang aktibo (hindi ang blangkong tab o email)
            nbi = [pg for pg in ctx.pages if "nbi.gov.ph" in pg.url]
            if nbi:
                page = nbi[-1]
            elif ctx.pages:
                page = ctx.pages[-1]
            cmds = []
            try:
                while True:
                    cmds.append(q.get_nowait())
            except queue.Empty:
                pass
            lines = cmd_file.read_text(encoding="utf-8-sig").splitlines()
            cmds += lines[done:]
            done = len(lines)
            for c in filter(None, cmds):
                verb, _, arg = c.partition(" ")
                try:
                    if verb == "quit":
                        log(out, "Isinasara.")
                        ctx.close()
                        return
                    elif verb == "reg":
                        cust = json.loads(Path(a.customer).read_text(encoding="utf-8"))
                        fill_register(page, cust, out)
                    elif verb == "snap":
                        snap(page, out, arg, n)
                    elif verb == "click":
                        log(out, "CLICK " + page.evaluate(CLICK_TEXT_JS, [arg, ALLOW_PAYMENT_OPTION]))
                    elif verb == "branch":
                        branch_search(page, arg, out)
                    elif verb == "find":
                        find_branches(page, out)
                    elif verb == "go":
                        page.goto(SITE + arg, wait_until="domcontentloaded", timeout=90000)
                    elif verb == "url":
                        log(out, f"URL ngayon: {page.url}")
                    else:
                        log(out, f"Hindi kilalang command: {c}")
                except Exception as e:  # tuloy lang; trial ito
                    log(out, f"ERROR sa '{c}': {e}")
            if "nbi.gov.ph" in page.url:
                auto_modals(page, out)
            try:
                page.wait_for_timeout(500)
            except Exception:
                if not ctx.pages:
                    log(out, "Sarado na ang Chrome.")
                    return
                time.sleep(0.5)


if __name__ == "__main__":
    main()

"""Umagang pagsusuri ng mga website na ginagamit ng Smart Encoder (NBI, PNP Clearance, PrimeOne, webmail).

Isang beses bawat araw (pagkatapos ng 6:00 AM, oras ng Maynila): binubuksan ang mga PUBLIKONG pahina (bago mag-login),
kinukuha ang "fingerprint" (mga field, button, pamagat ng popup, bayad), at ikinukumpara sa huling alam. Kapag may
nagbago, iuulat sa ERP (banner para sa lahat ng staff: "Paki-inform si Ian"). Kapag walang nagbago: walang ulat.

Hindi gumagawa ng account, hindi nagsa-sign in, hindi nagsa-submit ng kahit ano. Ang mga pahinang kailangan ng login
(profile, appointment, bayad) ay hindi nasasaklaw.
"""
from __future__ import annotations

import hashlib
import json
import re
import threading
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path

PH_TZ = timezone(timedelta(hours=8))
START_HOUR = 6  # hindi tatakbo bago mag-6:00 AM (Maynila)
RETRY_SECONDS = 30 * 60
# Kapag hindi mabuksan ang page (HTTP 500, timeout, atbp.): susubukan ulit pagkalipas ng 2 min, tapos 10 min pa.
# Iuulat lang na "down" kapag pumalya pa rin sa lahat ng subok (para hindi lumabas ang saglit na pag-down).
PAGE_RETRY_DELAYS = (120, 600)
SITES = [
    {"id": "nbi", "name": "NBI Clearance", "pages": ["https://clearance.nbi.gov.ph/"]},
    {"id": "pnp", "name": "PNP Clearance",
     "pages": ["https://pnpclearance.ph/signin", "https://pnpclearance.ph/register"]},
    {"id": "primeone", "name": "PrimeOne", "pages": ["https://primeone.com.ph/"]},
    # Hinaharang ng Hostinger ang automatic na pag-check (laging HTTP 403 kahit maayos): hindi problema.
    {"id": "webmail", "name": "Hostinger Webmail", "pages": ["https://webmail.hostinger.com/"], "blocked_ok": [403]},
]

# Sa loob ng page: kinukuha ang fingerprint. Mga popup: binabasa muna ang title + text, saka isinasara (para lumabas ang susunod).
FINGERPRINT_JS = r"""
() => {
  const vis = el => !!(el.offsetWidth || el.offsetHeight || el.getClientRects().length);
  const norm = t => (t || '').replace(/\s+/g, ' ').trim();
  const out = {title: norm(document.title), inputs: [], selects: {}, buttons: [], headings: [], fees: []};
  const inputs = new Set();
  document.querySelectorAll('input, textarea, select').forEach(el => {
    const type = (el.getAttribute('type') || (el.tagName === 'INPUT' ? 'text' : el.tagName)).toLowerCase();
    if (type === 'hidden') return;
    const key = norm(el.getAttribute('name') || el.id || el.getAttribute('placeholder') || '');
    if (key) inputs.add(el.tagName.toLowerCase() + ':' + type + ':' + key.slice(0, 60));
  });
  out.inputs = [...inputs].sort();
  document.querySelectorAll('select').forEach(el => {
    const name = el.getAttribute('name') || el.id || '';
    if (!name || /year|taon/i.test(name)) return;  // nagbabago taon-taon: hindi pagbabago ng site
    const opts = [...el.options].map(o => norm(o.text)).filter(Boolean);
    if (opts.length && opts.length <= 80) out.selects[name.slice(0, 60)] = opts.map(o => o.slice(0, 60));
  });
  const btns = new Set();
  document.querySelectorAll('button, input[type=submit], input[type=button], [role=button]').forEach(el => {
    if (el.closest('.modal, [role=dialog]')) return;
    const t = norm(el.innerText || el.value || '').toUpperCase().slice(0, 50);
    if (t) btns.add(t);
  });
  out.buttons = [...btns].sort();
  const heads = new Set();
  document.querySelectorAll('h1, h2, h3, h4').forEach(el => {
    if (el.closest('.modal, [role=dialog]')) return;
    const t = norm(el.innerText).toUpperCase().slice(0, 100);
    if (t) heads.add(t);
  });
  out.headings = [...heads].sort();
  const fees = new Set();
  (document.body.innerText.match(/(?:₱|PHP|PHP\.|P)\s?\d[\d,]*(?:\.\d{2})?/gi) || []).forEach(f => fees.add(f.replace(/\s+/g, '').toUpperCase()));
  out.fees = [...fees].sort();
  return out;
}
"""

MODALS_JS = r"""
() => {
  const vis = el => !!(el.offsetWidth || el.offsetHeight || el.getClientRects().length);
  const norm = t => (t || '').replace(/\s+/g, ' ').trim();
  const m = [...document.querySelectorAll('.modal, [role=dialog], .modal-dialog, .swal2-popup')].filter(vis)[0];
  if (!m) return null;
  const title = norm((m.querySelector('h1,h2,h3,h4,h5,.modal-title') || {}).innerText).slice(0, 100);
  const text = norm(m.innerText);
  let clicked = false;
  for (const b of m.querySelectorAll('button, a')) {
    const t = norm(b.innerText).toUpperCase();
    if (['I AGREE', 'AGREE', 'CLOSE', 'OK', 'NOT NOW', 'GOT IT'].includes(t) && vis(b) && !b.disabled) { b.click(); clicked = true; break; }
  }
  return {title, text, clicked};
}
"""


def sha(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def canonical(obj) -> str:
    return json.dumps(obj, sort_keys=True, ensure_ascii=False, separators=(",", ":"))


def manila_now(now: datetime | None = None) -> datetime:
    return (now or datetime.now(timezone.utc)).astimezone(PH_TZ)


def should_run(now: datetime, state: dict) -> bool:
    """Isang beses bawat araw, pagkatapos ng 6:00 AM (Maynila)."""
    local = manila_now(now)
    return local.hour >= START_HOUR and state.get("lastRunDate") != local.strftime("%Y-%m-%d")


def fingerprint_page(page) -> dict:
    """Binabasa ang page (kasama ang mga popup, sunod-sunod) nang hindi nagsa-submit ng anuman."""
    modals = []
    for _ in range(8):
        try:
            m = page.evaluate(MODALS_JS)
        except Exception:
            m = None
        if not m:
            break
        modals.append({"title": m["title"], "hash": sha(m["text"])[:16]})
        if not m["clicked"]:
            break
        page.wait_for_timeout(1300)
    try:
        fp = page.evaluate(FINGERPRINT_JS)
    except Exception as e:
        fp = {"error": str(e).splitlines()[0][:120]}
    fp["modals"] = sorted(modals, key=lambda x: x["title"])
    return fp


def diff_page(url: str, old: dict, new: dict) -> list[dict]:
    """Listahan ng pagbabago: [{kind: ADDED|REMOVED|CHANGED, text}]."""
    where = re.sub(r"^https?://[^/]+", "", url) or "/"
    out: list[dict] = []

    def add(kind, text):
        out.append({"kind": kind, "text": f"{where}: {text}"[:300]})

    def set_diff(label, a, b):
        for x in sorted(set(b) - set(a)):
            add("ADDED", f"{label} '{x}'")
        for x in sorted(set(a) - set(b)):
            add("REMOVED", f"{label} '{x}'")

    if old.get("title") != new.get("title"):
        add("CHANGED", f"page title '{old.get('title')}' -> '{new.get('title')}'")
    set_diff("field", old.get("inputs", []), new.get("inputs", []))
    set_diff("button", old.get("buttons", []), new.get("buttons", []))
    set_diff("heading", old.get("headings", []), new.get("headings", []))
    set_diff("amount", old.get("fees", []), new.get("fees", []))
    for name in sorted(set(old.get("selects", {})) | set(new.get("selects", {}))):
        a, b = old.get("selects", {}).get(name), new.get("selects", {}).get(name)
        if a is None:
            add("ADDED", f"dropdown '{name}'")
        elif b is None:
            add("REMOVED", f"dropdown '{name}'")
        else:
            set_diff(f"option in '{name}'", a, b)
    old_m = {m["title"]: m["hash"] for m in old.get("modals", [])}
    new_m = {m["title"]: m["hash"] for m in new.get("modals", [])}
    for t in sorted(set(new_m) - set(old_m)):
        add("ADDED", f"popup '{t}'")
    for t in sorted(set(old_m) - set(new_m)):
        add("REMOVED", f"popup '{t}'")
    for t in sorted(set(new_m) & set(old_m)):
        if new_m[t] != old_m[t]:
            add("CHANGED", f"popup text changed '{t}'")
    return out


def diff_site(site: dict, old: dict | None, new: dict) -> list[dict]:
    """old/new: {url: fingerprint}. Hindi nilalagyan ng pagbabago ang page na walang lumang record (unang beses)."""
    changes: list[dict] = []
    for url, fp in new.items():
        if fp.get("error"):
            continue  # iniuulat nang hiwalay bilang ERROR
        before = (old or {}).get(url)
        if before and not before.get("error"):
            changes.extend(diff_page(url, before, fp))
    return changes


def build_report(site: dict, changes: list[dict], new: dict, runner_id: str, now: datetime | None = None) -> dict:
    # Ang hash ay galing sa BAGONG estado ng site (hindi sa diff): ang ibang PC na may parehong bagong estado ay
    # magiging iisang abiso lang sa ERP.
    return {
        "siteId": site["id"], "siteName": site["name"], "url": site["pages"][0],
        "hash": sha(site["id"] + canonical(new))[:32],
        "checkedAt": (now or datetime.now(timezone.utc)).astimezone(timezone.utc).isoformat(),
        "changes": changes[:40], "runnerId": runner_id,
    }


class State:
    def __init__(self, path: Path):
        self.path = path
        self.data: dict = {"lastRunDate": "", "baseline": {}, "pending": []}
        try:
            loaded = json.loads(path.read_text(encoding="utf-8"))
            if isinstance(loaded, dict):
                self.data.update(loaded)
        except Exception:
            pass

    def save(self):
        try:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            tmp = self.path.with_suffix(".tmp")
            tmp.write_text(json.dumps(self.data, ensure_ascii=False, indent=1), encoding="utf-8")
            tmp.replace(self.path)
        except OSError:
            pass


def launch_browser(pw):
    """Naka-install na Chrome (headless); Edge; bundled Chromium kung wala."""
    for channel in ("chrome", "msedge", None):
        try:
            if channel:
                return pw.chromium.launch(channel=channel, headless=True)
            return pw.chromium.launch(headless=True)
        except Exception:
            continue
    return None


def _open_page(ctx, url: str, blocked_ok=()):
    """("ok", fingerprint) | ("blocked", None) | ("error", text). Hindi nagsa-submit ng kahit ano."""
    page = ctx.new_page()
    seen = {"status": 0}

    def on_response(r):
        try:
            if r.request.resource_type == "document" and r.frame == page.main_frame:
                seen["status"] = r.status
        except Exception:
            pass

    page.on("response", on_response)
    try:
        try:
            resp = page.goto(url, wait_until="domcontentloaded", timeout=60000)
        except Exception:
            # Walang laman ang error page (hal. 403/503 na walang body): may HTTP status pa rin sa response
            if seen["status"] >= 400:
                resp = None
            else:
                raise
        status = resp.status if resp else seen["status"]
        if status in blocked_ok:
            return "blocked", None
        if status >= 400 or status == 0:
            return "error", f"{url} returned HTTP {status}"
        page.wait_for_timeout(3500)  # React: hintayin ang render
        return "ok", fingerprint_page(page)
    except Exception as e:
        return "error", f"{url} could not be opened: {str(e).splitlines()[0][:120]}"
    finally:
        try:
            page.close()
        except Exception:
            pass


def _check_pages(browser, site: dict, urls: list[str]) -> tuple[dict, dict]:
    """({url: fingerprint}, {url: error text}) para sa mga `urls` ng isang site."""
    fps, errors = {}, {}
    ctx = browser.new_context(viewport={"width": 1366, "height": 900})
    try:
        for url in urls:
            kind, val = _open_page(ctx, url, tuple(site.get("blocked_ok", ())))
            if kind == "ok":
                fps[url] = val
            elif kind == "error":
                errors[url] = val
    finally:
        try:
            ctx.close()
        except Exception:
            pass
    return fps, errors


def check_all(browser, sites=SITES, log=print, retry_delays=PAGE_RETRY_DELAYS, sleep=time.sleep) -> dict:
    """{site_id: {"fps": {url: fingerprint}, "errors": [text]}}. Hindi nagsa-submit ng kahit ano.
    Ang mga page na hindi nabuksan ay sinusubukan ulit (retry_delays segundo ang pagitan); ang natitirang palya lang
    ang nagiging "errors"."""
    results, failed = {}, {}
    for site in sites:
        fps, errors = _check_pages(browser, site, list(site["pages"]))
        results[site["id"]] = {"fps": fps, "errors": errors}
        if errors:
            failed[site["id"]] = site
    tries = 1
    for delay in retry_delays:
        if not failed:
            break
        log(f"Site check: {', '.join(s['name'] for s in failed.values())} could not be opened. Retrying in {delay // 60 or 1} min.")
        sleep(delay)
        tries += 1
        for sid, site in list(failed.items()):
            res = results[sid]
            fps, errors = _check_pages(browser, site, list(res["errors"]))
            res["fps"].update(fps)
            res["errors"] = errors
            if not errors:
                del failed[sid]
    total_wait = sum(retry_delays[:tries - 1])
    for site in sites:
        res = results[site["id"]]
        errs = list(res["errors"].values())
        if errs and tries > 1:
            errs = [f"{e} (still down after {tries} tries over {max(1, total_wait // 60)} min)" for e in errs]
        res["errors"] = errs
        log(f"Site check {site['name']}: {len(res['fps'])} page(s), {len(errs)} problem(s)")
    return results


def run_daily_check(state: State, results: dict, runner_id: str, post, log=print, sites=SITES, now: datetime | None = None):
    """Gumagawa ng mga ulat para sa may nagbago (o hindi mabuksan), sine-save ang bagong baseline, at ipinapadala sa ERP.
    Kapag pumalya ang pagpapadala, nananatili sa `pending` at susubukan ulit (hindi nawawala ang abiso)."""
    local = manila_now(now)
    for site in sites:
        res = results.get(site["id"])
        if not res:
            continue
        old = state.data["baseline"].get(site["id"])
        changes = diff_site(site, old, res["fps"]) if old else []
        for err in res["errors"]:
            changes.append({"kind": "ERROR", "text": err[:300]})
        # Ang baseline ay ina-update lang sa mga page na nabuksan nang maayos
        merged = dict(old or {})
        merged.update({u: fp for u, fp in res["fps"].items() if not fp.get("error")})
        if changes:
            report = build_report(site, changes, merged, runner_id, now)
            if res["errors"] and not any(c["kind"] != "ERROR" for c in changes):
                report["hash"] = sha(site["id"] + "ERROR" + local.strftime("%Y-%m-%d"))[:32]  # isang ulat bawat araw
            state.data["pending"].append(report)
            log(f"May nagbago sa {site['name']}: {len(changes)} item(s)")
        state.data["baseline"][site["id"]] = merged
    state.data["lastRunDate"] = local.strftime("%Y-%m-%d")
    state.save()
    flush_pending(state, post, log)


def flush_pending(state: State, post, log=print) -> bool:
    """Ipinapadala ang mga hindi pa naiulat. Totoo kung wala nang natira."""
    remaining = []
    for rep in state.data.get("pending", []):
        try:
            post(rep)
        except Exception as e:
            log(f"Hindi maipadala sa ERP ang abiso ({rep.get('siteName')}): {str(e)[:100]}. Susubukan ulit.")
            remaining.append(rep)
    state.data["pending"] = remaining
    state.save()
    return not remaining


def run_once(here: Path, runner_id: str, post, log=print, now: datetime | None = None) -> bool:
    """Bubukas ng headless browser, susuriin ang lahat ng site. Ibinabalik kung nagawa."""
    from playwright.sync_api import sync_playwright
    state = State(here / "site-watch" / "state.json")
    with sync_playwright() as pw:
        browser = launch_browser(pw)
        if browser is None:
            log("Site check: hindi mabuksan ang browser.")
            return False
        try:
            results = check_all(browser, log=log)
        finally:
            try:
                browser.close()
            except Exception:
                pass
    run_daily_check(state, results, runner_id, post, log, now=now)
    return True


def start_daily(here: Path, runner_id_fn, post, log=print, enabled: bool = True):
    """Daemon thread: tuwing 5 minuto, tinitingnan kung oras na (isang beses bawat araw pagkatapos ng 6:00 AM)."""
    if not enabled:
        return None

    def loop():
        time.sleep(90)  # hayaan munang mag-start ang encoder
        state_path = here / "site-watch" / "state.json"
        while True:
            try:
                state = State(state_path)
                if state.data.get("pending"):
                    flush_pending(state, post, log)
                if should_run(datetime.now(timezone.utc), state.data):
                    log("Umagang pagsusuri ng mga website...")
                    run_once(here, runner_id_fn(), post, log)
            except Exception as e:
                log(f"Site check error: {str(e)[:120]}")
                time.sleep(RETRY_SECONDS)
            time.sleep(300)

    t = threading.Thread(target=loop, daemon=True, name="site-watch")
    t.start()
    return t

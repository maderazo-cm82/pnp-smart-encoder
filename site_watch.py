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
SITES = [
    {"id": "nbi", "name": "NBI Clearance", "pages": ["https://clearance.nbi.gov.ph/"]},
    {"id": "pnp", "name": "PNP Clearance",
     "pages": ["https://pnpclearance.ph/signin", "https://pnpclearance.ph/register"]},
    {"id": "primeone", "name": "PrimeOne", "pages": ["https://primeone.com.ph/"]},
    {"id": "webmail", "name": "Hostinger Webmail", "pages": ["https://webmail.hostinger.com/"]},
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


def check_all(browser, sites=SITES, log=print) -> dict:
    """{site_id: {"fps": {url: fingerprint}, "errors": [text]}}. Hindi nagsa-submit ng kahit ano."""
    results = {}
    for site in sites:
        fps, errors = {}, []
        ctx = browser.new_context(viewport={"width": 1366, "height": 900})
        try:
            for url in site["pages"]:
                page = ctx.new_page()
                try:
                    resp = page.goto(url, wait_until="domcontentloaded", timeout=60000)
                    status = resp.status if resp else 0
                    if status >= 400 or status == 0:
                        errors.append(f"{url} returned HTTP {status}")
                        continue
                    page.wait_for_timeout(3500)  # React: hintayin ang render
                    fps[url] = fingerprint_page(page)
                except Exception as e:
                    errors.append(f"{url} could not be opened: {str(e).splitlines()[0][:120]}")
                finally:
                    try:
                        page.close()
                    except Exception:
                        pass
        finally:
            try:
                ctx.close()
            except Exception:
                pass
        results[site["id"]] = {"fps": fps, "errors": errors}
        log(f"Site check {site['name']}: {len(fps)} page(s), {len(errors)} problem(s)")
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

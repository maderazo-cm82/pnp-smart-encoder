"""
PNP Clearance Smart Encoder (pnpclearance.ph)
=============================================
Binabasa ang PNP_Clearance_Encoding_Template.xlsx at pinupunan ang:
  1) Registration  2) Login  3) Profile  4) Appointment
Ang duty encoder ang nag-a-approve sa bawat hindi-na-mababawing hakbang
(pinipindot niya mismo ang button ng site). Ang pagbabayad ay gagawin ng tao.

Takbo:  py pnp_encoder.py            (pipili ng Excel file)
        py pnp_encoder.py file.xlsx
"""
from __future__ import annotations

import csv
import os
import re
import sys
import threading
import time
import traceback
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

import captcha_watch
import erp_link
import taskbar_alert
import work_hint

# Bersyon ng program. Itaas ito bago i-upload sa ERP (Operations > Automation Updates).
VERSION = "2026.12.5.30"

BASE = "https://pnpclearance.ph"
PH_TZ = timezone(timedelta(hours=8))

# ---- Defaults kapag blangko (desisyon ng operations) ----
DEFAULTS = {
    "Height (cm)": "169",
    "Weight (kg)": "60",
    "Complexion": "Fair",
    "Educational Attainment": "Senior High School Graduate",
    "Occupation": "Others",
    "Religion": "Roman Catholic",
    "Blood Type": "Unknown",
}

# Mga Status na itutuloy ng app (resume)
RESUMABLE = ["Pending", "Ready", "Account Created", "Profile Saved"]
STEP_ORDER = ["Pending", "Account Created", "Profile Saved", "Appointment Saved"]

POLICE_STATIONS = {
    "cabuyao ps, laguna ppo": "043404000",
    "san pablo city ps, laguna ppo": "043424000",
}

SLOT_START = {"AM": (8, 0), "PM": (13, 0)}
SLOW_MO = 0  # ms sa pagitan ng bawat galaw ng browser (config: "slow_mo")

SLOT_LABEL = {"AM": "8:00 AM to 12:00 PM", "PM": "1:00 PM to 5:00 PM"}


# Sabay-sabay na encode (isang Chromium window bawat applicant): STOP sa isang window = STOP sa lahat
STOP_EVENT = threading.Event()
CAPTCHA_ALERT = True  # config "captcha_alert": huminto + alerto kapag may CAPTCHA (encoder ang sasagot)
RUN_STATE = {"busy": 0, "takeover": False}  # busy: ilang applicant ang bukas; takeover: pinalitan ng bagong bukas
LOG_LOCK = threading.Lock()
WEBMAIL_LOCK = threading.Lock()  # isa-isang password reset bawat PC (nagla-lock ang Hostinger webmail sa sabay-sabay na login)


class StopAll(Exception):
    """Pinindot ng encoder ang STOP o isinara ang browser."""


class Rejected(Exception):
    """Ni-reject ng encoder ang record sa isang approval."""


class NeedsStaff(Exception):
    """Background (QR auto-encode): kailangan ng tao (CAPTCHA, may account na, hindi tugma, atbp.).
    Hindi naghihintay ang background window: ERROR sa ERP, at ang staff ang tatapos."""


class EmailExists(Exception):
    """Sa CREATE ACCOUNT: "Registration failed. Email already exists." (may account na ang email)."""


EMAIL_EXISTS_RE = re.compile(r"already\s+exist|email\s+(is\s+)?(already\s+)?(taken|registered|used)|ginagamit", re.I)


# ======================================================================
# Helpers (walang browser) — sinusubok sa tests
# ======================================================================
def norm(s) -> str:
    return re.sub(r"\s+", " ", str(s or "")).strip().lower()


def cell_str(v) -> str:
    if v is None:
        return ""
    if isinstance(v, float) and v.is_integer():
        v = int(v)
    return str(v).strip()


def to_date(v) -> date | None:
    """Tumatanggap ng YYYY-MM-DD (pangunahin), MM/DD/YYYY, at mga katulad (may o walang leading zero)."""
    if v is None or v == "":
        return None
    if isinstance(v, datetime):
        return v.date()
    if isinstance(v, date):
        return v
    s = str(v).strip()[:10] if re.match(r"^\d{4}-\d{1,2}-\d{1,2}T", str(v).strip()) else str(v).strip()
    m = re.fullmatch(r"(\d{4})[-/.](\d{1,2})[-/.](\d{1,2})", s)
    if m:
        y, mo, d = map(int, m.groups())
    else:
        m = re.fullmatch(r"(\d{1,2})[-/.](\d{1,2})[-/.](\d{4})", s)
        if not m:
            return None
        mo, d, y = map(int, m.groups())
    try:
        return date(y, mo, d)
    except ValueError:
        return None


QUALIFIERS = ["JR", "JR II", "SR", "I", "II", "III", "IV", "V", "VI", "VII", "VIII", "JR VII"]
_QUAL_ALIAS = {"JUNIOR": "JR", "SENIOR": "SR", "2ND": "II", "3RD": "III", "4TH": "IV"}


def norm_qualifier(raw: str) -> str:
    """"Jr." / "jr" / "Junior" -> "JR" (ang tinatanggap ng pnpclearance.ph). Hindi kilala -> ""."""
    q = re.sub(r"\s+", " ", (raw or "").upper().replace(".", "")).strip()
    q = _QUAL_ALIAS.get(q, q)
    return q if q in QUALIFIERS else ""


@dataclass
class Record:
    row: int
    data: dict
    problems: list = field(default_factory=list)

    def get(self, key: str) -> str:
        v = cell_str(self.data.get(key))
        if not v and key in DEFAULTS:
            return DEFAULTS[key]
        return v

    @property
    def birthdate(self) -> date | None:
        return to_date(self.data.get("Birth Date"))

    @property
    def status(self) -> str:
        return cell_str(self.data.get("Status")) or "Pending"

    @property
    def is_pwd(self) -> bool:
        return bool(self.get("PWD ID Number"))

    @property
    def is_ftjs(self) -> bool:
        return self.get("First Time Job Seeker").upper() == "YES"

    def used_defaults(self) -> list[str]:
        return [k for k in DEFAULTS if not cell_str(self.data.get(k))]


# Universal password ng PNP accounts na ginagamit sa office (desisyon ni Christian, 2026-11-29).
OFFICE_PNP_PASSWORD = "Uni12341234!"


def alt_email_for(email: str, birth: date | None) -> str:
    """Alternate email ng office: pareho sa regular na email pero BUO ang birth year
    (delacruz.j95@primadz.com -> delacruz.j1995@primadz.com). '' kapag hindi ganito ang anyo ng email
    (hal. buo na ang taon, o ibang domain)."""
    m = re.match(r"^(.+?)(\d{2})@(primadz\.com)$", (email or "").strip().lower())
    if not m or not birth:
        return ""
    yyyy = f"{birth.year:04d}"
    if m.group(2) != yyyy[-2:] or m.group(1).endswith(yyyy[:2]):
        return ""
    return f"{m.group(1)}{yyyy}@{m.group(3)}"


def password_problems(p: str) -> list[str]:
    return [msg for ok, msg in PW_RULES if not ok(p)]


PW_RULES = [
    (lambda p: 12 <= len(p) <= 50, "12-50 characters"),
    (lambda p: re.search(r"[A-Z]", p), "may uppercase"),
    (lambda p: re.search(r"[a-z]", p), "may lowercase"),
    (lambda p: re.search(r"\d", p), "may number"),
    (lambda p: re.search(r"[^A-Za-z0-9]", p), "may special character"),
]

REQUIRED = ["Email", "Password", "Given Name", "Surname", "Sex", "Civil Status",
            "Birth Date", "Nationality", "Birth Place", "House No/Building/Street",
            "Province", "City/Municipality", "Barangay", "Mobile Number",
            "Blood Type", "Religion", "Purpose", "Police Station"]


def validate(rec: Record, today: date | None = None) -> list[str]:
    today = today or datetime.now(PH_TZ).date()
    p = []
    for k in REQUIRED:
        if k == "Birth Date":
            continue
        if not rec.get(k):
            p.append(f"Walang laman: {k}")
    bd = rec.birthdate
    if not bd:
        p.append("Mali o walang Birth Date")
    elif bd > today:
        p.append("Birth Date ay lampas ngayong araw")
    email = rec.get("Email")
    if email and not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", email):
        p.append("Mali ang format ng Email")
    pw = rec.get("Password")
    if pw:
        for ok, msg in PW_RULES:
            if not ok(pw):
                p.append(f"Password: {msg}")
    mob = rec.get("Mobile Number")
    if mob and not re.fullmatch(r"0?9\d{9}", re.sub(r"\D", "", mob)):
        p.append("Mobile Number: dapat 09XXXXXXXXX o 9XXXXXXXXX")
    if rec.is_pwd and not rec.get("PWD Category"):
        p.append("May PWD ID Number pero walang PWD Category")
    if rec.is_pwd and len(rec.get("PWD ID Number")) > 15:
        p.append("PWD ID Number: max 15 characters")
    ps = norm(rec.get("Police Station"))
    if ps and ps not in POLICE_STATIONS:
        p.append("Police Station: Cabuyao PS o San Pablo City PS lang")
    if norm(rec.get("Birth Place")) == "other country" and not rec.get("Birth Place (Other Country)"):
        p.append("OTHER COUNTRY ang Birth Place pero walang nakasulat na bansa")
    for k in ("Height (cm)", "Weight (kg)"):
        try:
            float(rec.get(k))
        except ValueError:
            p.append(f"{k}: numero lang")
    return p


def pick_slot(events: list[dict], now: datetime) -> dict | None:
    """events: [{date:'YYYY-MM-DD', title:'AM'|'PM', slots:int, available:bool, idx:int}]
    Patakaran: unang available (asul) na slot simula NGAYONG ARAW, AM bago PM,
    at nilalaktawan ang slot na lumipas na ang oras ng simula."""
    today = now.date()
    cands = []
    for e in events:
        try:
            d = datetime.strptime(e["date"], "%Y-%m-%d").date()
        except (KeyError, ValueError):
            continue
        t = (e.get("title") or "").strip().upper()
        if t not in SLOT_START or not e.get("available") or e.get("slots", 0) <= 0:
            continue
        if d < today:
            continue
        if d == today:
            h, m = SLOT_START[t]
            if (now.hour, now.minute) >= (h, m):
                continue
        cands.append((d, 0 if t == "AM" else 1, e))
    if not cands:
        return None
    cands.sort(key=lambda x: (x[0], x[1]))
    return cands[0][2]


TX_LABELS = ["Reference #", "Payment Channel", "Amount To Pay", "Appointment Date",
             "Police Station", "Station Address", "Application", "Click Here", "Change Police Station",
             "Print Transaction", "For More Payment", "Transaction #"]


def parse_transactions(text: str) -> list[dict]:
    """Hinahati ang text ng Transaction History sa bawat 'Transaction #N'."""
    stop = "|".join(re.escape(l) for l in TX_LABELS)
    out = []
    parts = re.split(r"Transaction\s*#\s*\d+", text)
    for part in parts[1:]:
        def grab(label):
            m = re.search(re.escape(label) + r"\s*:?\s*(.*?)\s*(?=(?:" + stop + r")|$)", part, re.S)
            return re.sub(r"\s+", " ", m.group(1)).strip(" :") if m else ""
        m = re.search(r"\b(PENDING|PAID|CANCELLED|CANCELED|EXPIRED|COMPLETED)\b", part)
        out.append({
            "status": m.group(1) if m else "",
            "reference": grab("Reference #"),
            "channel": grab("Payment Channel"),
            "amount": grab("Amount To Pay").replace("₱", "").strip(),
            "appointment": grab("Appointment Date"),
            "station": grab("Police Station"),
        })
    return [t for t in out if t["reference"]]


def current_transactions(txs: list[dict], today: date) -> list[dict]:
    """Transaction lang na ang appointment ay ngayon o sa hinaharap. Ang luma (lumipas na ang appointment,
    hal. clearance noong nakaraang taon) ay hindi kailanman ituturing na Reference # ng encode na ito."""
    out = []
    for t in txs:
        try:
            d = datetime.strptime(t["appointment"].split("/")[0].strip(), "%b %d, %Y").date()
        except ValueError:
            continue
        if d >= today:
            out.append(t)
    return out


# ======================================================================
# Excel
# ======================================================================
class Workbook:
    def __init__(self, path: Path):
        from openpyxl import load_workbook
        self.path = path
        self.wb = load_workbook(path)
        self.ws = self.wb["Encode"]
        self.cols = {}
        for c in self.ws[1]:
            if c.value:
                self.cols[str(c.value).strip()] = c.column

    def records(self) -> list[Record]:
        recs = []
        for r in range(3, self.ws.max_row + 1):
            data = {h: self.ws.cell(row=r, column=c).value for h, c in self.cols.items()}
            if not cell_str(data.get("Email")):
                continue
            recs.append(Record(r, data))
        return recs

    def write(self, rec: Record, **values):
        for k, v in values.items():
            if k in self.cols:
                self.ws.cell(row=rec.row, column=self.cols[k], value=v)
                rec.data[k] = v
        self.save()

    def save(self):
        while True:
            try:
                self.wb.save(self.path)
                return
            except PermissionError:
                ask_retry(f"Hindi ma-save ang {self.path.name}. Isara muna ito sa Excel, tapos pindutin ang OK.")


# ======================================================================
# ERP (erp.primadz.com) bilang pinagkukunan ng data
# ======================================================================
STAGE_TO_STATUS = {"PENDING": "Pending", "ACCOUNT_CREATED": "Account Created",
                   "PROFILE_SAVED": "Profile Saved", "APPOINTMENT_SAVED": "Appointment Saved",
                   "ERROR": "Error", "SKIPPED": "Skipped"}
STATUS_TO_STAGE = {v: k for k, v in STAGE_TO_STATUS.items()}
STATUS_TO_STAGE["Ready"] = "PENDING"


_SSL_CONTEXT = None


def _ssl_context():
    """Iisang SSL context sa buong takbo: mabagal itong gawin ulit sa bawat tawag sa ERP."""
    global _SSL_CONTEXT
    if _SSL_CONTEXT is None:
        _SSL_CONTEXT = _new_ssl_context()
    return _SSL_CONTEXT


def _new_ssl_context():
    """Gamitin ang trust store ng OS (macOS Keychain / Windows) kung puwede,
    dahil kaya nitong kumpletuhin ang certificate chain. Fallback: certifi."""
    import ssl
    try:
        import truststore
        return truststore.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
    except Exception:
        pass
    try:
        import certifi
        return ssl.create_default_context(cafile=certifi.where())
    except Exception:
        return ssl.create_default_context()


_CONNECTIONS = threading.local()  # isang bukas na koneksyon sa ERP bawat thread
REUSE_SECONDS = 50  # mas matagal na walang gamit: magbukas ng bago


def _erp_connection(parts):
    """Ang bukas pang koneksyon ng thread na ito, o bago. Ang bawat bagong koneksyon ay ilang palitan ng packet;
    kapag may nawawalang packet ang internet ng office, doon nauubos ang ilang segundo (2026-12-26)."""
    import http.client
    import select
    key = (parts.scheme, parts.netloc)
    conn = getattr(_CONNECTIONS, "conn", None)
    if conn is not None:
        fresh = getattr(_CONNECTIONS, "key", None) == key and time.time() - _CONNECTIONS.used < REUSE_SECONDS
        try:  # may mababasa kahit walang tinatanong = isinara na ng server
            if fresh and conn.sock is not None and not select.select([conn.sock], [], [], 0)[0]:
                return conn
        except (OSError, ValueError):
            pass
        _drop_connection()
    if parts.scheme == "https":
        conn = http.client.HTTPSConnection(parts.netloc, timeout=30, context=_ssl_context())
    else:
        conn = http.client.HTTPConnection(parts.netloc, timeout=30)
    _CONNECTIONS.conn, _CONNECTIONS.key = conn, key
    return conn


def _drop_connection():
    conn, _CONNECTIONS.conn = getattr(_CONNECTIONS, "conn", None), None
    if conn is not None:
        conn.close()


def _send(method: str, url: str, headers: dict, data: bytes | None) -> tuple[int, str, bytes]:
    """(status, reason, body). Hindi inuulit ang tanong kapag pumalya: baka natanggap na ito ng ERP (hal. claim)."""
    import urllib.error
    import urllib.request
    from urllib.parse import urlsplit
    parts = urlsplit(url)
    if parts.scheme in urllib.request.getproxies() and not urllib.request.proxy_bypass(parts.hostname or ""):
        req = urllib.request.Request(url, data=data, method=method, headers=headers)  # PC na may proxy: dating paraan
        try:
            with urllib.request.urlopen(req, timeout=30, context=_ssl_context()) as r:
                return r.status, r.reason, r.read()
        except urllib.error.HTTPError as e:
            return e.code, str(e.reason), e.read()
    conn = _erp_connection(parts)
    try:
        conn.request(method, (parts.path or "/") + (f"?{parts.query}" if parts.query else ""), body=data, headers=headers)
        r = conn.getresponse()
        out = r.status, r.reason, r.read()
    except BaseException:
        _drop_connection()
        raise
    _CONNECTIONS.used = time.time()
    return out


def http_json(method: str, url: str, token: str, body: dict | None = None) -> dict:
    import json
    data = json.dumps(body).encode("utf-8") if body is not None else None
    t_call = time.time()
    status, reason, raw = _send(method, url, {
        "X-PNP-Runner-Token": token, "Content-Type": "application/json", "Accept": "application/json",
        "User-Agent": "PNP-Auto-Encoder/1.0"}, data)
    if not 200 <= status < 300:
        try:
            msg = json.loads(raw.decode("utf-8")).get("error")
        except Exception:
            msg = ""
        raise RuntimeError(f"ERP {status}: {msg or reason}")
    out = json.loads(raw.decode("utf-8"))
    took = time.time() - t_call
    if took >= 3:  # bakit mabagal: ERP o network ng PC na ito?
        print(f"[TIMING] Mabagal ang ERP: {method} {url.split('/api/')[-1].split('?')[0]} = {took:.1f}s")
    return out


# Mga detalye na puwedeng i-edit sa checkpoint panel: (label sa Record, susi sa ERP profile, haba)
EDIT_FIELDS = [
    ("Given Name", "firstName"), ("Middle Name", "middleName"), ("Surname", "lastName"), ("Qualifier", "qualifier"),
    ("Sex", "sex"), ("Civil Status", "civilStatus"), ("Birth Date", "birthDate"), ("Birth Cert Reg #", "birthCertNo"),
    ("PWD ID Number", "pwdIdNumber"), ("PWD Category", "pwdCategory"), ("First Time Job Seeker", "firstTimeJobSeeker"),
    ("Nationality", "nationality"), ("Birth Place", "birthPlace"), ("House No/Building/Street", "houseNo"),
    ("Province", "province"), ("City/Municipality", "city"), ("Barangay", "barangay"),
    ("Mobile Number", "mobileNumber"), ("Telephone", "telephone"), ("Height (cm)", "heightCm"),
    ("Weight (kg)", "weightKg"), ("Complexion", "complexion"), ("Blood Type", "bloodType"), ("Religion", "religion"),
    ("Educational Attainment", "educationalAttainment"), ("Occupation", "occupation"),
    ("Father's Given Name", "fatherGivenName"), ("Father's Middle Name", "fatherMiddleName"),
    ("Father's Surname", "fatherSurname"), ("Mother's Given Name", "motherGivenName"),
    ("Mother's Middle Name", "motherMiddleName"), ("Mother's Surname", "motherSurname"),
    ("Spouse Given Name", "spouseGivenName"), ("Spouse Middle Name", "spouseMiddleName"),
    ("Spouse Surname", "spouseSurname"),
]

READ_EDITS_JS = r"""
() => { const o = {}; document.querySelectorAll('#pnp-enc-panel [data-f]').forEach(e => { o[e.dataset.f] = e.value; }); return o; }
"""


def client_name(rec) -> str:
    return " ".join(x for x in (rec.get("Given Name"), rec.get("Middle Name"), rec.get("Surname"),
                                rec.get("Qualifier")) if x).strip()


# label -> susi sa ERP lists.json (dropdown). Ang iba ay text box.
EDIT_LISTS = {"Qualifier": "qualifier", "Civil Status": "civilstatus", "PWD Category": "pwd_category",
              "Nationality": "nationality", "Birth Place": "birthplace", "Complexion": "complexion",
              "Blood Type": "bloodtype", "Religion": "religion", "Educational Attainment": "educationlevel",
              "Occupation": "occupation"}
EDIT_FIXED = {"Sex": ["Male", "Female"], "First Time Job Seeker": ["YES", "NO"]}

# Cascading Province -> City -> Barangay sa panel (ang address map ay nasa window.__pnpAddr)
ADDR_JS = r"""
(addr) => {
  window.__pnpAddr = addr;
  const opts = (sel, list, cur) => {
    const up = (cur || '').toUpperCase();
    let html = '<option value=""></option>';
    let hit = false;
    for (const o of list) { const on = o.toUpperCase() === up; hit = hit || on; html += '<option' + (on ? ' selected' : '') + '>' + o.replace(/&/g,'&amp;').replace(/</g,'&lt;') + '</option>'; }
    if (cur && !hit) html += '<option selected>' + cur.replace(/&/g,'&amp;').replace(/</g,'&lt;') + '</option>';
    sel.innerHTML = html;
  };
  window.__pnpAddrChange = (level) => {
    const q = n => document.querySelector('#pnp-enc-panel [data-f="' + n + '"]');
    const pv = q('Province'), ct = q('City/Municipality'), br = q('Barangay');
    const A = window.__pnpAddr || {};
    if (level === 'province') opts(ct, Object.keys(A[pv.value] || {}), '');
    if (level === 'province' || level === 'city') opts(br, (A[pv.value] || {})[ct.value] || [], '');
  };
  return true;
}
"""


def _select_html(label: str, options: list[str], cur: str, onchange: str = "") -> str:
    up = (cur or "").strip().upper()
    opts = ['<option value=""></option>']
    hit = False
    for o in options:
        on = o.upper() == up
        hit = hit or on
        opts.append(f'<option{" selected" if on else ""}>{esc(o)}</option>')
    if cur and not hit:
        opts.append(f'<option selected>{esc(cur)}</option>')
    oc = f' onchange="{onchange}"' if onchange else ""
    return (f'<select data-f="{esc(label)}"{oc} onclick="event.stopPropagation()" '
            'style="width:100%;box-sizing:border-box;padding:3px;border:1px solid #1F3864;border-radius:4px">'
            + "".join(opts) + "</select>")


# Malaking SAVE PROFILE sa checkpoint panel (nasa body, sa ibabaw ng alternate email; buong lapad gaya ng STOP THIS CLIENT)
SAVE_PROFILE_BTN = ('<button data-act="save" style="display:block;width:100%;box-sizing:border-box;margin-top:8px;'
                    'padding:14px 8px;border:0;border-radius:6px;background:#1a7f37;color:#fff;font-weight:bold;'
                    'font-size:17px;cursor:pointer">SAVE PROFILE</button>')


def edit_form_html(rec, options: dict | None = None) -> str:
    lists = (options or {}).get("lists") or {}
    addr = (options or {}).get("address") or {}
    prov, city = (rec.get("Province") or "").strip(), (rec.get("City/Municipality") or "").strip()
    pkey = next((k for k in addr if k.upper() == prov.upper()), "")
    ckey = next((k for k in (addr.get(pkey) or {}) if k.upper() == city.upper()), "")
    rows = []
    for label, _ in EDIT_FIELDS:
        v = rec.get(label)  # raw (yyyy-mm-dd) para tama ang pagkaka-save sa ERP
        if label in EDIT_FIXED:
            if label == "First Time Job Seeker":
                v = "YES" if str(v).strip().upper() in ("YES", "TRUE", "Y", "1") else "NO"
            ctl = _select_html(label, EDIT_FIXED[label], v)
        elif label in EDIT_LISTS and lists.get(EDIT_LISTS[label]):
            ctl = _select_html(label, lists[EDIT_LISTS[label]], v)
        elif addr and label == "Province":
            ctl = _select_html(label, list(addr.keys()), v, "__pnpAddrChange('province')")
        elif addr and label == "City/Municipality":
            ctl = _select_html(label, list((addr.get(pkey) or {}).keys()), v, "__pnpAddrChange('city')")
        elif addr and label == "Barangay":
            ctl = _select_html(label, list((addr.get(pkey) or {}).get(ckey) or []), v)
        else:
            ctl = (f'<input data-f="{esc(label)}" value="{esc(v)}" onclick="event.stopPropagation()" '
                   'style="width:100%;box-sizing:border-box;padding:3px;border:1px solid #1F3864;border-radius:4px">')
        rows.append(f'<tr><td style="color:#555;padding:2px 6px 2px 0;vertical-align:middle;font-size:12px">{esc(label)}</td>'
                    f'<td>{ctl}</td></tr>')
    return f'<table style="border-collapse:collapse;width:100%">{"".join(rows)}</table>'


class PendingResults:
    """Mga update sa ERP na hindi naipadala (mabagal o offline ang ERP). Naka-save sa logs/<file> para hindi
    mawala kahit isara ang program, at ipinapadala ulit hanggang tanggapin ng ERP. Isa lang bawat applicant:
    ang pinakabago (hindi ibinabalik ang lumang stage)."""

    def __init__(self, path: Path):
        self.path = path
        self.lock = threading.Lock()

    def _load(self) -> dict:
        import json
        try:
            return json.loads(self.path.read_text(encoding="utf-8")) if self.path.exists() else {}
        except Exception:
            return {}

    def _save(self, d: dict):
        import json
        self.path.parent.mkdir(parents=True, exist_ok=True)
        tmp = self.path.with_name(self.path.name + ".tmp")
        tmp.write_text(json.dumps(d, ensure_ascii=False, indent=1), encoding="utf-8")
        tmp.replace(self.path)

    @staticmethod
    def key(url: str, body: dict) -> str:
        return f"{url.split('/api/')[-1]}|{body.get('id')}"

    def add(self, url: str, body: dict, label: str = ""):
        with self.lock:
            d = self._load()
            d[self.key(url, body)] = {"url": url, "body": body, "label": label,
                                      "since": datetime.now(PH_TZ).strftime("%Y-%m-%d %H:%M:%S")}
            self._save(d)

    def drop(self, url: str, body: dict):
        with self.lock:
            d = self._load()
            if d.pop(self.key(url, body), None) is not None:
                self._save(d)

    def count(self) -> int:
        with self.lock:
            return len(self._load())

    def flush(self, token: str) -> int:
        """Ipinapadala ulit ang mga naiwan. Humihinto sa unang palya (malamang hindi pa maabot ang ERP).
        Ibinabalik kung ilan pa ang naiwan."""
        with self.lock:
            d = self._load()
        if not d:
            return 0
        for k, it in list(d.items()):
            try:
                http_json("POST", it["url"], token, it["body"])
                print(f"[OK] Naitala na sa ERP ang naiwang update: {it.get('label') or k}")
            except Exception as e:
                if not re.search(r"ERP (400|404|409)", str(e)):
                    break  # hindi pa maabot ang ERP: subukan ulit mamaya
                print(f"[!] Hindi tinanggap ng ERP ang naiwang update ({it.get('label') or k}): {e}")
            with self.lock:
                cur = self._load()
                if cur.get(k) == it:  # walang mas bagong update na pumalit habang nagpapadala
                    cur.pop(k, None)
                    self._save(cur)
        return self.count()


PENDING = PendingResults(Path(__file__).resolve().parent / "logs" / "pending-erp-results.json")


def post_result(url: str, token: str, body: dict, label: str = "", tries: int = 5,
                pending: PendingResults | None = None) -> bool:
    """POST ng resulta sa ERP. Kapag hindi maabot ang ERP pagkatapos ng ilang subok, HINDI ito nawawala:
    ise-save sa logs at ipapadala ulit (pending.flush). Ibinabalik kung naitala na ngayon."""
    pending = pending or PENDING
    for attempt in range(tries):
        try:
            http_json("POST", url, token, body)
            pending.drop(url, body)  # may mas bagong update na: hindi na ipapadala ang luma
            return True
        except Exception as e:
            if "ERP 404" in str(e):
                print(f"[!] Wala na sa ERP ang record ({label}) (na-delete?). Nilaktawan ang update.")
                pending.drop(url, body)
                return True
            if "ERP 409" in str(e) or "ERP 400" in str(e):
                print(f"[!] Hindi tinanggap ng ERP ang update ({label}): {e}")
                pending.drop(url, body)
                return True
            if attempt == tries - 1:
                pending.add(url, body, label)
                print("=" * 70)
                print(f"[!] HINDI PA NAITALA SA ERP ang update ({label}): {e}")
                print("    Naka-save ito sa logs/ at kusang ipapadala ulit kapag naabot na ang ERP.")
                print("    Huwag i-Encode ulit ang applicant na ito sa ibang PC.")
                print("=" * 70)
                return False
            time.sleep(3)
    return False


def profile_to_row(item: dict, password: str) -> dict:
    p = item.get("pnpProfile") or {}
    r = item.get("pnpResult") or {}
    g = lambda k: p.get(k) or ""
    return {
        "Status": STAGE_TO_STATUS.get(r.get("stage") or "PENDING", "Pending"),
        "Email": item.get("customerEmail") or "",
        "Password": password,
        "Given Name": g("firstName"), "Middle Name": g("middleName"), "Surname": g("lastName"),
        "Qualifier": norm_qualifier(g("qualifier")), "Sex": g("sex"), "Civil Status": g("civilStatus"),
        "Birth Date": g("birthDate"), "Birth Cert Reg #": g("birthCertNo"),
        "PWD ID Number": g("pwdIdNumber"), "PWD Category": g("pwdCategory"),
        "First Time Job Seeker": "YES" if p.get("firstTimeJobSeeker") else "NO",
        "Nationality": g("nationality"), "Birth Place": g("birthPlace"),
        "Birth Place (Other Country)": g("birthPlaceOtherCountry"),
        "House No/Building/Street": g("houseNo"), "Province": g("province"),
        "City/Municipality": g("city"), "Barangay": g("barangay"),
        "Mobile Number": g("mobileNumber"), "Telephone": g("telephone"),
        "Height (cm)": g("heightCm"), "Weight (kg)": g("weightKg"), "Complexion": g("complexion"),
        "Identifying Marks": g("identifyingMarks"), "Blood Type": g("bloodType"),
        "Religion": g("religion"), "Educational Attainment": g("educationalAttainment"),
        "Occupation": g("occupation"),
        "Father's Given Name": g("fatherGivenName"), "Father's Middle Name": g("fatherMiddleName"),
        "Father's Surname": g("fatherSurname"),
        "Mother's Given Name": g("motherGivenName"), "Mother's Middle Name": g("motherMiddleName"),
        "Mother's Surname": g("motherSurname"),
        "Spouse Given Name": g("spouseGivenName"), "Spouse Middle Name": g("spouseMiddleName"),
        "Spouse Surname": g("spouseSurname"),
        "Purpose": g("purpose"), "Police Station": g("policeStation"),
        "Reference #": r.get("referenceNumber") or "", "Appointment Date": r.get("appointment") or "",
        "Remarks / Error": r.get("remarks") or "",
        "_erp_id": item.get("id"),
        "_approved_at": r.get("approvedAt") or "",
        "_stop_after": item.get("stopAfter") or "",
        "_staff_check": bool(item.get("staffCheck")),
    }


def handled_key(rec) -> tuple:
    """Susi ng 'na-proseso na' sa session na ito. Kasama ang oras ng approval: kapag in-Edit at in-approve
    ulit sa ERP (hal. pagkatapos ng Error), bagong susi ito kaya ipoproseso ulit nang hindi nire-restart."""
    return (rec.data.get("_erp_id") or rec.row, rec.data.get("_approved_at") or "")


class ErpStore:
    """Parehong interface ng Workbook (records/write) pero sa ERP API."""

    def __init__(self, base_url: str, token: str, password: str, branch: str = "", include_errors=False,
                 runner_id: str = ""):
        import socket
        import uuid
        self.base = base_url.rstrip("/")
        self.token = token
        self.password = password
        self.branch = branch
        self.include_errors = include_errors
        self.path = Path.cwd() / "erp"
        self.runner_id = (runner_id or f"{socket.gethostname()}-{uuid.uuid4().hex[:6]}")[:80]
        self.claim_supported: bool | None = None
        self._row = 0

    def records(self, exclude: list | None = None) -> list[Record]:
        """Claim mode (maraming PC): isang applicant lang ang kinukuha at naka-lock sa PC na ito.
        exclude: mga applicant na bukas na sa ibang window ng PC na ito (sabay-sabay na encode).
        Kung luma pa ang ERP (walang /claim), babalik sa queue mode."""
        if self.claim_supported is not False:
            try:
                data = http_json("POST", f"{self.base}/api/pnp-runner/claim", self.token, {
                    "runnerId": self.runner_id, "machineId": self.machine_id, "erpUser": self.erp_user,
                    "branch": self.branch, "days": 14,
                    "includeErrors": bool(self.include_errors), "excludeIds": list(exclude or [])})
                self.claim_supported = True
                if data.get("conflict") and not getattr(self, "_claim_conflict_said", False):
                    self._claim_conflict_said = True
                    print(f"[!] Hindi makakuha ng Encode: may IBANG computer na online na gumagamit ng PC ID na "
                          f"{self.runner_id}. Isara at buksan ulit ang Smart Encoder dito para lumipat sa sariling PC ID.")
                item = data.get("item")
                if not item:
                    return []
                self._row += 1
                return [Record(self._row, profile_to_row(item, self.password))]
            except RuntimeError as e:
                if "ERP 404" in str(e) and self.claim_supported is None:
                    self.claim_supported = False
                    print("[!] Walang claim/lock ang ERP (luma pa). Gamitin lang sa ISANG PC kada branch.")
                else:
                    raise
        return self.queue_records()

    erp_user = ""

    machine_id = ""
    conflict = False
    background_supported: bool | None = None
    open_ids: list = []  # mga applicant na bukas na sa PC na ito (hindi binibilang na naghihintay)

    def background_record(self, exclude: list | None = None) -> "Record | None":
        """QR auto-encode: isang customer mula sa Clearance QR form (claim na may background:true).
        Ang ERP lang ang nagpapasya kung naka-ON (oras, limit bawat araw). Kapag luma ang ERP at bumalik
        ang karaniwang applicant (walang stopAfter), ibinabalik agad at pinapatay ang background slot."""
        if self.background_supported is False or not self.claim_supported:
            return None
        try:
            data = http_json("POST", f"{self.base}/api/pnp-runner/claim", self.token, {
                "runnerId": self.runner_id, "machineId": self.machine_id, "erpUser": self.erp_user,
                "branch": self.branch, "days": 7, "background": True, "staffCheck": True, "excludeIds": list(exclude or [])})
        except Exception as e:
            print("[background] Hindi makakuha ng QR customer (susubukan ulit):", str(e)[:160])
            return None
        item = (data or {}).get("item")
        if not item:
            return None
        self._row += 1
        rec = Record(self._row, profile_to_row(item, self.password))
        if rec.data.get("_stop_after") != "PROFILE_SAVED":
            self.release(rec)
            self.background_supported = False
            print("[background] Luma pa ang ERP (walang QR auto-encode). Naka-off ang background slot.")
            return None
        self.background_supported = True
        return rec

    def session_start(self) -> int:
        """Pagbukas ng Smart Encoder: ang mga naiwang naka-approve na PENDING para sa PC na ito ay ibinabalik ng ERP
        sa "Approve" sa Encoders Hub (hindi kusang ie-encode). Ibinabalik ang bilang."""
        try:
            r = http_json("POST", f"{self.base}/api/pnp-runner/session-start", self.token,
                          {"runnerId": self.runner_id, "machineId": self.machine_id})
            n = int((r or {}).get("held") or 0)
            if n:
                print(f"[i] {n} applicant ang naghihintay ng Approve sa Encoders Hub (hindi kusang ie-encode).")
            return n
        except Exception as e:
            print(f"[!] Hindi masuri ang mga naiwang naka-approve sa ERP: {e}")
            return 0

    def heartbeat(self, encoder: str = "", busy: bool = False) -> bool:
        """Ipinapaalam sa ERP na online ang PC na ito (para mapili sa POS).
        Ibinabalik ang True kapag may IBANG computer na online na gumagamit ng parehong PC ID."""
        if getattr(self, "_hb_off", False):
            return False
        try:
            r = http_json("POST", f"{self.base}/api/pnp-runner/heartbeat", self.token, {
                "runnerId": self.runner_id, "branch": self.branch, "encoder": encoder,
                "erpUser": self.erp_user, "busy": busy, "version": VERSION, "machineId": self.machine_id,
                "wantWork": True, "tplRunnerId": work_hint.tpl_runner_id, "includeErrors": bool(self.include_errors),
                "excludeIds": list(self.open_ids)})
            work_hint.update((r or {}).get("work"))
            c = bool((r or {}).get("conflict"))
            if c and not self.conflict:
                print(f"[!] May IBANG computer na online na may parehong PC ID ({self.runner_id}). "
                      "Isara at buksan ulit ang Smart Encoder dito para lumipat sa sariling PC ID.")
            self.conflict = c
            return c
        except RuntimeError as e:
            if "ERP 404" in str(e):
                self._hb_off = True  # luma pa ang ERP
        except Exception:
            pass
        return False

    def report_timing(self, step: str, result: str, seconds: float):
        """Ipinapadala sa ERP ang oras ng bawat hakbang (walang pangalan/email) para masukat ang bagal.
        Sa background thread: hindi nito pinapabagal ang encode, at tahimik kapag pumalya."""
        if getattr(self, "_timing_off", False):
            return
        import threading

        def send():
            try:
                http_json("POST", f"{self.base}/api/pnp-runner/timing", self.token, {
                    "runnerId": self.runner_id, "version": VERSION, "step": step[:40],
                    "result": result[:40], "seconds": round(float(seconds), 1)})
            except RuntimeError as e:
                if "ERP 404" in str(e):
                    self._timing_off = True  # luma pa ang ERP
            except Exception:
                pass
        threading.Thread(target=send, daemon=True, name="erp-timing").start()

    def check_online(self) -> str:
        """Tinatanong ang ERP kung nakikita nito na online ang PC na ito (para sa POS). Ibinabalik ang mensahe."""
        from urllib.parse import quote
        try:
            r = http_json("GET", f"{self.base}/api/pnp-runner/status?runnerId={quote(self.runner_id)}"
                                 f"&branch={quote(self.branch or '')}", self.token)
        except Exception as e:
            return f"(hindi ma-check ang ERP: {str(e)[:120]})"
        rec = r.get("record") or {}
        other = rec.get("machine_id") and self.machine_id and rec.get("machine_id") != self.machine_id
        if other:
            return (f"[!] May IBANG computer na gumagamit ng PC ID na {self.runner_id}. Isara at buksan ulit ang "
                    "Smart Encoder dito para lumipat sa sariling PC ID, o palitan ang \"runner_id\" sa config.json.")
        if r.get("onlineInBranch"):
            return f"OK: nakikita ng ERP na online ang PC na ito ({self.runner_id}) sa POS ng {self.branch or 'lahat ng branch'}."
        return ("[!] HINDI nakikitang online ng ERP ang PC na ito. "
                f"PC ID={self.runner_id} branch={self.branch or '-'} | talaan sa ERP: branch={rec.get('branch')} "
                f"last_seen={rec.get('last_seen')} db_now={rec.get('db_now')} db_utc={rec.get('db_utc')} "
                f"server={r.get('serverNow')} online_lahat={r.get('onlineAnyBranch')} bilang={r.get('onlineCount')} "
                f"mysql={r.get('mysql')}. Ipadala ang linyang ito kay Christian.")

    def correct_profile(self, rec: Record, fields: dict, resync_nbi: bool = False) -> tuple[bool, str]:
        """Itinatama sa ERP ang address / birth place na pinili ng encoder sa site, o ang mga na-edit sa panel.
        resync_nbi: kapag may NBI na hindi pa bayad, ihihinto ito ng ERP (NBI: Edited) at hindi kusang ie-encode;
        pipindutin ang Encode sa Encoders Queue and Payment sa POS. Ibinabalik ang "NBI_HELD" kapag nangyari ito."""
        try:
            prof = dict(fields)
            if resync_nbi:
                prof["resyncNbi"] = True
            r = http_json("POST", f"{self.base}/api/pnp-runner/profile-correction", self.token,
                          {"id": rec.data.get("_erp_id"), "runnerId": self.runner_id, "profile": prof})
            return True, ("NBI_HELD" if isinstance(r, dict) and r.get("nbiHeld") else "")
        except Exception as e:
            return False, str(e)

    def options(self) -> dict:
        """Mga listahan ng dropdown ng ERP (para sa Edit sa panel). Kapag walang makuha: {} -> text box na lang."""
        if getattr(self, "_options", None) is None:
            try:
                r = http_json("GET", f"{self.base}/api/pnp-runner/options", self.token)
                self._options = {"lists": r.get("lists") or {}, "address": r.get("address") or {}}
            except Exception as e:
                print(f"[!] Walang dropdown options mula sa ERP: {e}")
                return {}
        return self._options

    def release(self, rec: Record):
        if not self.claim_supported or not rec.data.get("_erp_id"):
            return
        try:
            http_json("POST", f"{self.base}/api/pnp-runner/release", self.token,
                      {"id": rec.data.get("_erp_id"), "runnerId": self.runner_id})
        except Exception as e:
            print(f"[!] Hindi ma-release ang lock: {e}")

    def queue_records(self) -> list[Record]:
        q = f"{self.base}/api/pnp-runner/queue?days=14"
        if self.branch:
            q += f"&branch={self.branch}"
        if self.include_errors:
            q += "&includeErrors=1"
        data = http_json("GET", q, self.token)
        return [Record(i + 1, profile_to_row(it, self.password)) for i, it in enumerate(data.get("items", []))]

    def write(self, rec: Record, **values):
        rec.data.update(values)
        d = rec.data
        body = {
            "id": d.get("_erp_id"),
            "runnerId": self.runner_id,
            "stage": STATUS_TO_STAGE.get(cell_str(d.get("Status")) or "Pending", "PENDING"),
            "referenceNumber": cell_str(d.get("Reference #")),
            "appointment": cell_str(d.get("Appointment Date")),
            "amountToPay": cell_str(d.get("Amount To Pay")),
            "paymentStatus": cell_str(d.get("Payment Status")),
            "encoder": cell_str(d.get("Encoder")),
            "remarks": cell_str(d.get("Remarks / Error")),
        }
        if d.get("_staff_check"):
            body["staffChecked"] = True  # QR: may encoder na sumuri bago ang SAVE PROFILE; tuloy sa PC na ito
        post_result(f"{self.base}/api/pnp-runner/result", self.token, body,
                    label=f"{d.get('Email')} -> {body['stage']}")

    def flush_pending(self) -> int:
        """Ipinapadala ulit ang mga update na hindi naitala dati (mabagal o offline ang ERP)."""
        return PENDING.flush(self.token)


def load_config(folder: Path) -> dict:
    import json
    f = folder / "config.json"
    if not f.exists():
        return {}
    try:
        return json.loads(f.read_text(encoding="utf-8"))
    except Exception as e:
        print(f"[!] Mali ang config.json: {e}")
        return {}


# ======================================================================
# UI (tkinter) para sa pagpili ng file at pangalan ng encoder
# ======================================================================
_ROOT = None


USE_TK = True


def _tk():
    """Iisang Tk root lang (mahalaga sa macOS)."""
    global _ROOT
    if not USE_TK:
        raise RuntimeError("tk disabled")
    if _ROOT is None:
        import tkinter as tk
        _ROOT = tk.Tk()
        _ROOT.withdraw()
        try:
            _ROOT.attributes("-topmost", True)
        except Exception:
            pass
    _ROOT.update()
    return _ROOT


def ask_retry(msg: str):
    try:
        from tkinter import messagebox
        messagebox.showwarning("PNP Encoder", msg, parent=_tk())
    except Exception:
        input(msg + " [Enter]")


def choose_file() -> Path | None:
    try:
        from tkinter import filedialog
        p = filedialog.askopenfilename(parent=_tk(), title="Piliin ang Encoding Template",
                                       filetypes=[("Excel", "*.xlsx")])
        return Path(p) if p else None
    except Exception:
        p = input("Path ng Excel file: ").strip().strip('"')
        return Path(p) if p else None


def ask_name() -> str:
    try:
        from tkinter import simpledialog
        n = simpledialog.askstring("PNP Encoder", "Pangalan ng Duty Encoder:", parent=_tk())
        return (n or "").strip()
    except Exception:
        return input("Pangalan ng Duty Encoder: ").strip()


# ======================================================================
# Browser helpers
# ======================================================================
PANEL_JS = r"""
(args) => {
  let p = document.getElementById('pnp-enc-panel');
  if (p && p.dataset.key === args.key) return true;
  if (p) p.remove();
  p = document.createElement('div');
  p.id = 'pnp-enc-panel'; p.dataset.key = args.key;
  p.style.cssText = 'position:fixed;top:12px;right:12px;width:380px;max-height:92vh;overflow:auto;'
    + 'z-index:2147483647;background:#fff;border:3px solid #1F3864;border-radius:10px;'
    + 'box-shadow:0 6px 24px rgba(0,0,0,.35);font:14px Arial,sans-serif;color:#111;';
  // Makitid na window (hal. kalahati ng screen): paliitin ang panel at maglaan ng
  // espasyo sa kanan para HINDI matakpan ng panel ang mga button ng site.
  // Naililipat ang panel (i-drag ang asul na header). Naaalala ang puwesto kahit magpalit ng page sa site;
  // double-click sa header = balik sa dating puwesto (kanan sa itaas).
  let saved = null;
  try { saved = JSON.parse(sessionStorage.getItem('pnpPanelPos') || 'null'); } catch (e) {}
  const de = document.documentElement;
  const reserve = (on) => {
    if (on) {
      de.style.setProperty('padding-right', '316px', 'important');
      de.style.setProperty('box-sizing', 'border-box', 'important');
    } else {
      de.style.removeProperty('padding-right');
    }
  };
  if (window.innerWidth < 1400) {
    p.style.width = '300px'; p.style.right = '6px'; p.style.top = '6px';
    p.style.fontSize = '13px';
    reserve(!saved);
  }
  const place = (x, y) => {
    const w = p.offsetWidth || 300, maxX = Math.max(0, window.innerWidth - w);
    const maxY = Math.max(0, window.innerHeight - 40);
    p.style.left = Math.min(Math.max(0, x), maxX) + 'px';
    p.style.top = Math.min(Math.max(0, y), maxY) + 'px';
    p.style.right = 'auto';
  };
  const head = document.createElement('div');
  head.style.cssText = 'background:#1F3864;color:#fff;padding:10px 12px;font-weight:bold;font-size:15px;cursor:move;'
    + 'display:flex;align-items:center;gap:8px';
  if (args.logo) {
    const img = document.createElement('img');
    img.src = args.logo; img.alt = 'Primadz';
    img.style.cssText = 'width:26px;height:26px;flex:none;border-radius:4px;background:#fff';
    head.appendChild(img);
  }
  head.title = 'I-drag para ilipat ang panel. Double-click para ibalik sa kanan.';
  const ttl = document.createElement('span');
  ttl.style.cssText = 'flex:1';
  ttl.textContent = args.title;
  head.appendChild(ttl);
  const body = document.createElement('div');
  body.style.cssText = 'padding:10px 12px;line-height:1.45';
  body.innerHTML = args.html;
  const btns = document.createElement('div');
  btns.style.cssText = 'display:flex;flex-wrap:wrap;gap:6px;padding:0 12px 12px';
  for (const b of args.buttons) {
    const el = document.createElement('button');
    el.textContent = b.label;
    el.style.cssText = 'flex:1;padding:9px 8px;border:0;border-radius:6px;color:#fff;font-weight:bold;cursor:pointer;background:' + b.color;
    if (b.id === 'stop') el.style.flexBasis = '100%';  // STOP THIS CLIENT: sariling hilera, buong lapad
    el.onclick = (ev) => { ev.preventDefault(); ev.stopPropagation(); window.__pnpAction = b.id; el.textContent = '...'; };
    btns.appendChild(el);
  }
  const min = document.createElement('button');
  min.textContent = '–'; min.title = 'Itago/ipakita';
  min.style.cssText = 'float:right;background:transparent;color:#fff;border:0;font-size:18px;cursor:pointer;margin-top:-3px';
  min.onclick = (ev) => { ev.stopPropagation(); body.style.display = body.style.display === 'none' ? '' : 'none'; };
  head.appendChild(min);
  // Mga button sa loob ng body (hal. malaking SAVE PROFILE sa ibabaw ng alternate email)
  body.querySelectorAll('[data-act]').forEach((el) => {
    el.onclick = (ev) => { ev.preventDefault(); ev.stopPropagation(); window.__pnpAction = el.dataset.act; el.textContent = '...'; };
  });
  head.onmousedown = (ev) => {
    if (ev.button !== 0 || ev.target === min) return;
    ev.preventDefault();
    const r = p.getBoundingClientRect(), dx = ev.clientX - r.left, dy = ev.clientY - r.top;
    reserve(false);
    const move = (e) => place(e.clientX - dx, e.clientY - dy);
    const up = () => {
      document.removeEventListener('mousemove', move, true);
      document.removeEventListener('mouseup', up, true);
      try { sessionStorage.setItem('pnpPanelPos', JSON.stringify({ x: parseInt(p.style.left, 10), y: parseInt(p.style.top, 10) })); } catch (e) {}
    };
    document.addEventListener('mousemove', move, true);
    document.addEventListener('mouseup', up, true);
  };
  head.ondblclick = (ev) => {
    if (ev.target === min) return;
    try { sessionStorage.removeItem('pnpPanelPos'); } catch (e) {}
    p.style.left = 'auto'; p.style.right = window.innerWidth < 1400 ? '6px' : '12px';
    p.style.top = window.innerWidth < 1400 ? '6px' : '12px';
    if (window.innerWidth < 1400) reserve(true);
  };
  p.append(head, body, btns);
  document.documentElement.appendChild(p);
  if (saved) place(saved.x, saved.y);
  return true;
}
"""

def _panel_logo() -> str:
    """Logo ng Primadz para sa asul na panel (data URI; '' kapag wala ang file)."""
    import base64
    f = Path(__file__).resolve().parent / "assets" / "panel-logo.png"
    try:
        return "data:image/png;base64," + base64.b64encode(f.read_bytes()).decode("ascii")
    except OSError:
        return ""


PANEL_LOGO = _panel_logo()

SELECT_BY_TEXT_JS = r"""
([sel, text]) => {
  const n = s => (s || '').replace(/\s+/g, ' ').trim().toLowerCase();
  const el = document.querySelector(sel);
  if (!el) return {ok:false, reason:'walang field ' + sel};
  const opts = [...el.options];
  let o = opts.find(o => n(o.text) === n(text)) || opts.find(o => n(o.value) === n(text));
  if (!o) return {ok:false, reason:'walang option na "' + text + '"', count: opts.length};
  el.value = o.value;
  if (window.jQuery) { jQuery(el).val(o.value).trigger('change'); }
  else { el.dispatchEvent(new Event('change', {bubbles:true})); }
  return {ok:true, value:o.value, text:o.text};
}
"""

OPTION_EXISTS_JS = r"""
([sel, text]) => {
  const n = s => (s || '').replace(/\s+/g, ' ').trim().toLowerCase();
  const el = document.querySelector(sel);
  return !!el && [...el.options].some(o => n(o.text) === n(text));
}
"""

OPTION_VALUES_JS = r"""
([sel, text]) => {
  const n = s => (s || '').replace(/\s+/g, ' ').trim().toLowerCase();
  const el = document.querySelector(sel);
  return el ? [...el.options].filter(o => n(o.text) === n(text)).map(o => o.value) : [];
}
"""

SET_BY_VALUE_JS = r"""
([sel, value]) => {
  const el = document.querySelector(sel);
  if (!el) return false;
  if (window.jQuery) jQuery(el).val(value).trigger('change');
  else { el.value = value; el.dispatchEvent(new Event('change', {bubbles:true})); }
  return el.value === value;
}
"""

SET_INPUT_JS = r"""
([sel, value]) => {
  const el = document.querySelector(sel);
  if (!el) return false;
  if (el.disabled) el.disabled = false;
  el.value = value;
  el.dispatchEvent(new Event('input', {bubbles:true}));
  el.dispatchEvent(new Event('change', {bubbles:true}));
  return true;
}
"""

# Email at password sa isang tawag lang (walang paghihintay ng bawat field). Native setter para tanggapin ng React/Vue.
FILL_CREDS_JS = r"""
(pairs) => {
  const setter = Object.getOwnPropertyDescriptor(HTMLInputElement.prototype, 'value').set;
  const out = [];
  for (const [sel, value] of pairs) {
    const el = document.querySelector(sel);
    if (!el) { out.push(null); continue; }
    if (el.disabled) el.disabled = false;
    setter.call(el, value);
    el.dispatchEvent(new Event('input', {bubbles:true}));
    el.dispatchEvent(new Event('change', {bubbles:true}));
    el.dispatchEvent(new Event('blur', {bubbles:true}));
    out.push(el.value);
  }
  return out;
}
"""

# Registration form sa isang tawag lang (bawat galaw ng Playwright ay may pace_ms na 300 ms, kaya mabagal kapag
# isa-isa): pangalan, qualifier, sex at birthday. Ibinabalik ang laman para masuri; kapag may mali, ang dating paraan.
FILL_REG_JS = r"""
(a) => {
  const n = s => (s || '').replace(/\s+/g, ' ').trim().toLowerCase();
  const setter = Object.getOwnPropertyDescriptor(HTMLInputElement.prototype, 'value').set;
  const out = {};
  for (const [sel, v] of a.inputs) {
    const el = document.querySelector(sel);
    if (!el) { out[sel] = null; continue; }
    if (v === '') { out[sel] = el.value; continue; }
    setter.call(el, v);
    for (const t of ['input', 'change', 'blur']) el.dispatchEvent(new Event(t, {bubbles:true}));
    out[sel] = el.value;
  }
  for (const [sel, text] of a.selects) {
    const el = document.querySelector(sel);
    if (!el) { out[sel] = null; continue; }
    if (!text) { out[sel] = ''; continue; }
    const o = [...el.options].find(o => n(o.text) === n(text)) || [...el.options].find(o => n(o.value) === n(text));
    if (!o) { out[sel] = null; continue; }
    if (window.jQuery) jQuery(el).val(o.value).trigger('change');
    else { el.value = o.value; el.dispatchEvent(new Event('change', {bubbles:true})); }
    out[sel] = o.text;
  }
  const bd = document.querySelector('input[name=birthday]');
  if (bd) {
    if (window.jQuery) {
      const dp = jQuery(bd).data('daterangepicker');
      if (dp && window.moment) { const m = window.moment(a.iso, 'YYYY-MM-DD'); dp.setStartDate(m); dp.setEndDate(m); }
    }
    setter.call(bd, a.shown);
    for (const t of ['input', 'change']) bd.dispatchEvent(new Event(t, {bubbles:true}));
    if (window.jQuery) { jQuery(bd).trigger('change'); jQuery(bd).trigger('blur'); }
    out.birthday = bd.value;
  }
  return out;
}
"""

# Terms & Conditions (8 checkbox sa 4 na hakbang) sa isang tawag: parehong hakbang ng accept_terms, sa loob ng browser.
ACCEPT_TERMS_JS = r"""
async () => {
  // Terms & Conditions: 8 checkbox sa wizard. Hinihintay munang lumabas ang Terms window (may fade sa site),
  // at "tapos" lang kapag lahat ng term_con[] ay naka-check at naka-check ang Agree.
  const sleep = ms => new Promise(r => setTimeout(r, ms));
  const vis = el => !!el && el.getClientRects().length > 0 && getComputedStyle(el).visibility !== 'hidden'
                    && getComputedStyle(el).opacity !== '0';
  const boxes = () => [...document.querySelectorAll("input[name='term_con[]']")];
  const links = sel => [...document.querySelectorAll(sel)].filter(vis);
  const agree = document.querySelector('input[name=agree]');
  const state = () => { const b = boxes(); return {total: b.length, checked: b.filter(x => x.checked).length,
                                                   agree: !!(agree && agree.checked)}; };
  const done = () => { const s = state(); return s.total >= 8 && s.checked === s.total && s.agree; };
  const modalUp = () => boxes().some(vis) || links("a[href='#next'], a[href='#finish']").length > 0;
  const waitFor = async (fn, ms) => { const t = Date.now(); while (Date.now() - t < ms) { if (fn()) return true; await sleep(100); } return !!fn(); };
  if (!agree) return {ok: false, why: 'walang Agree', ...state()};
  if (done()) return {ok: true, ...state()};
  if (!modalUp()) {
    agree.click();
    if (!await waitFor(modalUp, 5000)) return {ok: false, why: 'hindi lumabas ang Terms window', ...state()};
  }
  for (let i = 0; i < 12; i++) {
    await sleep(150);
    for (const b of boxes()) {
      if (vis(b) && !b.checked) b.click();
      if (vis(b) && !b.checked) { b.checked = true; b.dispatchEvent(new Event('change', {bubbles: true})); }
    }
    const s = state();
    const fin = links("a[href='#finish']")[0];
    if (fin && s.total >= 8 && s.checked === s.total) {
      fin.click();
      await waitFor(() => !modalUp() && agree.checked, 3000);
      break;
    }
    const nxt = links("a[href='#next']")[0];
    if (nxt) {
      const before = boxes().filter(vis);
      nxt.click();
      // hintayin ang susunod na hakbang (ibang checkbox na ang nakikita, o lumabas na ang Agree/finish)
      await waitFor(() => { const now = boxes().filter(vis);
        return links("a[href='#finish']").length > 0 || now.some(x => !before.includes(x)); }, 2000);
    } else if (!fin) {
      await sleep(250);
    }
  }
  await sleep(150);
  return {ok: done(), ...state()};
}
"""

CAL_EVENTS_JS = r"""
() => [...document.querySelectorAll('.calendarapp-content .fc-event')].map((e, i) => {
  const td = e.closest('[data-date]');
  const txt = (e.innerText || '').replace(/\s+/g, ' ').trim();
  const m = txt.match(/^(AM|PM)\s*(\d+)\s*slots?/i);
  const bg = getComputedStyle(e).backgroundColor;
  e.setAttribute('data-pnp-idx', i);
  return {idx:i, date: td ? td.getAttribute('data-date') : null,
          title: m ? m[1].toUpperCase() : txt.slice(0,2).toUpperCase(),
          slots: m ? parseInt(m[2]) : 0,
          available: bg.replace(/\s/g,'') === 'rgb(55,136,216)', bg};
})
"""


DISMISS_SUCCESS_JS = r"""() => {
  const pops = [...document.querySelectorAll('.swal2-popup, .swal2-container')].filter(e => e.offsetParent !== null || getComputedStyle(e).display !== 'none');
  for (const p of pops) {
    const t = (p.innerText || '').replace(/\s+/g, ' ').trim();
    if (!/success/i.test(t)) continue;                       // "Success", "...Successfully Updated!"
    if (/are you sure|error|invalid|required|failed|warning/i.test(t)) continue;   // hindi ito (kailangan ng desisyon / may problema)
    const ok = p.querySelector('.swal2-confirm') || [...p.querySelectorAll('button')].find(b => /^\s*ok\s*$/i.test(b.innerText || ''));
    if (ok && ok.offsetParent !== null) { ok.click(); return t.slice(0, 120); }
  }
  return null;
}"""


def dismiss_success_ok(page) -> str | None:
    """Pindutin ang OK ng "Success" popup ng PNP Clearance (hal. "Applicant Profile Successfully Updated!").
    Hindi ginagalaw ang "Are you sure?" at ang mga may error. Ibinabalik ang teksto kung may napindot."""
    try:
        return page.evaluate(DISMISS_SUCCESS_JS)
    except Exception:
        return None


def esc(s) -> str:
    return (str(s).replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;"))


class Encoder:
    def __init__(self, book, encoder_name: str, log_dir: Path, auto_confirm: bool = False,
                 payment_checkpoint: bool = False, profile_checkpoint: bool = False,
                 schedule_checkpoint: bool = False, keep_open_on_error: bool = True):
        self.book = book
        self.auto = auto_confirm
        self.payment_checkpoint = payment_checkpoint
        self.profile_checkpoint = profile_checkpoint
        self.schedule_checkpoint = schedule_checkpoint
        self.keep_open_on_error = keep_open_on_error
        self.encoder = encoder_name
        self.log_dir = log_dir
        log_dir.mkdir(exist_ok=True)
        self.log_path = log_dir / f"encode_log_{datetime.now(PH_TZ):%Y%m%d}.csv"
        self.stop_requested = False
        self._captcha: dict = {}  # id(page) -> captcha_watch.Watch
        # QR auto-encode sa background: walang pause, walang hinihintay na tao, hihinto pagkatapos ng Profile Saved
        self.background = False
        # Customer QR (2026.12.5.24): kusang nagsisimula nang naka-minimize, pero nagpa-pause gaya ng walk-in
        self.qr = False
        self._address_loading: set = set()  # mga request ng site para sa listahan ng City/Barangay
        self.client = ""  # pangalan ng applicant (makikita sa taskbar kapag kailangan ang encoder)

    def make_background(self):
        """Background slot: tuloy-tuloy hanggang SAVE PROFILE (walang profile checkpoint), at ang anumang
        kailangang gawin ng tao ay nagiging ERROR "needs staff" sa ERP (hindi naghihintay)."""
        self.background = True
        self.auto = True
        self.profile_checkpoint = False
        self.keep_open_on_error = False
        return self

    def make_qr(self):
        """Customer QR na sinusuri ng encoder (Ian, 2026-12-24): kusang nagsisimula, naka-minimize, humihinto bago ang
        SAVE PROFILE at sa pagpili ng schedule (pulang kurap sa taskbar), at hindi nagsasara pagka-save."""
        self.qr = True
        self.auto = True
        self.profile_checkpoint = True
        self.schedule_checkpoint = True
        return self

    # ---------- CAPTCHA (human in the loop: ang encoder ang sumasagot, hindi ang program) ----------
    def captcha_watch(self, page) -> "captcha_watch.Watch":
        w = self._captcha.get(id(page))
        if w is None:
            w = self._captcha[id(page)] = captcha_watch.Watch(log=lambda m: print(f"[{self.encoder}] {m}"))
        return w

    def captcha_gate(self, page) -> float:
        """Kapag may CAPTCHA: HUMINTO, alertuhin ang encoder (tunog, window sa harap, pulang panel), at hintaying
        siya ang sumagot. Ibinabalik kung ilang segundo naghintay (0 kapag wala)."""
        if self.background:
            st = self.captcha_watch(page).poll(page, force=True) if CAPTCHA_ALERT else None
            if st:
                raise NeedsStaff("CAPTCHA on the PNP site")
            return 0.0
        if not CAPTCHA_ALERT:
            return 0.0

        def show(st):
            self.panel(page, "captcha", "CAPTCHA - your turn", captcha_watch.banner_html(st)
                       + "Nothing else to press here. After the CAPTCHA, the program continues the same step.",
                       [{"id": "stop", "label": "STOP THIS CLIENT", "color": "#595959"}])

        keep = (lambda: self.book.heartbeat(self.encoder, busy=True)) if hasattr(self.book, "heartbeat") else None
        return self.captcha_watch(page).wait(page, show, keep, lambda: self._stop_only(page))

    # ---------- logging ----------
    def log(self, rec: Record, step: str, result: str, detail: str = ""):
        took = None
        if getattr(self, "_t_last", None) is not None:
            took = time.time() - self._t_last
            detail = f"{detail} (+{took:.1f}s)".strip()
        self._t_last = time.time()
        self._last_step = step
        if took is not None and hasattr(self.book, "report_timing"):
            try:
                self.book.report_timing(step, result, took)
            except Exception:
                pass
        with LOG_LOCK:
            new = not self.log_path.exists()
            with open(self.log_path, "a", newline="", encoding="utf-8-sig") as f:
                w = csv.writer(f)
                if new:
                    w.writerow(["Time", "Row", "Email", "Step", "Result", "Detail", "Encoder"])
                w.writerow([datetime.now(PH_TZ).strftime("%Y-%m-%d %H:%M:%S"), rec.row,
                            rec.get("Email"), step, result, detail, self.encoder])
        print(f"[row {rec.row}] {step}: {result} {detail}")

    # ---------- panel / approvals ----------
    def panel(self, page, key, title, html, buttons):
        n = PENDING.count() if isinstance(self.book, ErpStore) else 0
        if n:
            html = (f'<div style="background:#FCE4D6;color:#C00000;padding:6px;border-radius:6px;margin-bottom:6px">'
                    f'<b>{n} update ang HINDI PA NAITALA sa ERP</b> (mabagal o offline ang ERP). Kusang ipinapadala '
                    'ulit; tingnan ang terminal.</div>') + html
            key = f"{key}-p{n}"
        try:
            page.evaluate(PANEL_JS, {"key": key, "title": title, "html": html, "buttons": buttons,
                                     "logo": PANEL_LOGO})
        except Exception:
            pass  # nagna-navigate pa ang page

    def take_action(self, page):
        try:
            a = page.evaluate("() => { const a = window.__pnpAction || null; window.__pnpAction = null; return a; }")
        except Exception:
            return None
        return a

    def wait_for(self, page, done, key, title, html, buttons, poll=0.5):
        """Hinihintay na matapos ang hakbang (done() == True) o pumindot ang encoder ng button."""
        if self.background:
            try:
                if done():
                    return "done"
            except Exception:
                pass
            raise NeedsStaff(re.sub(r"<[^>]+>", "", str(title))[:120] or "staff action needed")
        alert = taskbar_alert.Alert(page, self.client)
        try:
            return self._wait_loop(page, done, key, title, html, buttons, poll, alert)
        finally:
            alert.stop()

    def _wait_loop(self, page, done, key, title, html, buttons, poll, alert):
        last_hb = time.time()
        alerted = False
        while True:
            if hasattr(self.book, "heartbeat") and time.time() - last_hb > 30:
                self.book.heartbeat(self.encoder, busy=True)
                last_hb = time.time()
            if STOP_EVENT.is_set():
                raise StopAll("Isinasara ang Smart Encoder")
            if page.is_closed():
                raise StopAll("Isinara ang browser")
            cap = self.captcha_watch(page).poll(page) if CAPTCHA_ALERT else None
            if cap:  # CAPTCHA habang hinihintay ang encoder: alerto + pulang bahagi sa panel (hindi humihinto)
                self.panel(page, f"{key}-captcha", title, captcha_watch.banner_html(cap) + html, buttons)
            else:
                self.panel(page, key, title, html, buttons)
            a = self.take_action(page)
            if a == "stop":
                raise StopAll("Pinindot ang STOP")
            if a:
                return a
            try:
                if done():
                    return "done"
            except Exception:
                pass
            if not alerted:  # naka-minimize: kukurap nang pula sa taskbar hanggang buksan ng encoder
                alerted = True
                alert.start()
            time.sleep(poll)

    def std_buttons(self, extra=None):
        b = list(extra or [])
        b.append({"id": "reject", "label": "REJECT (skip)", "color": "#C00000"})
        b.append({"id": "stop", "label": "STOP THIS CLIENT", "color": "#595959"})
        return b

    def summary_html(self, rec: Record, keys: list[str], note: str = "") -> str:
        dflt = set(rec.used_defaults())
        rows = []
        for k in keys:
            v = rec.get(k)
            if k == "Birth Date" and rec.birthdate:
                v = rec.birthdate.strftime("%m/%d/%Y")
            if k == "Password":
                v = "•" * 8
            mark = ' <span style="color:#2E7D32">(default)</span>' if k in dflt else ""
            hi = k in ("Given Name", "Middle Name", "Surname", "Birth Date", "PWD ID Number",
                       "PWD Category", "First Time Job Seeker")
            style = "background:#FFF2CC;" if hi else ""
            rows.append(f'<tr style="{style}"><td style="color:#555;padding:2px 6px 2px 0;vertical-align:top">{esc(k)}</td>'
                        f'<td style="font-weight:bold">{esc(v) or "<i style=color:#999>(blangko)</i>"}{mark}</td></tr>')
        return (f'<div style="font-size:16px;font-weight:bold;color:#1F3864;margin-bottom:2px">{esc(client_name(rec))}</div>'
                f'<div style="margin-bottom:6px">Row {rec.row} · {esc(rec.get("Email"))}</div>'
                f'{note}<table style="border-collapse:collapse;font-size:13px">{"".join(rows)}</table>')

    # ---------- field helpers ----------
    def select_text(self, page, sel, text, label):
        if not text:
            return
        r = page.evaluate(SELECT_BY_TEXT_JS, [sel, text])
        if not r.get("ok"):
            raise ValueError(f"{label}: {r.get('reason')}")

    def wait_option(self, page, sel, text, label, timeout=20):
        end = time.time() + timeout
        while time.time() < end:
            if page.evaluate(OPTION_EXISTS_JS, [sel, text]):
                return True
            time.sleep(0.3)
        raise ValueError(f'{label}: hindi lumabas ang "{text}" sa listahan')

    ADDRESS_STATE_JS = r"""() => ['#province', '#city', '#barangay'].map(s => {
      const e = document.querySelector(s); if (!e) return '';
      const o = e.selectedOptions[0];
      return [e.value, o ? o.text : '', e.options.length, (e.options[1] || {}).value || ''].join('|');
    }).join('~')"""

    def address_settled(self, page, quiet: float = 0.8, timeout: float = 15):
        """Hinihintay na tumigil sa pagbabago ang Province/City/Barangay (kinukuha ng site ang listahan sa server)."""
        end = time.time() + timeout
        last, since = page.evaluate(self.ADDRESS_STATE_JS), time.time()
        while time.time() < end:
            time.sleep(0.15)
            now = page.evaluate(self.ADDRESS_STATE_JS)
            if now != last:
                last, since = now, time.time()
            elif time.time() - since >= quiet and not self._address_loading:
                return

    def fill_address(self, page, rec: Record, tries: int = 3):
        """Province -> City -> Barangay. Kapag dumating nang huli ang listahan ng site, nabubura ang napili na;
        kaya hinihintay munang tumigil ang listahan bago at pagkatapos pumili, at inuulit kapag nabura pa rin."""
        prov, city, brgy = rec.get("Province"), rec.get("City/Municipality"), rec.get("Barangay")
        loading = self._address_loading = set()

        def is_list(r) -> bool:
            return bool(re.search(r"/show(City|Barangay)\b", r.url, re.I))

        def started(r):
            if is_list(r):
                loading.add(r)

        def ended(r):
            loading.discard(r)

        page.on("request", started)
        page.on("requestfinished", ended)
        page.on("requestfailed", ended)
        try:
            values = page.evaluate(OPTION_VALUES_JS, ["#province", prov])  # may dalawang MAGUINDANAO
            if not values:
                raise ValueError(f'Province: walang "{prov}" sa listahan')
            picked = lambda sel: norm(page.evaluate(self.READ_FIELD_JS, sel) or "")
            for _ in range(tries):
                self.address_settled(page)
                current = page.evaluate("() => document.querySelector('#province').value")
                if current not in values or not page.evaluate(OPTION_EXISTS_JS, ["#city", city]):
                    for v in values:
                        page.evaluate(SET_BY_VALUE_JS, ["#province", v])
                        try:
                            self.wait_option(page, "#city", city, "City/Municipality", timeout=12)
                            break
                        except ValueError:
                            continue
                    else:
                        raise ValueError(f'City/Municipality: walang "{city}" sa {prov}')
                    self.address_settled(page)
                if picked("#city") != norm(city):
                    self.select_text(page, "#city", city, "City/Municipality")
                    self.address_settled(page)
                self.wait_option(page, "#barangay", brgy, "Barangay")
                if picked("#barangay") != norm(brgy):
                    self.select_text(page, "#barangay", brgy, "Barangay")
                    self.address_settled(page)
                if (picked("#province"), picked("#city"), picked("#barangay")) == (norm(prov), norm(city), norm(brgy)):
                    return
            raise ValueError(f'Barangay: nabubura ng site ang "{brgy}" pagkatapos piliin')
        finally:
            for name, fn in (("request", started), ("requestfinished", ended), ("requestfailed", ended)):
                try:
                    page.remove_listener(name, fn)
                except Exception:
                    pass
            self._address_loading = set()

    def toggle(self, page, sel):
        """I-click ang checkbox (puwedeng may sariling modal ang site)."""
        try:
            page.locator(sel).first.click(timeout=3000)
        except Exception:
            page.evaluate("(s) => document.querySelector(s).click()", sel)
        time.sleep(0.5)

    def fill(self, page, sel, value):
        if value == "":
            return
        loc = page.locator(sel)
        if loc.count() and loc.first.is_enabled():
            loc.first.fill(value)
        else:
            page.evaluate(SET_INPUT_JS, [sel, value])

    # ==================================================================
    # AUTO-CONFIRM helpers (naka-approve na sa ERP, kaya walang checkpoint)
    # ==================================================================
    ERROR_SELECTORS = (".swal2-html-container, .swal2-title, .invalid-feedback, .alert-danger, "
                       ".text-danger, .error, .help-block, label.error")

    def status(self, page, rec: Record, step: str, note: str = ""):
        html = (f'<div>Row {rec.row} · {esc(rec.get("Email"))}</div>'
                f'<div style="margin-top:6px;font-size:15px"><b>{esc(step)}</b></div>'
                f'<div style="color:#555;margin-top:4px">{esc(note)}</div>'
                '<div style="margin-top:8px;color:#2E7D32">Auto mode: naka-approve na sa ERP, '
                'kaya ang program na ang magki-click ng lahat.</div>')
        self.panel(page, f"auto{rec.row}{step}", "PNP Auto Encoder — AUTO", html,
                   [{"id": "stop", "label": "STOP THIS CLIENT", "color": "#595959"}])
        self.captcha_gate(page)  # bago ang bawat hakbang: may CAPTCHA ba?

    def _stop_only(self, page):
        if STOP_EVENT.is_set():
            raise StopAll("Isinasara ang Smart Encoder")
        if page.is_closed():
            raise StopAll("Isinara ang browser")
        if self.take_action(page) == "stop":
            raise StopAll("Pinindot ang STOP")

    def check_stop(self, page) -> float:
        """STOP? + CAPTCHA (humihinto hanggang masagot ng encoder). Ibinabalik ang segundong naghintay sa CAPTCHA,
        para idagdag sa timeout ng hakbang."""
        self._stop_only(page)
        waited = self.captcha_gate(page)
        dismiss_success_ok(page)  # "Success ... OK" ng site: kusa nang pinipindot
        return waited

    def page_errors(self, page) -> str:
        try:
            texts = page.evaluate("""(sel) => [...document.querySelectorAll(sel)]
                .filter(e => e.offsetParent !== null && (e.innerText || '').trim())
                .map(e => e.innerText.trim()).slice(0, 5)""", self.ERROR_SELECTORS)
            return " | ".join(dict.fromkeys(t.replace("\n", " ")[:160] for t in texts))
        except Exception:
            return ""

    def wait_until(self, page, cond, timeout: float, what: str):
        end = time.time() + timeout
        while time.time() < end:
            end += self.check_stop(page)  # hindi kasama sa timeout ang paghihintay sa CAPTCHA
            try:
                if cond():
                    return True
            except Exception:
                pass
            time.sleep(0.4)
        err = self.page_errors(page)
        raise ValueError(f"{what} (hindi natapos sa {int(timeout)}s){': ' + err if err else ''}")

    def click_visible(self, page, locators, timeout: float, what: str):
        end = time.time() + timeout
        while time.time() < end:
            end += self.check_stop(page)  # hindi kasama sa timeout ang paghihintay sa CAPTCHA
            for loc in locators:
                try:
                    l = loc.first
                    if l.count() and l.is_visible() and l.is_enabled():
                        l.click()
                        return True
                except Exception:
                    pass
            time.sleep(0.3)
        err = self.page_errors(page)
        raise ValueError(f"Hindi makita ang button: {what}{': ' + err if err else ''}")

    def btn(self, page, pattern):
        rx = re.compile(pattern, re.I)
        return [page.get_by_role("button", name=rx), page.get_by_role("link", name=rx)]

    # ==================================================================
    # Terms & Conditions (8 checkbox sa 4 na hakbang) — automatic
    # ==================================================================
    def terms_state(self, page) -> dict:
        return page.evaluate("""() => { const b = [...document.querySelectorAll("input[name='term_con[]']")];
            const a = document.querySelector('input[name=agree]');
            return {total: b.length, checked: b.filter(x => x.checked).length, agree: !!(a && a.checked),
                    open: b.some(x => x.getClientRects().length > 0)}; }""")

    def accept_terms(self, page) -> bool:
        agree = page.locator("input[name=agree]").first
        st = self.terms_state(page)
        if st["agree"] and st["total"] >= 8 and st["checked"] == st["total"]:
            return True
        if not st["open"]:
            try:
                agree.click(timeout=3000)
            except Exception:
                page.evaluate("() => document.querySelector('input[name=agree]').click()")
            try:  # hintayin ang Terms window (may fade sa site)
                page.locator("input[name='term_con[]']:visible").first.wait_for(timeout=5000)
            except Exception:
                pass
        time.sleep(0.4)
        for _ in range(8):
            # lagyan ng check ang lahat ng nakikitang checkbox sa modal
            boxes = page.locator("input[name='term_con[]']:visible")
            for i in range(boxes.count()):
                b = boxes.nth(i)
                if not b.is_checked():
                    try:
                        b.click(timeout=2000)
                    except Exception:
                        b.evaluate("el => { el.checked = true; el.dispatchEvent(new Event('change', {bubbles:true})); }")
            fin = page.locator("a[href='#finish']:visible")
            if fin.count():
                fin.first.click()
                time.sleep(0.4)
                break
            nxt = page.locator("a[href='#next']:visible")
            if nxt.count():
                nxt.first.click()
                time.sleep(0.3)
            else:
                break
        time.sleep(0.2)
        st = self.terms_state(page)
        return st["agree"] and st["total"] >= 8 and st["checked"] == st["total"]

    # ==================================================================
    # STEP 1: Registration
    # ==================================================================
    def fill_creds(self, page, rec: Record):
        """Email, password at confirm password: isang tawag sa browser (mabilis). Sinusuri ang laman pagkatapos;
        kapag may hindi tumama, ang dating mabagal na pag-fill ang gagamitin."""
        pairs = [["input[name=email]", rec.get("Email")],
                 ["input[name=password]", rec.get("Password")],
                 ["input[name=confirm_password]", rec.get("Password")]]
        try:
            got = page.evaluate(FILL_CREDS_JS, pairs)
            ok = all(g == v for g, (_, v) in zip(got, pairs))
        except Exception:
            ok = False
        if not ok:
            for sel, v in pairs:
                self.fill(page, sel, v)
        self.log(rec, "Reg: email/password", "OK" if ok else "mabagal na paraan")

    def fill_register_fast(self, page, rec: Record) -> bool:
        """Pangalan, qualifier, sex at birthday sa isang tawag. False kapag may hindi tumama (dating paraan na)."""
        inputs = [["input[name=firstname]", rec.get("Given Name").upper()],
                  ["input[name=middlename]", rec.get("Middle Name").upper()],
                  ["input[name=surname]", rec.get("Surname").upper()]]
        q = norm_qualifier(rec.get("Qualifier"))
        selects = [["select[name=qualifier]", q], ["select[name=gender]", rec.get("Sex")]]
        bd = rec.birthdate
        try:
            got = page.evaluate(FILL_REG_JS, {"inputs": inputs, "selects": selects,
                                              "iso": bd.isoformat(), "shown": bd.strftime("%Y-%m-%d")})
        except Exception:
            return False
        n = lambda v: re.sub(r"\s+", " ", str(v or "")).strip().lower()
        ok = all(v == "" or got.get(sel) == v for sel, v in inputs)
        ok = ok and all(not t or n(got.get(sel)) == n(t) for sel, t in selects)
        return ok and got.get("birthday") == bd.strftime("%Y-%m-%d")

    def register(self, page, rec: Record):
        page.goto(f"{BASE}/register", wait_until="domcontentloaded")
        page.wait_for_selector("input[name=email]")
        self.fill_creds(page, rec)
        if not self.fill_register_fast(page, rec):
            self.fill(page, "input[name=firstname]", rec.get("Given Name").upper())
            self.fill(page, "input[name=middlename]", rec.get("Middle Name").upper())
            self.fill(page, "input[name=surname]", rec.get("Surname").upper())
            if norm_qualifier(rec.get("Qualifier")):
                self.select_text(page, "select[name=qualifier]", norm_qualifier(rec.get("Qualifier")), "Qualifier")
            self.select_text(page, "select[name=gender]", rec.get("Sex"), "Sex")
            self.set_birthday(page, rec.birthdate, "%Y-%m-%d")  # hinihingi ng site: yyyy-mm-dd
        page.keyboard.press("Escape")
        try:
            res = page.evaluate(ACCEPT_TERMS_JS) or {}
        except Exception as e:
            res = {"why": str(e)[:80]}
        terms_ok = bool(res.get("ok"))
        if not terms_ok:
            terms_ok = self.accept_terms(page)  # dating paraan (isa-isang click)
        try:
            st = self.terms_state(page)
            self.log(rec, "Reg: terms", f"{st['checked']}/{st['total']} checkbox, Agree "
                     + ("OK" if st["agree"] else "HINDI") + ("" if res.get("ok") else " (dating paraan)"))
        except Exception:
            pass
        step1 = ("1. Naka-check na ng app ang Terms (8 checkbox) at Agree.<br>" if terms_ok else
                 '1. <span style="color:#C00000">Hindi ma-check ng app ang Terms.</span> '
                 "Lagyan ng check ang 8 checkbox → <b>Agree</b><br>")

        html = self.summary_html(rec, ["Email", "Password", "Given Name", "Middle Name", "Surname",
                                       "Qualifier", "Sex", "Birth Date"],
            note=('<div style="background:#E2EFDA;padding:6px;border-radius:6px;margin-bottom:6px">'
                  f'<b>Gawin ng encoder:</b><br>{step1}'
                  '2. Pindutin ang <b>CREATE ACCOUNT</b><br>3. <b>Approval #1:</b> ikumpara ang Review sa data dito → '
                  '<b>Confirm &amp; Create Account</b><br>4. <b>Approval #2:</b> <b>Yes, Create Account</b><br>'
                  '<i>Hindi na mae-edit ang pangalan at birth date pagkatapos.</i></div>'))
        if self.auto:
            a = self.auto_register(page, rec, terms_ok)
        else:
            a = self.wait_for(page, lambda: "/signin" in page.url, f"reg{rec.row}",
                              "Registration — Approval #1 at #2", html,
                              self.std_buttons([{"id": "has_account", "label": "ALREADY HAS ACCOUNT", "color": "#7F6000"}]))
        if a == "reject":
            raise Rejected("Registration")
        if a == "has_account":
            self.log(rec, "Registration", "Nilaktawan", "may account na raw")
        else:
            self.click_ok(page)
            self.log(rec, "Registration", "OK")
        self.book.write(rec, **{"Status": "Account Created", "Encoder": self.encoder,
                                 "Approved At": datetime.now(PH_TZ).strftime("%Y-%m-%d %H:%M")})

    SET_BIRTHDAY_JS = """([iso, shown]) => {
        const el = document.querySelector('input[name=birthday]');
        if (!el) return false;
        if (window.jQuery) {
          const dp = jQuery(el).data('daterangepicker');
          if (dp && window.moment) {
            const m = window.moment(iso, 'YYYY-MM-DD');
            dp.setStartDate(m); dp.setEndDate(m);
          }
        }
        el.value = shown;
        el.dispatchEvent(new Event('input', {bubbles:true}));
        el.dispatchEvent(new Event('change', {bubbles:true}));
        if (window.jQuery) { jQuery(el).trigger('change'); jQuery(el).trigger('blur'); }
        return el.value;
    }"""

    def set_birthday(self, page, bd: date, fmt: str):
        return page.evaluate(self.SET_BIRTHDAY_JS, [bd.isoformat(), bd.strftime(fmt)])

    def auto_register(self, page, rec: Record, terms_ok: bool) -> str:
        if not terms_ok:
            raise ValueError("Hindi ma-check ang Terms & Conditions")
        self.log(rec, "Reg: form filled", "OK")
        self.status(page, rec, "Registration", "CREATE ACCOUNT → Confirm → Yes")
        self.click_visible(page, self.btn(page, r"^\s*create account\s*$"), 10, "CREATE ACCOUNT")
        confirm = self.btn(page, r"confirm\s*&\s*create account")
        end = time.time() + 15
        date_retry = False
        while time.time() < end:
            self.check_stop(page)
            if any(l.first.count() and l.first.is_visible() for l in confirm):
                break
            err = self.page_errors(page)
            m = re.search(r"format\s+(yyyy-mm-dd|mm/dd/yyyy)", err, re.I)
            if m and not date_retry:
                date_retry = True
                fmt = "%Y-%m-%d" if m.group(1).lower() == "yyyy-mm-dd" else "%m/%d/%Y"
                self.set_birthday(page, rec.birthdate, fmt)
                self.log(rec, "Registration", "Inayos ang birth date", f"format {m.group(1)}")
                self.click_ok(page, timeout=0.5)
                self.click_visible(page, self.btn(page, r"^\s*create account\s*$"), 10, "CREATE ACCOUNT")
                time.sleep(0.5)
                continue
            if EMAIL_EXISTS_RE.search(err or ""):
                raise EmailExists(err)
            time.sleep(0.4)
        self.log(rec, "Reg: confirm shown", "OK")
        self.click_visible(page, confirm, 3, "Confirm & Create Account")
        self.click_visible(page, self.btn(page, r"yes,?\s*create account"), 10, "Yes, Create Account")
        self.log(rec, "Reg: yes clicked", "OK")
        # Pagkatapos ng Yes: /signin (tagumpay) o "Registration failed. Email already exists."
        end = time.time() + 30
        while time.time() < end:
            self.check_stop(page)
            if "/signin" in page.url:
                self.log(rec, "Reg: site finished", "OK")
                return "done"
            err = self.page_errors(page)
            if EMAIL_EXISTS_RE.search(err or ""):
                raise EmailExists(err)
            time.sleep(0.4)
        raise ValueError("Hindi natapos ang registration" + (f": {self.page_errors(page)}" if self.page_errors(page) else ""))

    def click_ok(self, page, timeout=4):
        end = time.time() + timeout
        while time.time() < end:
            try:
                btn = page.locator(".swal2-confirm:visible, button:has-text('OK'):visible").first
                if btn.count():
                    # Maikling timeout: dati ay hanggang 30s ang hinihintay kapag nawala/natakpan ang OK
                    # habang kini-click (hal. lumipat na sa /signin pagkatapos ng registration).
                    try:
                        btn.click(timeout=1500)
                    except Exception:
                        try:
                            btn.evaluate("el => el.click()", timeout=1000)
                        except Exception:
                            continue
                    return True
            except Exception:
                pass
            time.sleep(0.3)
        return False

    # ==================================================================
    # STEP 2: Login
    # ==================================================================
    def try_login(self, page, rec: Record, timeout: float = 20) -> tuple[bool, str]:
        """Sinusubukang mag-login. Ibinabalik ang (naka-login?, mensahe ng site kung pumalya)."""
        t_nav = time.time()
        page.goto(f"{BASE}/signin", wait_until="domcontentloaded")
        t_loaded = time.time() - t_nav
        self.click_ok(page, timeout=1)
        page.wait_for_selector("input[type=email], input[placeholder=Email]")
        t_form = time.time() - t_nav
        if t_form >= 4:  # mabagal ang site o may nakaharang (popup/verification)
            print(f"[TIMING] pnpclearance.ph/signin: bukas ang page sa {t_loaded:.1f}s, lumabas ang email box sa {t_form:.1f}s")
        page.locator("input[type=email], input[placeholder=Email]").first.fill(rec.get("Email"))
        page.locator("input[type=password]").first.fill(rec.get("Password"))
        page.get_by_role("button", name=re.compile("sign in", re.I)).first.click()
        start = time.time()
        end = start + timeout
        settled_since = None
        while time.time() < end:
            if "/signin" not in page.url:
                self.log(rec, "Login", "pumasok", f"{time.time() - start:.1f}s")
                self.dismiss_2fa(page, wait=4)
                return True, ""
            err = self.page_errors(page)
            if err and time.time() - start > 0.8:
                return False, err
            # mabilis na pagtukoy ng palpak na login: tapos na ang network pero nasa /signin pa rin
            try:
                page.wait_for_load_state("networkidle", timeout=500)
                settled_since = settled_since or time.time()
                if time.time() - settled_since > 2.5:
                    return False, self.page_errors(page)
            except Exception:
                settled_since = None
            time.sleep(0.2)
        return False, self.page_errors(page)

    def login(self, page, rec: Record):
        ok, err = self.try_login(page, rec, timeout=30)
        if not ok:
            raise ValueError("Hindi naka-login (mali ang email/password o may error sa site)"
                             + (f": {err}" if err else ""))
        self.log(rec, "Login", "OK")

    def is_registered(self, page, rec: Record) -> bool:
        """Tinitingnan mismo sa pnpclearance.ph kung naka-register na ang email:
        kapag nakapag-login gamit ang email at password, registered na."""
        if self.auto:
            self.status(page, rec, "Tinitingnan kung registered na", "Login sa pnpclearance.ph")
        ok, err = self.try_login(page, rec, timeout=15)
        self.log(rec, "Check registered", "OO" if ok else "HINDI", err)
        if not ok:
            # linisin ang session/popup bago mag-register
            try:
                page.context.clear_cookies()
            except Exception:
                pass
        return ok

    REMIND_SEL = ("button:has-text('Remind Me Later'):visible, a:has-text('Remind Me Later'):visible, "
                  "button:has-text('Remind me later'):visible, a:has-text('Remind me later'):visible")

    def dismiss_2fa(self, page, wait: float = 0):
        """Pinipindot ang "Remind Me Later" sa 2FA popup (hindi ino-on ang 2FA).
        wait>0: hinihintay sandali ang popup pagkatapos mag-login, pero tumitigil agad
        kapag lumabas at napindot na, o kapag tapos nang mag-load ang page at walang popup."""
        end = time.time() + wait
        loaded_at = None
        while True:
            try:
                b = page.locator(self.REMIND_SEL).first
                if b.count():
                    b.click(timeout=2000)
                    try:
                        b.wait_for(state="hidden", timeout=2000)
                    except Exception:
                        pass
                    print("  2FA popup: pinindot ang Remind Me Later")
                    return True
            except Exception:
                pass
            if time.time() >= end:
                return False
            try:
                page.wait_for_load_state("load", timeout=150)
                loaded_at = loaded_at or time.time()
                if time.time() - loaded_at > 1.2:  # tapos nang mag-load, walang popup
                    return False
            except Exception:
                pass
            time.sleep(0.1)

    # ==================================================================
    # STEP 3: Profile
    # ==================================================================
    def profile(self, page, rec: Record):
        page.goto(f"{BASE}/view/Applicant", wait_until="domcontentloaded")
        page.wait_for_selector("#civilstatus")
        self.dismiss_2fa(page)
        before = self.snapshot_form(page)  # blangko kapag bagong account, kaya walang lalabas
        same_person = (self.background or self.qr) and self.same_person(page, rec)
        other_person = self.qr and getattr(self, "has_record", False) and not same_person
        if self.background and getattr(self, "has_record", False) and not same_person:
            raise NeedsStaff("Existing PNP account: the name or birth date on it does not match this customer "
                             "(or could not be read). Nothing was changed on the profile")
        expect: list[tuple[str, str, str, str]] = []  # (selector, label, kind, expected text)

        def keep_old(sel, value) -> bool:
            """Customer QR: hindi binubura ang laman ng lumang account kapag blangko
            sa ERP (hal. magulang/asawa, na hindi itinatanong sa QR form ng PNP)."""
            return (self.background or self.qr) and not value and bool((before.get(sel.lstrip("#")) or "").strip())

        def S(sel, text, label, required=True):
            """Pumili sa dropdown; kapag blangko at optional, ibalik sa walang pinili."""
            if not required and keep_old(sel, text):
                return
            if text:
                self.select_text(page, sel, text, label)
            elif not required:
                page.evaluate(SET_BY_VALUE_JS, [sel, ""])
            expect.append((sel, label, "select", text))

        def T(sel, value, label):
            """Text field: laging ina-update; kapag blangko sa ERP, binubura ang lumang laman."""
            loc = page.locator(sel)
            if not loc.count():
                return
            if loc.first.is_disabled():
                return  # naka-lock ng site (hal. pangalan)
            if keep_old(sel, value):
                return
            loc.first.fill(value or "")
            expect.append((sel, label, "text", value or ""))

        S("#qualifier", norm_qualifier(rec.get("Qualifier")), "Qualifier", required=False)
        S("#gender", rec.get("Sex"), "Sex")
        S("#civilstatus", rec.get("Civil Status"), "Civil Status")
        if rec.get("Birth Cert Reg #"):  # wala na sa ERP: kapag blangko, hindi ginagalaw ang nasa site
            T("#brn", rec.get("Birth Cert Reg #"), "Birth Cert Reg #")

        # PWD
        pwd_checked = page.locator("#pwd").is_checked()
        if rec.is_pwd != pwd_checked:
            self.toggle(page, "#pwd")
        if rec.is_pwd:
            page.wait_for_function("() => !document.querySelector('#pwdnum').disabled", timeout=5000)
            T("#pwdnum", rec.get("PWD ID Number"), "PWD ID Number")
            S("#pwd_category", rec.get("PWD Category"), "PWD Category")

        S("#nationality", rec.get("Nationality"), "Nationality")
        # Birth Place at address: kapag hindi mapili ng program, ang ENCODER ang pipili sa site (pause),
        # at itatama sa ERP ang napili (hindi na mag-e-error).
        site_fix: list[tuple[str, str]] = []  # (field, dahilan)
        try:
            S("#birthplace", rec.get("Birth Place"), "Birth Place")
        except ValueError as e:
            expect[:] = [x for x in expect if x[0] != "#birthplace"]
            site_fix.append(("Birth Place", str(e)))
        if norm(rec.get("Birth Place")) == "other country":
            page.evaluate(SET_INPUT_JS, ["#birthplaceother", rec.get("Birth Place (Other Country)")])
        T("#houseno", rec.get("House No/Building/Street"), "House No/Building/Street")

        # Province -> City -> Barangay
        try:
            self.fill_address(page, rec)
            expect.append(("#province", "Province", "select", rec.get("Province")))
            expect.append(("#city", "City/Municipality", "select", rec.get("City/Municipality")))
            expect.append(("#barangay", "Barangay", "select", rec.get("Barangay")))
        except ValueError as e:
            expect[:] = [x for x in expect if x[0] not in ("#province", "#city", "#barangay")]
            site_fix.append(("Address (Province / City / Barangay)", str(e)))

        self.type_mobile(page, "#cellphone", rec.get("Mobile Number"))
        expect.append(("#cellphone", "Mobile Number", "mobile", rec.get("Mobile Number")))
        T("#telephone", "", "Telephone")                   # wala na sa ERP: laging blangko
        T("#height", rec.get("Height (cm)"), "Height (cm)")
        T("#weight", rec.get("Weight (kg)"), "Weight (kg)")
        S("#complexion", rec.get("Complexion"), "Complexion")
        T("#identifyingmarks", "", "Identifying Marks")    # wala na sa ERP: laging blangko
        S("#bloodtype", rec.get("Blood Type"), "Blood Type")
        S("#religion", rec.get("Religion"), "Religion")
        S("#educationlevel", rec.get("Educational Attainment"), "Educational Attainment")
        occ = rec.get("Occupation")
        if not page.evaluate(OPTION_EXISTS_JS, ["#occupation", occ]):
            occ = "Others"
        S("#occupation", occ, "Occupation")

        for who, pre in (("Father's", "father"), ("Mother's", "mother")):
            T(f"#{pre}givenname", rec.get(f"{who} Given Name").upper(), f"{who} Given Name")
            T(f"#{pre}middlename", rec.get(f"{who} Middle Name").upper(), f"{who} Middle Name")
            T(f"#{pre}surname", rec.get(f"{who} Surname").upper(), f"{who} Surname")
            S(f"#{pre}qualifier", norm_qualifier(rec.get(f"{who} Qualifier")), f"{who} Qualifier", required=False)
            S(f"#{pre}birthplace", rec.get(f"{who} Birth Place"), f"{who} Birth Place", required=False)
        T("#spousegivenname", rec.get("Spouse Given Name").upper(), "Spouse Given Name")
        T("#spousemiddlename", rec.get("Spouse Middle Name").upper(), "Spouse Middle Name")
        T("#spousesurname", rec.get("Spouse Surname").upper(), "Spouse Surname")
        S("#spousequalifier", norm_qualifier(rec.get("Spouse Qualifier")), "Spouse Qualifier", required=False)

        # Pagsusuri: basahin ulit ang form at ikumpara sa ERP bago mag-SAVE PROFILE
        has_record = bool(getattr(self, "has_record", False))
        unresolved = self.verify_profile(page, rec, expect, pause_instead=has_record)

        if self.background:
            if unresolved:
                raise NeedsStaff("Site does not match the ERP: " + ", ".join(l for l, _, _ in unresolved)[:160])
            if rec.is_ftjs:
                raise NeedsStaff("First Time Job Seeker: staff must check the barangay certificate")
        # FTJS: ang checkbox ay nagbubukas ng YES/NO — ang encoder ang pipindot ng YES
        ftjs_note = ""
        if rec.is_ftjs and not page.locator("#ftjs").is_checked():
            self.toggle(page, "#ftjs")
            yes = page.locator("#ftjs_yes:visible")
            if yes.count():
                yes.first.click()
                time.sleep(0.5)
            ftjs_note = ('<div style="background:#FCE4D6;padding:6px;border-radius:6px;margin-bottom:6px">'
                         '<b>First Time Job Seeker = YES</b> (naka-check na ng app). One-time FREE clearance ito: '
                         'siguraduhing may barangay certification bago mag-SAVE PROFILE.</div>')

        keys = ["Civil Status", "PWD ID Number", "PWD Category", "First Time Job Seeker", "Nationality",
                "Birth Place", "House No/Building/Street", "Province", "City/Municipality", "Barangay",
                "Mobile Number", "Height (cm)", "Weight (kg)", "Complexion", "Blood Type", "Religion",
                "Educational Attainment", "Occupation"]
        html = self.summary_html(rec, keys, note=ftjs_note + (
            '<div style="background:#E2EFDA;padding:6px;border-radius:6px;margin-bottom:6px">'
            '<b>Approval #3:</b> suriin ang form, tapos pindutin ang <b>SAVE PROFILE</b> sa site.</div>'))
        start_url = page.url
        saved = lambda: "/profile" in page.url and page.url != start_url
        diffs = self.record_diffs(before, expect)
        diff_html = self.diff_table_html(diffs)
        if diffs:
            self.log(rec, "May record na", f"{len(diffs)} hindi tugma",
                     "; ".join(f"{l}: {o!r}->{n!r}" for l, o, n in diffs)[:400])
            html = html.replace("<b>Approval #3:</b>", diff_html + "<b>Approval #3:</b>", 1)
        if unresolved:
            unresolved_html = ('<div style="background:#FDE7E9;padding:8px;border-radius:6px;margin-bottom:6px;color:#8A1C1C">'
                               '<b>Hindi mapalitan ng program ang mga ito.</b> Itama mismo sa site bago pindutin ang SAVE PROFILE, '
                               'o pindutin ang EDIT at itama sa panel:<br>'
                               + "<br>".join(f"{esc(l)}: nasa site <b>{esc(g)}</b>, sa ERP <b>{esc(e)}</b>" for l, g, e in unresolved)
                               + '</div>')
            diff_html = unresolved_html + diff_html
        if site_fix:
            self.log(rec, "Profile", "hindi mapili ng program", "; ".join(r for _, r in site_fix)[:300])
            diff_html = ('<div style="background:#FDE7E9;padding:8px;border-radius:6px;margin-bottom:6px;color:#8A1C1C">'
                         '<b>Hindi mapili ng program, IKAW ang pumili sa site:</b><br>'
                         + "<br>".join(f"{esc(f)}: {esc(r)}" for f, r in site_fix)
                         + '<br>Piliin ang tamang laman sa site, tapos pindutin ang <b>SAVE PROFILE</b>. '
                         'Itatama rin ng program ang ERP para hindi na mag-error sa susunod.</div>') + diff_html
        if self.background and site_fix:
            raise NeedsStaff("Program could not fill: " + ", ".join(f for f, _ in site_fix)[:160])
        if self.background and diffs and not same_person:
            raise NeedsStaff("The PNP profile already has other details: " + ", ".join(l for l, _, _ in diffs)[:160])
        if other_person:
            diff_html = ('<div style="background:#FDE7E9;padding:8px;border-radius:6px;margin-bottom:6px;color:#8A1C1C">'
                         '<b>CHECK THE NAME AND BIRTH DATE.</b> The existing PNP account does not match this customer, or '
                         'could not be read. If it is another person, press RE-ENCODE (new account).</div>') + diff_html
        # Laging may pause kapag may record na (kahit naka-off ang profile_checkpoint): ang encoder ang pipili ng I-SAVE
        if self.auto and not self.background and (self.profile_checkpoint or diffs or has_record or site_fix):
            cp_keys = ["Sex", "Civil Status", "Birth Date", "PWD ID Number", "PWD Category",
                       "First Time Job Seeker", "Nationality", "Birth Place", "House No/Building/Street",
                       "Province", "City/Municipality", "Barangay", "Mobile Number", "Height (cm)",
                       "Weight (kg)", "Complexion", "Blood Type", "Religion", "Educational Attainment",
                       "Occupation", "Father's Given Name", "Father's Surname", "Mother's Given Name",
                       "Mother's Surname", "Spouse Given Name", "Spouse Surname"]
            def checkpoint_html(edited_note: str = "") -> str:
                return self.summary_html(rec, cp_keys, note=ftjs_note + diff_html + edited_note + (
                    '<div style="background:#FFF2CC;padding:5px 8px;border-radius:6px;margin-bottom:6px">'
                    '<b>CHECKPOINT: PROFILE</b></div>'))
            title = ("Piliin sa site ang address / birth place" if site_fix
                     else "May record na — HINDI TUGMA sa ERP" if (diffs or unresolved)
                     else "May record na — in-update, suriin bago i-save" if has_record
                     else "Profile — suriin bago i-save")
            edited = False  # na-edit at na-save sa ERP: RE-ENCODE na lang ang susunod
            cp_html = checkpoint_html()
            attempt = 0
            while True:
                reenc_ok = not getattr(self, "_reencoded", False)
                # SAVE PROFILE: malaking button sa ibabaw ng alternate email (kasing haba ng STOP THIS CLIENT)
                cp_buttons = [{"id": "edit", "label": "EDIT", "color": "#E07B00"}]
                if reenc_ok:
                    cp_buttons.append({"id": "reencode", "label": "RE-ENCODE (new account)", "color": "#5E35B1"})
                cp_buttons.append({"id": "stop", "label": "STOP THIS CLIENT", "color": "#595959"})
                body = cp_html
                if not edited:
                    body += SAVE_PROFILE_BTN
                if reenc_ok:
                    suggestion = alt_email_for(rec.get("Email"), rec.birthdate) or ""
                    body += ('<div style="margin-top:6px"><b>Alternate email</b> (for RE-ENCODE)'
                             f'<input id="pnp-alt-email" value="{esc(suggestion)}" '
                             'style="width:100%;box-sizing:border-box;margin-top:3px;padding:6px;border:1px solid #7E57C2;'
                             'border-radius:6px;font-family:monospace" onclick="event.stopPropagation()"></div>')
                # Kapag ang SAVE PROFILE ng site mismo ang pinindot ng encoder, tapos na: huwag nang hanapin ang button
                a = self.wait_for(page, saved, f"profcp{rec.row}" + (f"-{attempt}" if attempt else ""),
                                  title, body, cp_buttons)
                attempt += 1
                if a == "edit":
                    # EDIT -> nagiging SAVE: ang mga detalye ay inieedit dito mismo sa panel
                    sv = [{"id": "saveedit", "label": "SAVE", "color": "#1a7f37"},
                          {"id": "canceledit", "label": "CANCEL", "color": "#595959"}]
                    opts = self.book.options() if hasattr(self.book, "options") else {}
                    try:
                        page.evaluate(ADDR_JS, (opts or {}).get("address") or {})
                    except Exception:
                        pass
                    ea = self.wait_for(page, lambda: False, f"profedit{rec.row}-{attempt}",
                                       "Edit details — " + client_name(rec),
                                       edit_form_html(rec, opts), sv)
                    attempt += 1
                    if ea == "saveedit":
                        vals = page.evaluate(READ_EDITS_JS) or {}
                        fields = {}
                        for label, key in EDIT_FIELDS:
                            if label not in vals:
                                continue
                            nv = (vals[label] or "").strip()
                            if nv == (rec.get(label) or "").strip():
                                continue
                            fields[key] = (nv.upper() in ("YES", "TRUE", "Y", "1")) if key == "firstTimeJobSeeker" else nv
                        if fields:
                            fix = getattr(self.book, "correct_profile", None)
                            ok, msg = fix(rec, fields, resync_nbi=True) if fix else (False, "walang suporta ang ERP")
                            if ok:
                                by_key = {k: l for l, k in EDIT_FIELDS}
                                for k, v in fields.items():
                                    rec.data[by_key[k]] = ("YES" if v else "NO") if k == "firstTimeJobSeeker" else v
                                edited = True
                                self.log(rec, "Edit", "na-merge sa ERP",
                                         ", ".join(by_key[k] for k in fields)[:200])
                                cp_html = checkpoint_html(
                                    '<div style="background:#E2EFDA;padding:5px 8px;border-radius:6px;margin-bottom:6px">'
                                    '<b>Saved to ERP.</b> Press <b>RE-ENCODE</b> to encode the new details.'
                                    + ('<br><b>NBI:</b> hindi kusang ie-encode ulit. Pindutin ang <b>Encode</b> sa '
                                       'Encoders Queue and Payment sa POS.' if msg == "NBI_HELD" else '')
                                    + '</div>')
                            else:
                                cp_html = checkpoint_html(
                                    '<div style="background:#FDE7E9;padding:5px 8px;border-radius:6px;margin-bottom:6px;'
                                    f'color:#8A1C1C"><b>Hindi na-save sa ERP:</b> {esc(msg)[:160]}</div>')
                    continue
                if a != "reencode":
                    break
                new_email = (page.evaluate("() => (document.getElementById('pnp-alt-email') || {}).value || ''")
                             or "").strip().lower()
                problem = ("Ilagay ang alternate email." if not new_email else
                           "Mali ang format ng email." if not re.match(r"^[^\s@]+@[^\s@]+\.[^\s@]+$", new_email) else
                           "Dapat iba sa kasalukuyang email." if new_email == rec.get("Email").lower() else "")
                if problem:
                    cp_html = re.sub(r'<div id="reenc-err".*?</div>', "", cp_html) + \
                        f'<div id="reenc-err" style="color:#C00000;font-weight:bold">{esc(problem)}</div>'
                    continue
                self.reencode_new_account(page, rec, new_email)
                return self.profile(page, rec)
            if a == "stop":
                raise StopAll()
            if a == "reject":  # wala nang button sa panel; ginagamit na lang ng mga test / lumang flow
                raise Rejected("Profile")
            self.log(rec, "Profile checkpoint", "Inaprubahan ng encoder")
            if site_fix:
                self.send_site_corrections(page, rec, site_fix)
        if self.auto:
            self.status(page, rec, "Profile", "SAVE PROFILE")
            if not saved():
                self.click_visible(page, self.btn(page, r"^\s*save profile\s*$"), 10, "SAVE PROFILE")
            end = time.time() + 40
            while not saved():
                self.check_stop(page)
                if time.time() > end:
                    err = self.page_errors(page)
                    raise ValueError("Hindi na-save ang profile" + (f": {err}" if err else ""))
                try:  # posibleng may "Are you sure?" na confirmation
                    c = page.locator(".swal2-confirm:visible")
                    if c.count() and not re.search(r"error|invalid|required", self.page_errors(page), re.I):
                        c.first.click()
                except Exception:
                    pass
                time.sleep(0.5)
            a = "done"
        else:
            a = self.wait_for(page, saved, f"prof{rec.row}", "Profile — Approval #3", html, self.std_buttons())
        if a == "reject":
            raise Rejected("Profile")
        self.click_ok(page, timeout=2)
        self.dismiss_2fa(page)
        self.log(rec, "Profile", "OK")
        if self.background and (has_record or diffs):
            # Walang tumingin bago na-save: sabihin sa staff kung ano ang napalitan sa lumang account
            changed = ", ".join(l for l, _, _ in diffs)
            rec.data["Remarks / Error"] = ("Existing PNP account updated. "
                                           + (f"Changed: {changed}" if changed else "No old details were changed"))[:500]
        self.book.write(rec, **{"Status": "Profile Saved", "Encoder": self.encoder,
                                 "Approved At": datetime.now(PH_TZ).strftime("%Y-%m-%d %H:%M")})

    SNAPSHOT_JS = r"""() => {
      const out = {};
      document.querySelectorAll('input[id], select[id], textarea[id]').forEach(el => {
        if (el.type === 'hidden' || el.type === 'password') return;
        if (el.tagName === 'SELECT') { const o = el.selectedOptions[0]; out[el.id] = (!o || o.value === '') ? '' : o.text; }
        else if (el.type === 'checkbox') out[el.id] = el.checked ? 'YES' : 'NO';
        else out[el.id] = el.value || '';
      });
      return out;
    }"""

    IDENTITY_JS = r"""() => [...document.querySelectorAll('input, select, textarea')]
        .filter(e => (e.disabled || e.readOnly) && !['hidden', 'password', 'checkbox', 'radio'].includes(e.type))
        .map(e => e.tagName === 'SELECT' ? ((e.selectedOptions[0] || {}).text || '') : (e.value || ''))
        .map(v => v.trim()).filter(Boolean)"""

    def same_person(self, page, rec: Record) -> bool:
        """Sa customer ba talaga ang nabuksang account? Dapat tugma ang Given Name, Surname at Birth Date na naka-lock
        sa profile page (galing sa registration). Magkakapareho ang office email ng magkaibang tao kapag pareho ang
        apelyido, mga inisyal at taon ng kapanganakan. Kapag hindi mabasa ang mga ito, HINDI ang sagot."""
        import webmail as wm
        bd = rec.birthdate
        given, surname = wm.norm_name(rec.get("Given Name")), wm.norm_name(rec.get("Surname"))
        if not (bd and given and surname):
            return False
        try:
            locked = page.evaluate(self.IDENTITY_JS) or []
        except Exception:
            return False
        dates = {bd.strftime(f) for f in ("%Y-%m-%d", "%m/%d/%Y", "%b %d, %Y", "%B %d, %Y")}
        dates |= {f"{bd:%b} {bd.day}, {bd.year}", f"{bd:%B} {bd.day}, {bd.year}", f"{bd.month}/{bd.day}/{bd.year}"}
        dates = {d.lower() for d in dates}
        names = {wm.norm_name(v) for v in locked}
        return given in names and surname in names and any(v.lower() in dates for v in locked)

    def snapshot_form(self, page) -> dict:
        """Binabasa ang DATING laman ng profile (registered na) bago palitan ng program."""
        try:
            page.wait_for_load_state("networkidle", timeout=2500)
        except Exception:
            pass
        try:
            return page.evaluate(self.SNAPSHOT_JS) or {}
        except Exception:
            return {}

    @staticmethod
    def record_diffs(before: dict, expect) -> list[tuple[str, str, str]]:
        """Mga field na MAY LAMAN na sa site pero iba sa galing ERP: (label, dati, bago)."""
        out, seen = [], set()
        for sel, label, kind, exp in expect:
            key = sel.lstrip("#")
            if key not in before or label in seen:
                continue
            old = (before.get(key) or "").strip()
            new = (exp or "").strip()
            if kind == "mobile":
                o, n = re.sub(r"\D", "", old)[-10:], re.sub(r"\D", "", new)[-10:]
                if len(o) < 10 or o == n:  # blangkong mask ("0__________") = walang laman
                    continue
            elif not old or re.sub(r"^-+|-+$", "", norm(old)) in ("", "select", "please select") \
                    or norm(old) == norm(new):
                continue
            seen.add(label)
            out.append((label, old, new))
        return out

    @staticmethod
    def diff_table_html(diffs) -> str:
        if not diffs:
            return ""
        rows = "".join(f'<tr><td style="padding:2px 4px"><b>{esc(l)}</b></td>'
                       f'<td style="padding:2px 4px;color:#C00000">{esc(o)}</td>'
                       f'<td style="padding:2px 4px;color:#1a7f37">{esc(n) or "<i>(blangko)</i>"}</td></tr>'
                       for l, o, n in diffs)
        return ('<div style="background:#FCE4D6;padding:8px;border-radius:6px;margin-bottom:6px">'
                '<b>MAY RECORD NA sa pnpclearance.ph — HINDI TUGMA sa ERP</b><br>'
                'Papalitan ng galing ERP kapag pinindot ang SAVE PROFILE. Kung ang dati ang tama, '
                'pindutin ang EDIT at itama muna.'
                '<table style="width:100%;border-collapse:collapse;margin-top:4px;font-size:12px">'
                '<tr style="background:#f4cbb3"><th align=left>Field</th><th align=left>Dati (site)</th>'
                f'<th align=left>Bago (ERP)</th></tr>{rows}</table></div>')

    READ_FIELD_JS = r"""
    (sel) => {
      const el = document.querySelector(sel);
      if (!el) return null;
      if (el.tagName === 'SELECT') {
        const o = el.selectedOptions[0];
        return (!o || o.value === '') ? '' : o.text;
      }
      return el.value;
    }
    """

    def type_mobile(self, page, sel: str, mobile: str):
        """May input mask ang site ("0__________"): i-type ang 10 digits (walang 0 sa umpisa)
        gamit ang keyboard para gumana ang mask. Gumagana kahit 09... o 9... ang nasa ERP."""
        digits = re.sub(r"\D", "", mobile or "")[-10:]
        loc = page.locator(sel).first
        if not loc.count() or loc.is_disabled():
            return
        loc.click()
        page.keyboard.press("ControlOrMeta+a")
        page.keyboard.press("Backspace")
        time.sleep(0.1)
        val = loc.input_value()
        # kung walang mask (walang nakahandang 0), i-type ang buong 0 + 10 digits
        to_type = digits if val.startswith("0") else "0" + digits
        page.keyboard.type(to_type, delay=25)
        time.sleep(0.2)
        got = re.sub(r"\D", "", loc.input_value())
        if got[-10:] != digits:  # fallback: ilagay nang direkta
            page.evaluate(SET_INPUT_JS, [sel, "0" + digits])

    def handle_email_exists(self, page, rec: Record, site_msg: str = ""):
        """CREATE ACCOUNT → "Email already exists": may account na ang email kahit hindi nakapag-login kanina.
        1) OK, at subukang mag-Sign In ulit (mas mahabang hintay; baka mabagal lang ang site).
        2) Nakapasok: tuloy gaya ng may record na (pause bago SAVE PROFILE).
        3) Hindi makapasok (iba ang password): pause; RE-ENCODE (bagong account, alternate email) o ang encoder ang
           magsa-Sign In (hal. pagkatapos ng Forgot Password), at kusang tutuloy ang program."""
        self.log(rec, "Registration", "may account na ang email", site_msg)
        self.click_ok(page, timeout=3)
        ok, err = self.try_login(page, rec, timeout=40)
        if not ok and re.search(r"invalid\s+email\s+or\s+password|incorrect|invalid", err or "", re.I):
            # Iba ang password ng lumang account: palitan ng office password gamit ang Forgot Password + webmail
            self.click_ok(page, timeout=2)
            if self.reset_password(page, rec):
                ok, err = self.try_login(page, rec, timeout=40)
        if not ok and self.background:
            raise NeedsStaff("Email already has a PNP account and the program could not sign in "
                             f"(stopped at: {getattr(self, '_last_step', 'Login')})")
        if not ok:
            suggestion = alt_email_for(rec.get("Email"), rec.birthdate) or ""
            if suggestion.lower() == rec.get("Email").lower():
                suggestion = ""
            html = ('<div style="background:#FDE7E9;padding:8px;border-radius:6px;color:#8A1C1C">'
                    f'<b>May account na sa pnpclearance.ph ang {esc(rec.get("Email"))}</b>, pero hindi maka-login gamit '
                    'ang password ng office (iba ang password ng lumang account).</div>'
                    '<p>Piliin:</p><ul style="padding-left:18px;margin:4px 0">'
                    '<li><b>RE-ENCODE (new account)</b>: bagong account gamit ang alternate email sa ibaba '
                    '(parehong details galing ERP; ise-save sa ERP ang email).</li>'
                    '<li>O mag-<b>Sign In</b> dito (hal. pagkatapos ng <i>Forgot Password</i>): kusang tutuloy ang program.</li></ul>'
                    f'<input id="pnp-alt-email" value="{esc(suggestion)}" style="width:100%;margin-top:4px;padding:6px;'
                    'border:1px solid #7E57C2;border-radius:6px;font-family:monospace" onclick="event.stopPropagation()">')
            logged_in = lambda: "pnpclearance" in page.url and not any(x in page.url for x in ("/signin", "/register"))
            attempt = 0
            while True:
                a = self.wait_for(page, logged_in, f"exists{rec.row}-{attempt}", "May account na ang email", html,
                                  self.std_buttons([{"id": "reencode", "label": "RE-ENCODE (new account)",
                                                     "color": "#5E35B1"}]))
                attempt += 1
                if a == "reject":
                    raise Rejected("Registration (may account na ang email)")
                if a == "done":
                    self.log(rec, "Login", "nag-sign in ang encoder")
                    break
                new_email = (page.evaluate("() => (document.getElementById('pnp-alt-email') || {}).value || ''")
                             or "").strip().lower()
                problem = ("Ilagay ang alternate email." if not new_email else
                           "Mali ang format ng email." if not re.match(r"^[^\s@]+@[^\s@]+\.[^\s@]+$", new_email) else
                           "Dapat iba sa kasalukuyang email." if new_email == rec.get("Email").lower() else "")
                if problem:
                    html = re.sub(r'<div id="reenc-err".*?</div>', "", html) + \
                        f'<div id="reenc-err" style="color:#C00000;font-weight:bold">{esc(problem)}</div>'
                    continue
                self.reencode_new_account(page, rec, new_email)
                return
        self.has_record = True
        self.book.write(rec, **{"Status": "Account Created", "Encoder": self.encoder,
                                 "Remarks / Error": "May account na sa pnpclearance.ph (Email already exists); "
                                                    "in-update ang profile",
                                 "Approved At": datetime.now(PH_TZ).strftime("%Y-%m-%d %H:%M")})

    RESET_MAIL_RE = re.compile(r"forgot\s+password|password\s+reset|reset\s+(your\s+)?password", re.I)
    RESET_LINK_RE = re.compile(r"change\s+your\s+password|reset\s+(your\s+)?password|click\s+here", re.I)

    def reset_password(self, page, rec: Record) -> bool:
        """Forgot Password ng pnpclearance.ph → email sa online@primadz.com (webmail, catch-all) → sinusuri ang
        email at pangalan kung tugma sa ERP → "Click here to change your password" → office password.
        True kapag napalitan. Ang password ay hindi ini-log. Isa-isa lang bawat PC (WEBMAIL_LOCK)."""
        if self.background and not rec.get("Email").lower().endswith("@primadz.com"):
            self.log(rec, "Forgot Password", "hindi office email", "hindi mababasa ang reset email")
            return False
        while not WEBMAIL_LOCK.acquire(timeout=1):
            self._stop_only(page)
        try:
            return self._reset_password(page, rec)
        finally:
            WEBMAIL_LOCK.release()

    def _reset_password(self, page, rec: Record) -> bool:
        import webmail as wm
        email, pw = rec.get("Email"), rec.get("Password")
        self.status(page, rec, "Pagpalit ng password", "Forgot Password → webmail → office password")
        # 1) Forgot Password
        try:
            page.goto(f"{BASE}/signin", wait_until="domcontentloaded")
            self.click_ok(page, timeout=1)
            page.get_by_text(re.compile(r"forgot\s+password", re.I)).first.click(timeout=15000)
            box = page.locator("input[type=email]:visible, input[placeholder*=mail i]:visible").first
            box.wait_for(timeout=20000)
            box.fill(email)
            page.get_by_role("button", name=re.compile(r"reset\s+password", re.I)).first.click(timeout=10000)
            end = time.time() + 20
            msg = ""
            while time.time() < end:
                msg = self.page_errors(page)
                if msg:
                    break
                time.sleep(0.4)
            self.log(rec, "Forgot Password", "ipinadala", msg)
            self.click_ok(page, timeout=3)
            if re.search(r"limit|too many|exceed|3 times", msg, re.I):
                self.log(rec, "Forgot Password", "hindi na puwede ngayong araw", msg)
                return False
        except Exception as e:
            self.log(rec, "Forgot Password", "pumalya", str(e).splitlines()[0][:150])
            return False
        mail = chg = None
        try:
            # 2) Webmail (online@primadz.com, office password)
            mail = page.context.new_page()
            if not wm.login(mail, pw):
                self.log(rec, "Webmail", "hindi maka-login", f"{wm.WEBMAIL_USER}: {wm.LAST_ERROR}")
                return False
            # 3) Hanapin ang Forgot Password email ng applicant (hinihintay hanggang 2 minuto)
            found = False
            end = time.time() + 120
            while time.time() < end and not found:
                wm.search(mail, email)
                if wm.open_message(mail, self.RESET_MAIL_RE, timeout=8):
                    text = wm.all_text(mail)
                    name_ok = all(wm.norm_name(x) in wm.norm_name(text)
                                  for x in (rec.get("Given Name"), rec.get("Surname")) if x)
                    if email.lower() in text.lower() and name_ok:
                        found = True
                        break
                    self.log(rec, "Webmail", "hindi tugma ang email/pangalan sa nabuksang email; hinahanap ulit")
                mail.wait_for_timeout(8000)
            if not found:
                self.log(rec, "Webmail", "walang Forgot Password email para sa applicant")
                return False
            link = wm.find_link(mail, self.RESET_LINK_RE)
            if not link:
                self.log(rec, "Webmail", "walang change password link sa email")
                return False
            # 4) Palitan ng office password
            chg = page.context.new_page()
            chg.goto(link, wait_until="domcontentloaded", timeout=60000)
            pws = chg.locator("input[type=password]:visible")
            pws.first.wait_for(timeout=30000)
            for i in range(pws.count()):
                pws.nth(i).fill(pw)
            chg.get_by_role("button", name=re.compile(r"change|reset|update|submit|save|confirm", re.I)).first.click()
            end = time.time() + 30
            done = False
            while time.time() < end:
                t = (self.page_errors(chg) + " " + chg.url).lower()
                if re.search(r"success|changed|updated|signin", t):
                    done = True
                    break
                if re.search(r"expired|invalid|error", self.page_errors(chg), re.I):
                    break
                time.sleep(0.5)
            self.log(rec, "Change password", "OK" if done else "hindi sigurado", self.page_errors(chg))
            self.click_ok(chg, timeout=2)
            return done
        except Exception as e:
            self.log(rec, "Change password", "pumalya", str(e).splitlines()[0][:150])
            return False
        finally:
            for t in (chg, mail):
                try:
                    t and t.close()
                except Exception:
                    pass
            try:
                page.bring_to_front()
            except Exception:
                pass

    def reencode_new_account(self, page, rec: Record, new_email: str):
        """RE-ENCODE: bagong account sa pnpclearance.ph gamit ang alternate email at ang parehong details galing
        ERP. Ise-save sa ERP ang bagong email. Kapag may account na pala sa email na iyon, iyon ang gagamitin."""
        old_email = rec.get("Email")
        self.log(rec, "Re-encode", "bagong account", f"{old_email} -> {new_email}")
        self._reencoded = True
        rec.data["Email"] = new_email
        self.has_record = False
        try:
            page.context.clear_cookies()
        except Exception:
            pass
        if self.is_registered(page, rec):
            self.has_record = True  # may account na sa alternate email: ia-update ito
        else:
            try:
                self.register(page, rec)
                self.login(page, rec)
            except EmailExists:
                self.click_ok(page, timeout=2)
                ok, err = self.try_login(page, rec, timeout=40)
                if not ok:
                    raise ValueError(f"May account na rin ang {new_email} pero hindi maka-login (iba ang password). "
                                     "Gumamit ng ibang alternate email.")
                self.has_record = True
        fix = getattr(self.book, "correct_profile", None)
        if fix:
            ok, msg = fix(rec, {"email": new_email})
            self.log(rec, "ERP", "na-save ang alternate email" if ok else "hindi na-save ang email", msg or new_email)
        self.book.write(rec, **{"Status": "Account Created", "Encoder": self.encoder,
                                 "Remarks / Error": f"RE-ENCODE: bagong account {new_email} (dati {old_email})",
                                 "Approved At": datetime.now(PH_TZ).strftime("%Y-%m-%d %H:%M")})

    def send_site_corrections(self, page, rec: Record, site_fix):
        """Binabasa ang pinili ng encoder sa site at itinatama sa ERP (address / birth place)."""
        read = lambda sel: (page.evaluate(self.READ_FIELD_JS, sel) or "").strip()
        fields = {}
        if any(f.startswith("Address") for f, _ in site_fix):
            fields.update({"province": read("#province"), "city": read("#city"), "barangay": read("#barangay")})
        if any(f == "Birth Place" for f, _ in site_fix):
            fields["birthPlace"] = read("#birthplace")
        fields = {k: v for k, v in fields.items() if v}
        if not fields:
            return
        for k, label in (("province", "Province"), ("city", "City/Municipality"), ("barangay", "Barangay"),
                         ("birthPlace", "Birth Place")):
            if k in fields:
                rec.data[label] = fields[k]
        fix = getattr(self.book, "correct_profile", None)
        if fix:
            ok, msg = fix(rec, fields)
            self.log(rec, "ERP", "naitama ang profile" if ok else "hindi naitama ang profile", msg or str(fields))

    def verify_profile(self, page, rec: Record, expect, pause_instead: bool = False):
        """Ikinukumpara ang laman ng form sa data ng ERP. Isang beses inaayos; kapag mali pa rin, HINDI isi-save
        ang profile. Kapag may record na (pause_instead), ibinabalik ang listahan para makita ng encoder sa pause."""
        def mismatches():
            out = []
            for sel, label, kind, exp in expect:
                got = page.evaluate(self.READ_FIELD_JS, sel)
                if got is None:
                    continue
                if kind == "mobile":
                    if re.sub(r"\D", "", got)[-10:] != re.sub(r"\D", "", exp)[-10:]:
                        out.append((sel, label, kind, exp, got))
                elif norm(got) != norm(exp):
                    out.append((sel, label, kind, exp, got))
            return out

        bad = mismatches()
        address = ("#province", "#city", "#barangay")
        if any(b[0] in address for b in bad):  # sabay-sabay: magkakasunod ang listahan ng tatlo
            try:
                self.fill_address(page, rec)
            except ValueError:
                pass
        for sel, label, kind, exp, got in bad:  # isang beses na pag-aayos
            try:
                if sel in address:
                    continue
                if kind == "select":
                    if exp:
                        self.select_text(page, sel, exp, label)
                    else:
                        page.evaluate(SET_BY_VALUE_JS, [sel, ""])
                elif kind == "mobile":
                    self.type_mobile(page, sel, exp)
                else:
                    page.locator(sel).first.fill(exp)
            except Exception:
                pass
        if bad:
            time.sleep(0.8)
            bad = mismatches()
        if bad:
            detail = "; ".join(f'{l}: ERP="{e}" pero site="{g}"' for _, l, _, e, g in bad)
            if pause_instead:
                self.log(rec, "Profile check", f"{len(bad)} hindi tugma (ipapakita sa pause)", detail[:300])
                return [(l, g, e) for _, l, _, e, g in bad]
            raise ValueError(f"Hindi tugma ang form sa ERP (hindi in-save): {detail}"[:480])
        self.log(rec, "Profile check", "OK", f"{len(expect)} field ang tugma sa ERP")
        return []

    # ==================================================================
    # STEP 4: Appointment
    # ==================================================================
    def appointment(self, page, rec: Record):
        page.goto(f"{BASE}/appointment", wait_until="domcontentloaded")
        page.wait_for_selector("#purpose")
        self.dismiss_2fa(page)
        self.select_text(page, "#purpose", rec.get("Purpose"), "Purpose")
        station_val = POLICE_STATIONS[norm(rec.get("Police Station"))]
        if not page.evaluate(SET_BY_VALUE_JS, ["#pstation", station_val]):
            raise ValueError("Hindi mapili ang Police Station")

        if self.schedule_checkpoint:
            return self.encoder_handles_rest(page, rec)
        if True:
            chosen = None
            for _month in range(3):  # ngayong buwan + 2 susunod
                try:
                    page.wait_for_selector(".calendarapp-content .fc-event", timeout=15000)
                except Exception:
                    pass
                events = page.evaluate(CAL_EVENTS_JS)
                chosen = pick_slot(events, datetime.now(PH_TZ).replace(tzinfo=None))
                if chosen:
                    break
                nxt = page.locator(".fc-next-button")
                if not nxt.count():
                    break
                nxt.first.click()
                time.sleep(1.5)
            if not chosen:
                raise ValueError("Walang available na slot sa susunod na 3 buwan")

            page.locator(f".calendarapp-content .fc-event[data-pnp-idx='{chosen['idx']}']").click()
            d = datetime.strptime(chosen["date"], "%Y-%m-%d")
            label = f"{d:%b %d, %Y} {SLOT_LABEL[chosen['title']]}"
            time.sleep(1)
            sched = page.evaluate("() => (document.getElementById('dateschedule')||{}).innerText || ''")
            if d.strftime("%b %d, %Y") not in sched:
                raise ValueError(f"Hindi napili ang slot (nakita: {sched!r})")
            self.click_ok(page, timeout=0.6)

        for _ in range(2):
            page.locator('a[href="#next"]').first.click()
            time.sleep(0.4)

        html = self.summary_html(rec, ["Purpose", "Police Station"], note=(
            f'<div style="font-size:15px;margin:6px 0"><b>Schedule:</b> {esc(label)}<br>'
            f'<span style="color:#555">({(chosen or {}).get("slots", "?")} slots natitira)</span></div>'
            '<div style="background:#E2EFDA;padding:6px;border-radius:6px;margin-bottom:6px">'
            '<b>Approval #4:</b> pindutin ang <b>SAVE APPOINTMENT</b>, tapos <b>Save</b> sa '
            '"Are you sure?". <i>Hindi na ito mababawi.</i></div>'))
        if self.auto:
            self.status(page, rec, "Appointment", f"{label} → SAVE APPOINTMENT → Save")
            self.click_visible(page, [page.locator('a[href="#finish"]')], 10, "SAVE APPOINTMENT")
            self.click_visible(page, [page.locator(".swal2-confirm"),
                                      page.get_by_role("button", name=re.compile(r"^\s*save\s*$", re.I))],
                               10, "Save (Are you sure?)")
            self.wait_until(page, lambda: "/viewTransaction" in page.url, 40, "Hindi na-save ang appointment")
            a = "done"
        else:
            a = self.wait_for(page, lambda: "/viewTransaction" in page.url, f"appt{rec.row}",
                              "Appointment — Approval #4", html, self.std_buttons())
        if a == "reject":
            raise Rejected("Appointment")
        self.click_ok(page, timeout=4)
        time.sleep(1)
        return self.after_appointment_saved(page, rec, {"label": label, "date": d})

    def after_appointment_saved(self, page, rec: Record, info: dict | None):
        info = info or {}
        label = info.get("label") or ""
        d = info.get("date")

        txs = current_transactions(parse_transactions(page.inner_text("body")), datetime.now(PH_TZ).date())
        tx = next((t for t in txs if d and d.strftime("%b %d, %Y") in t["appointment"]), txs[0] if txs else None)
        if not tx:
            raise ValueError("Na-save pero hindi mabasa ang Reference # sa Transaction History")
        self.log(rec, "Appointment", "OK", f"{tx['reference']} {tx['appointment']}")
        self.book.write(rec, **{
            "Status": "Appointment Saved",
            "Appointment Date": tx["appointment"] or label,
            "Reference #": tx["reference"],
            "Amount To Pay": tx["amount"],
            "Payment Status": tx["status"] or "PENDING",
            "Encoder": self.encoder,
            "Approved At": datetime.now(PH_TZ).strftime("%Y-%m-%d %H:%M"),
            "Remarks / Error": "",
        })
        done_html = (f'<div>Reference #: <b style="font-size:16px">{esc(tx["reference"])}</b><br>'
                     f'Appointment: {esc(tx["appointment"])}<br>Amount: ₱{esc(tx["amount"])}<br><br>'
                     '<b>Ang pagbabayad (LandBank/GCash) ay gagawin ng tao.</b> '
                     'Pindutin ang CONTINUE para sa susunod na applicant.</div>')
        if self.payment_checkpoint:
            self.payment_step(page, rec, tx)
            return
        if self.auto:
            self.panel(page, f"done{rec.row}", "TAPOS — Appointment Saved", done_html, [])
            time.sleep(2)
            return
        a = self.wait_for(page, lambda: False, f"done{rec.row}", "TAPOS — Appointment Saved", done_html,
                          [{"id": "next", "label": "CONTINUE", "color": "#1a7f37"},
                           {"id": "stop", "label": "STOP THIS CLIENT", "color": "#595959"}])
        if a == "stop":
            raise StopAll()

    def encoder_handles_rest(self, page, rec: Record):
        """PAUSE: napili na ang Purpose at Police Station. Mula SCHEDULE hanggang PAYMENT,
        ang ENCODER na ang gagawa. Pagkatapos, pipindutin niya ang DONE."""
        self.log(rec, "Appointment", "PAUSE", "encoder na ang bahala sa schedule hanggang payment")
        html = self.summary_html(rec, ["Purpose", "Police Station"], note=(
            '<div style="background:#FFF2CC;padding:8px;border-radius:6px;margin-bottom:6px">'
            '<b>NAKA-PAUSE ANG AUTOMATION</b><br>'
            'Napili na ang Purpose at Police Station. <b>Ikaw na ang bahala</b>:<br>'
            '1. Pumili ng schedule (asul na AM/PM)<br>2. Next → Next → SAVE APPOINTMENT → Save<br>'
            '3. Payment (GCash / LandBank)<br>'
            'Pagkatapos ng lahat, pindutin ang <b>DONE</b> para maitala sa ERP na tapos na '
            'at lumipat sa susunod na applicant.</div>'))
        buttons = [{"id": "done", "label": "DONE", "color": "#1a7f37"},
                   {"id": "reject", "label": "CANCEL", "color": "#C00000"},
                   {"id": "stop", "label": "STOP THIS CLIENT", "color": "#595959"}]
        attempt = 0
        while True:
            a = self.own_chrome_loop(page, rec, f"manual{rec.row}" + (f"-c{attempt}" if attempt else ""),
                                     "Ikaw na: schedule → payment", html, buttons)
            if a == "stop":
                raise StopAll()
            if a == "reject":
                raise Rejected("Appointment")
            # DONE: tingnan muna sa Transaction History kung may appointment talaga, para hindi maging
            # "QR Ready" sa ERP ang customer na wala pang appointment / QR (2026-12-23).
            tx = self.saved_appointment(page)
            if tx:
                self.finish_from_transactions(page, rec, tx=tx)
                return
            attempt += 1
            self.log(rec, "Appointment", "DONE pero walang appointment", "hindi itinala sa ERP")
            html = re.sub(r'<div id="no-appt".*?</div>', "", html) + (
                '<div id="no-appt" style="background:#FDE7E9;color:#8A1C1C;padding:8px;border-radius:6px;'
                'margin-top:6px"><b>No appointment found on the PNP site yet.</b> Transaction History has no '
                'current appointment for this account, so it was NOT marked done in the ERP. Save the appointment '
                '(and get the payment QR), then press DONE again.</div>')

    def saved_appointment(self, page) -> dict | None:
        """Ang kasalukuyang appointment (ngayon o sa hinaharap) sa Transaction History ng account na ito, o None."""
        try:
            page.goto(f"{BASE}/viewTransaction", wait_until="domcontentloaded")  # laging bago (reload)
            page.wait_for_timeout(1500)
            txs = current_transactions(parse_transactions(page.inner_text("body")), datetime.now(PH_TZ).date())
        except Exception as e:
            print(f"[!] Hindi mabasa ang Transaction History: {e}")
            return None
        return txs[0] if txs else None

    CHROME_BUTTONS = [
        {"id": "chrome", "label": "OPEN IN MY CHROME (LandBank)", "color": "#11998e"},
        {"id": "cp_email", "label": "COPY EMAIL", "color": "#2F5597"},
        {"id": "cp_pass", "label": "COPY PASSWORD", "color": "#2F5597"},
    ]

    def own_chrome_loop(self, page, rec: Record, key: str, title: str, html: str, buttons: list) -> str:
        """Panel na may dagdag na button para sa LandBank: buksan ang pnpclearance sa sariling
        Chrome at kopyahin ang email/password. Bumabalik lang kapag ibang button ang pinindot."""
        hint = ('<div style="background:#E2EFDA;padding:8px;border-radius:6px;margin-top:6px;font-size:12px">'
                '<b>LandBank?</b> Hinaharang ng LandBank ang browser ng program. Pindutin ang '
                '<b>OPEN IN MY CHROME</b>, mag-login (gamitin ang mga button na COPY), '
                'tapos Transaction History → Pay → LandBank. Pagkabayad, bumalik dito at pindutin ang '
                '<b>DONE</b>.</div>')
        msg, n = "", 0
        while True:
            body = html + hint + (f'<div style="color:#1a7f37;font-weight:bold;margin-top:6px">{msg}</div>' if msg else "")
            a = self.wait_for(page, lambda: False, f"{key}-{n}", title, body, self.CHROME_BUTTONS + buttons)
            n += 1
            if a == "chrome":
                ok = open_in_own_chrome(SIGNIN_URL)
                self.log(rec, "Sariling Chrome", "binuksan" if ok else "hindi mabuksan")
                msg = ("Binuksan ang pnpclearance.ph sa sariling Chrome." if ok else
                       "Hindi mabuksan ang Chrome. Buksan ito nang mano-mano: pnpclearance.ph/signin")
                continue
            if a in ("cp_email", "cp_pass"):
                text = rec.get("Email") if a == "cp_email" else getattr(self.book, "password", "")
                what = "EMAIL" if a == "cp_email" else "PASSWORD"
                if text and copy_to_clipboard(text):
                    msg = f"Nakopya ang {what}. I-paste (Ctrl+V) sa Chrome."
                else:
                    msg = f"Hindi makopya ang {what}."
                continue
            return a

    # ==================================================================
    # PAYMENT CHECKPOINT: bubuksan ang "Select Payment Method", tapos ang TAO ang pipili at magbabayad
    # ==================================================================
    def payment_step(self, page, rec: Record, tx: dict):
        info = (f'<div>Reference #: <b style="font-size:16px">{esc(tx["reference"])}</b><br>'
                f'Appointment: {esc(tx["appointment"])}<br>Amount: <b>₱{esc(tx["amount"])}</b></div>')
        stop_btn = {"id": "stop", "label": "STOP THIS CLIENT", "color": "#595959"}
        skip_btn = {"id": "skip", "label": "SKIP (pay later)", "color": "#7F6000"}
        self.log(rec, "Payment", "Checkpoint", tx["reference"])

        # 1) Checkpoint: ang ENCODER ang pipili ng paraan ng bayad
        html = (info + '<div style="background:#FFF2CC;padding:8px;border-radius:6px;margin:8px 0">'
                '<b>CHECKPOINT: PAYMENT</b><br>Piliin ang paraan ng bayad. Ang program ang magki-click '
                'hanggang lumabas ang <b>QR code</b>, tapos ikaw ang mag-i-scan gamit ang cellphone.</div>'
                '<div style="color:#555;font-size:12px">Hindi nagbabayad ang program.</div>')
        a = self.wait_for(page, lambda: False, f"paysel{rec.row}", "Payment — pumili ng paraan", html,
                          [{"id": "gcash", "label": "GCASH", "color": "#0057E4"},
                           {"id": "lbp", "label": "LANDBANK", "color": "#11998e"}, skip_btn, stop_btn])
        if a == "stop":
            raise StopAll()
        if a == "skip":
            self.book.write(rec, **{"Remarks / Error": "Hindi pa bayad (nilaktawan ang payment)"})
            self.log(rec, "Payment", "Nilaktawan")
            return

        method = "GCash" if a == "gcash" else "LandBank"
        qr_ok, note = self.open_payment_qr(page, a)
        self.log(rec, "Payment", f"{method}: {'QR page' if qr_ok else 'hindi nakarating sa QR'}", note)

        # 2) Hintayin ang encoder na mag-scan at magbayad
        html = (info + '<div style="background:#E2EFDA;padding:8px;border-radius:6px;margin:8px 0">'
                + ((f'<b>{esc(note)}</b>' if method == "LandBank" and "QRPh" in note else
                    f'<b>{method} QR:</b> i-scan gamit ang cellphone at bayaran.') if qr_ok else
                   f'<span style="color:#C00000"><b>Hindi kusang nabuksan ang {method} QR.</b></span> '
                   f'{esc(note)}<br>Ituloy nang mano-mano sa site.')
                + '<br>Pagkatapos magbayad, pindutin ang <b>PAYMENT DONE</b>.</div>')
        a = self.wait_for(page, lambda: False, f"payqr{rec.row}", f"Payment — {method}", html,
                          [{"id": "paid", "label": "PAYMENT DONE", "color": "#1a7f37"}, skip_btn, stop_btn])
        if a == "stop":
            raise StopAll()
        if a == "paid":
            status = self.refresh_payment_status(page, tx)
            self.book.write(rec, **{"Payment Status": status or "PENDING",
                                     "Remarks / Error": "" if status == "PAID" else
                                     f"{method}: sinabing bayad na pero {status or 'hindi pa'} sa Transaction History"})
            self.log(rec, "Payment", status or "?", method)
        else:
            self.book.write(rec, **{"Remarks / Error": f"Hindi pa bayad ({method}, nilaktawan)"})
            self.log(rec, "Payment", "Nilaktawan", method)

    def open_payment_qr(self, page, method_id: str) -> tuple[bool, str]:
        """Click here to Pay → GCash/LandBank → Yes, proceed → redirect sa QR/payment page."""
        try:
            if "/viewTransaction" not in page.url:
                page.goto(f"{BASE}/viewTransaction", wait_until="domcontentloaded")
                time.sleep(1)
            self.click_ok(page, timeout=1)
            sel = "#payment-gcash" if method_id == "gcash" else "#payment-lbp"
            if not page.locator(f"{sel}:visible").count():
                self.click_visible(page, self.btn(page, r"click here to pay"), 8, "Click here to Pay")
            self.click_visible(page, [page.locator(sel)], 8, "GCash" if method_id == "gcash" else "LandBank")
            self.click_visible(page, [page.locator(".swal2-confirm"),
                                      page.get_by_role("button", name=re.compile(r"yes,?\s*proceed", re.I))],
                               8, "Yes, proceed")
            end = time.time() + 45
            while time.time() < end:
                self.check_stop(page)
                if "/viewTransaction" not in page.url:
                    time.sleep(2)
                    note = page.url.split("?")[0]
                    if method_id == "lbp":
                        note = self.prepare_landbank_qrph(page) or note
                    return True, note
                msg = self.page_errors(page)
                try:
                    msg = msg or page.evaluate("() => [...document.querySelectorAll('.alertify-notifier .ajs-message')]"
                                               ".map(e => e.innerText).join(' | ')")
                except Exception:
                    pass
                if msg and re.search(r"error|fail|already|paid|exist|inquir", msg, re.I):
                    return False, msg[:200]
                time.sleep(0.5)
            return False, "Hindi nag-redirect sa payment page"
        except StopAll:
            raise
        except Exception as e:
            return False, str(e)[:200]

    def prepare_landbank_qrph(self, page) -> str:
        """Sa LandBank Link.BizPortal: piliin ang 'Payment via QRPh'. Ang CAPTCHA at
        'Continue' ay gagawin ng encoder (hindi bina-bypass ng program ang CAPTCHA)."""
        try:
            page.wait_for_selector("#paymode", timeout=15000)
            ok = page.evaluate("""() => {
                const s = document.getElementById('paymode');
                const o = [...s.options].find(o => /qrph/i.test(o.text));
                if (!o) return false;
                s.value = o.value;
                s.dispatchEvent(new Event('change', {bubbles: true}));
                return true; }""")
            if ok:
                return ("LandBank: napili na ang 'Payment via QRPh'. I-type ang CAPTCHA, pindutin ang "
                        "Continue, tapos i-scan ang QR.")
        except Exception as e:
            print("[!] Hindi mapili ang QRPh sa LandBank:", e)
        return ""

    def refresh_payment_status(self, page, tx: dict) -> str:
        try:
            page.goto(f"{BASE}/viewTransaction", wait_until="domcontentloaded")
            time.sleep(1.5)
            self.click_ok(page, timeout=1)
            for t in parse_transactions(page.inner_text("body")):
                if t["reference"] == tx["reference"]:
                    return t["status"]
        except Exception as e:
            print("[!] Hindi ma-check ang payment status:", e)
        return ""

    # ==================================================================
    def error_panel(self, page, rec: Record, step: str, msg: str) -> str:
        """Hindi isinasara ang browser kapag may error: ipinapakita ang error at ang encoder ang pipili."""
        where = {"Account Created": "PROFILE", "Profile Saved": "APPOINTMENT"}.get(step, "LOGIN / REGISTER")
        html = (f'<div>Row {rec.row} · {esc(rec.get("Email"))}</div>'
                f'<div style="background:#FCE4D6;padding:8px;border-radius:6px;margin:6px 0;color:#C00000">'
                f'<b>ERROR sa {where}:</b><br>{esc(msg)}</div>'
                '<div style="font-size:12px;margin-bottom:6px">Hindi isinara ang browser. Pumili:<br>'
                '• <b>Itama mismo sa site</b>, ituloy nang mano-mano hanggang matapos, tapos pindutin ang '
                '<b>DONE</b> (itatala sa ERP na tapos na).<br>'
                '• <b>RETRY</b>: uulitin ng program ang hakbang na ito (hal. kapag mabagal lang ang site). '
                'Tandaan: data galing ERP ulit ang ilalagay.<br>'
                '• Kung mali ang data sa ERP: pindutin ang <b>NEXT APPLICANT</b>, itama sa ERP, at i-Encode ulit.</div>')
        a = self.own_chrome_loop(page, rec, f"err{rec.row}", "May ERROR — hindi isinara", html,
                          [{"id": "manual", "label": "DONE (manual)", "color": "#1a7f37"},
                           {"id": "retry", "label": "RETRY", "color": "#2F5597"},
                           {"id": "next", "label": "NEXT APPLICANT", "color": "#7F6000"},
                           {"id": "stop", "label": "STOP THIS CLIENT", "color": "#595959"}])
        if a == "stop":
            raise StopAll()
        return a

    def finish_from_transactions(self, page, rec: Record, note: str = "", tx: dict | None = None):
        """TAPOS NA: itinatala sa ERP na tapos na ang encode. Hindi na binabasa ang Reference # at Appointment
        (desisyon 2026-12-01: hindi na ito kailangan sa ERP), kaya agad nakakalipat sa susunod na applicant."""
        self.log(rec, "Appointment", "TAPOS NA", note or "pinindot ng encoder")
        vals = {
            "Status": "Appointment Saved",
            "Encoder": self.encoder,
            "Approved At": datetime.now(PH_TZ).strftime("%Y-%m-%d %H:%M"),
            "Remarks / Error": note,
        }
        if tx:  # nakita sa Transaction History: itala rin ang Reference # at appointment
            vals.update({"Reference #": tx.get("reference") or "", "Appointment Date": tx.get("appointment") or "",
                         "Amount To Pay": tx.get("amount") or "", "Payment Status": tx.get("status") or "PENDING"})
        self.book.write(rec, **vals)
        return None

    def stopped(self, rec: Record, step: str, why):
        """STOP o isinara ang window: ang applicant na ito lang ang hihinto. Itinatala sa ERP bilang Error, para hindi
        kunin nang paulit-ulit at hindi maharangan ang ibang nakapila; Encode ulit sa ERP para ituloy."""
        what = "Window closed" if "Isinara" in str(why) else "Stopped"
        if rec.status == "Appointment Saved":  # tapos na ang appointment: hindi ibinabalik sa Error
            vals = {"Remarks / Error": f"{what} by {self.encoder} before payment was confirmed"}
        else:
            vals = {"Remarks / Error": f"[{step}] {what} by {self.encoder}. Press Encode to try again."}
            if isinstance(self.book, ErpStore):
                vals["Status"] = "Error"
        try:
            self.book.write(rec, **vals)
        except Exception as e:
            print(f"[!] Hindi naitala sa ERP ang paghinto: {e}")
        self.log(rec, step, what, str(why))

    def process(self, browser, rec: Record):
        problems = validate(rec)
        if problems:
            self.book.write(rec, **{"Status": "Error", "Remarks / Error": "; ".join(problems)})
            self.log(rec, "Validation", "Error", "; ".join(problems))
            return
        if LAYOUT["side_by_side"] and not self.background:
            ctx = browser.new_context(no_viewport=True)  # sumusunod sa laki ng kalahating window
        else:
            ctx = browser.new_context(viewport={"width": 1366, "height": 860})
        page = ctx.new_page()
        page.set_default_timeout(30000)
        self.client = client_name(rec)
        if self.background or self.qr or LAYOUT["start_minimized"]:
            minimize_window(page)
        step = rec.status
        self.has_record = False
        self._reencoded = False
        t0 = time.time()
        self._t_last = t0
        try:
          while True:  # inuulit kapag pinili ng encoder ang SUBUKAN ULIT
            try:
                if step in ("Pending", "Ready", ""):
                    # Unahin ang ALTERNATE email (buo ang birth year): dito madalas ang tamang account ng bumabalik na
                    # customer na may maling spelling sa lumang account. Kapag wala, ang regular na email.
                    alt = alt_email_for(rec.get("Email"), rec.birthdate)
                    if alt:
                        regular = rec.get("Email")
                        rec.data["Email"] = alt
                        if self.is_registered(page, rec):
                            self.log(rec, "Alternate email", "may account", alt)
                        else:
                            rec.data["Email"] = regular
                            alt = ""
                    if alt or self.is_registered(page, rec):
                        # Registered na: walang bagong account; ia-update ang profile (may pause bago i-save; sa
                        # background ay walang pause, pero dapat tugma ang pangalan at birth date: same_person)
                        self.has_record = True
                        self.book.write(rec, **{"Status": "Account Created", "Encoder": self.encoder,
                                                 "Remarks / Error": ("Registered na sa pnpclearance.ph"
                                                                     + (f" (alternate email {alt})" if alt else "")
                                                                     + "; in-update ang profile"),
                                                 "Approved At": datetime.now(PH_TZ).strftime("%Y-%m-%d %H:%M")})
                        step = "Account Created"
                    else:
                        try:
                            self.register(page, rec)
                            step = "Account Created"
                            self.login(page, rec)
                        except EmailExists as ee:
                            self.handle_email_exists(page, rec, str(ee))
                            step = "Account Created"
                elif "/signin" in page.url or page.url == "about:blank":
                    self.login(page, rec)
                if step == "Account Created":
                    self.profile(page, rec)
                    step = "Profile Saved"
                if step == "Profile Saved" and self.background:
                    self.log(rec, "Background", "Profile Saved", "QR auto-encode: the cashier continues")
                    break
                if step == "Profile Saved":
                    self.appointment(page, rec)
                break
            except NeedsStaff as e:
                self.book.write(rec, **{"Status": "Error",
                                         "Remarks / Error": f"Needs staff [{step}]: {e}"[:500]})
                self.log(rec, step, "Needs staff", str(e))
                break
            except Rejected as e:
                vals = {"Remarks / Error": f"Ni-reject ng {self.encoder} sa {e} "
                                           f"({datetime.now(PH_TZ):%m/%d %H:%M}). Itama sa ERP at i-approve ulit."}
                if isinstance(self.book, ErpStore):
                    vals["Status"] = "Error"  # para hindi kunin ulit hangga't hindi naaayos
                self.book.write(rec, **vals)
                self.log(rec, str(e), "Rejected")
                break
            except StopAll as e:
                if not STOP_EVENT.is_set():
                    self.stopped(rec, step, e)
                raise
            except Exception as e:
                shot = self.log_dir / f"error_row{rec.row}_{datetime.now(PH_TZ):%H%M%S}.png"
                try:
                    page.screenshot(path=str(shot), full_page=True)
                except Exception:
                    pass
                msg = f"{type(e).__name__}: {e}"
                erp_mode = isinstance(self.book, ErpStore)
                self.book.write(rec, **{"Status": "Error" if (erp_mode or step in ("Pending", "Ready")) else step,
                                         "Remarks / Error": f"[{step}] {msg}"[:500]})
                self.log(rec, step, "Error", msg)
                traceback.print_exc()
                if self.auto and not self.keep_open_on_error:
                    break
                a = self.error_panel(page, rec, step, msg)
                if a == "retry":
                    self.log(rec, step, "Subukan ulit")
                    if step in ("Pending", "Ready", ""):
                        try:
                            page.context.clear_cookies()
                        except Exception:
                            pass
                        page.goto("about:blank")
                    else:
                        page.goto(f"{BASE}/signin", wait_until="domcontentloaded")
                    continue
                if a == "manual":
                    self.finish_from_transactions(page, rec, note=f"Tinapos nang mano-mano ng {self.encoder} "
                                                                  f"pagkatapos ng error sa {step}")
                break
        finally:
            print(f"[row {rec.row}] Kabuuang oras: {time.time() - t0:.1f}s")
            try:
                ctx.close()
            except Exception:
                pass
            if hasattr(self.book, "release"):
                self.book.release(rec)


BACKGROUND_SLOT_BASE = 100  # slot ng background window (hiwalay sa 0..max_par-1 ng mga nakikitang window)
BACKGROUND_POLL_SECONDS = 10  # isa-isa ang kuha: 10s ang pagitan ng pagbukas ng bawat background window
BACKGROUND_DEFAULT = 3  # sabay na QR customer bawat PC (config "background_parallel")
BACKGROUND_MAX = 5


def background_slots_from(cfg: dict) -> int:
    """Ilang sabay na background (QR) window sa PC na ito. Ang lumang "background_slots" (kusang isinulat na 1 ng
    setup ng 5.15 hanggang 5.17) ay hindi na sinusunod, maliban sa 0 na sadyang pagpatay sa PC na iyon."""
    if "background_parallel" not in cfg and str(cfg.get("background_slots", "")).strip() == "0":
        return 0
    try:
        n = int(cfg.get("background_parallel", BACKGROUND_DEFAULT) or 0)
    except (TypeError, ValueError):
        n = BACKGROUND_DEFAULT
    return max(0, min(BACKGROUND_MAX, n))


def run_parallel(store, queue, handled: set, max_par: int, watch: int, make_enc, name: str,
                 background_slots: int = 0):
    """Isang thread at Chromium window bawat applicant (hanggang max_par). Bawat thread ay may sariling
    Playwright at Encoder. Ang STOP, error o pagsara ng isang window ay para lang sa applicant na iyon; tuloy ang iba.
    Para ihinto ang lahat: Quit Smart Encoder (notification area) o Ctrl+C.
    background_slots: dagdag na naka-minimize na window para sa QR auto-encode (nagpa-pause gaya ng walk-in),
    tumatakbo kahit puno ang max_par; hindi binibilang sa "busy" ng PC."""
    from playwright.sync_api import sync_playwright
    lock = threading.Lock()
    active: dict = {}          # erp_id -> Thread
    bg_active: set = set()     # erp_id ng mga background (QR) window
    free_slots = list(range(max_par))
    free_bg = [BACKGROUND_SLOT_BASE + i for i in range(max(0, int(background_slots or 0)))]
    last_bg_poll = 0.0

    def worker(rec, slot):
        erp_id = rec.data.get("_erp_id")
        bg = slot >= BACKGROUND_SLOT_BASE
        try:
            with sync_playwright() as wpw:
                b = launch_browser(wpw, slot, background=True) if bg else launch_browser(wpw, slot)
                if b is None:
                    print("[X] Hindi mabuksan ang browser para sa", rec.get("Email"))
                    store.release(rec)
                    return
                try:
                    enc = make_enc()
                    if bg and rec.data.get("_staff_check"):
                        enc.make_qr()
                        print(f"[QR] Customer QR: {rec.get('Email')} (naka-minimize; hihinto bago ang SAVE PROFILE)")
                    elif bg:  # lumang ERP: hanggang Profile Saved lang
                        enc.make_background()
                        print(f"[background] QR customer: {rec.get('Email')} (hanggang Profile Saved)")
                    enc.process(b, rec)
                finally:
                    try:
                        b.close()
                    except Exception:
                        pass
        except StopAll as e:
            print(f"[{rec.get('Email')}] Itinigil ang window na ito lang: {e}")
        except Exception as e:
            print(f"[!] May error sa window ni {rec.get('Email')}: {e}")
            traceback.print_exc()
        finally:
            with lock:
                active.pop(erp_id, None)
                if bg:
                    bg_active.discard(erp_id)
                    free_bg.append(slot)
                    free_bg.sort()
                else:
                    free_slots.append(slot)
                    free_slots.sort()

    pending = list(queue)
    waiting_msg = False
    try:
        while not STOP_EVENT.is_set():
            # Unahin ang mga update na hindi naitala dati, bago kumuha ng bago (kada 15s habang may naiwan)
            if hasattr(store, "flush_pending") and time.time() - getattr(store, "_last_flush", 0) > 15:
                store._last_flush = time.time()
                try:
                    store.flush_pending()
                except Exception as e:
                    print("[!] Hindi maipadala ang mga naiwang update:", e)
            started = False
            for rec in pending:
                erp_id = rec.data.get("_erp_id")
                with lock:
                    if erp_id in active:
                        continue  # bukas na sa ibang window ng PC na ito
                key = handled_key(rec)
                if key in handled:
                    store.release(rec)
                    continue
                with lock:
                    if not free_slots:
                        store.release(rec)
                        continue
                    slot = free_slots.pop(0)
                    handled.add(key)
                    t = threading.Thread(target=worker, args=(rec, slot), daemon=True, name=f"encode-{slot}")
                    active[erp_id] = t
                t.start()
                started = True
                waiting_msg = False
            pending = []
            # Isang tanong sa ERP: online ang PC, at kung may naghihintay (PNP, QR, NBI, PrimeOne). Saka lang mag-claim.
            with lock:
                store.open_ids = list(active)
                busy = len(active) - len(bg_active)  # ang background window ay hindi binibilang na busy
            refresh_erp_user(store)
            store.heartbeat(getattr(store, "erp_user", "") or ("" if ERP_USER_HOOK else name), busy=busy > 0)
            # QR auto-encode: hiwalay na naka-minimize na window, kahit busy ang mga nakikitang window
            if free_bg and hasattr(store, "background_record") and time.time() - last_bg_poll >= BACKGROUND_POLL_SECONDS \
                    and work_hint.should_ask("qr"):
                last_bg_poll = time.time()
                with lock:
                    ids = list(active)
                bg_rec = store.background_record(exclude=ids)
                if bg_rec is not None:
                    erp_id = bg_rec.data.get("_erp_id")
                    with lock:  # excludeIds: hindi ibibigay ng ERP ang bukas na sa PC na ito
                        slot = free_bg.pop(0)
                        t = threading.Thread(target=worker, args=(bg_rec, slot), daemon=True,
                                             name=f"background-{slot}")
                        active[erp_id] = t
                        bg_active.add(erp_id)
                    t.start()
            with lock:
                ids = list(active)
                busy = len(active) - len(bg_active)  # ang background window ay hindi binibilang na busy
            RUN_STATE["busy"] = busy
            _tell_nbi_pnp_open(busy)
            if busy < max_par and work_hint.should_ask("pnp"):
                try:
                    pending = [r for r in store.records(exclude=ids) if r.status in RESUMABLE]
                except Exception as e:
                    print("Hindi makuha ang listahan (susubukan ulit):", e)
            if pending:
                continue
            if not watch and busy == 0:
                break
            if not waiting_msg and busy == 0:
                print(f"Naghihintay ng applicant mula sa POS (bawat {watch or 3}s). Ctrl+C para huminto.")
                waiting_msg = True
            if hasattr(store, "check_online") and time.time() - getattr(store, "_last_check", 0) > 60:
                store._last_check = time.time()
                msg = store.check_online()
                if msg.startswith("OK") != getattr(store, "_last_ok", True) or not msg.startswith("OK") and msg != getattr(store, "_last_msg", ""):
                    print("ERP: " + msg)
                store._last_ok, store._last_msg = msg.startswith("OK"), msg
            for _ in range(max(1, watch or 3) * 5):
                if STOP_EVENT.is_set():
                    break
                time.sleep(0.2)
    except KeyboardInterrupt:
        STOP_EVENT.set()
        print("Itinigil (Ctrl+C)")
    finally:
        with lock:
            threads = list(active.values())
        for t in threads:
            t.join(timeout=20)


LAYOUT = {"side_by_side": False, "start_minimized": False}  # pinupunan sa main() mula sa config

ERP_LOGIN_JS = """() => { try {
  const s = JSON.parse(localStorage.getItem('primadz_auth_session_v1') || 'null');
  return s && s.email && (!s.expiresAt || s.expiresAt > Date.now()) ? String(s.email) : '';
} catch (e) { return ''; } }"""


SET_THIS_PC_JS = """(rid) => { try {
  if (localStorage.getItem('primadz_pnp_this_pc_runner') !== rid) localStorage.setItem('primadz_pnp_this_pc_runner', rid);
  localStorage.setItem('primadz_pnp_this_pc_source', 'smart-encoder');  // sigurado ang PC ID dito (hindi luma)
  return true; } catch (e) { return false; } }"""


def set_erp_this_pc(ctx, runner_id: str):
    """Inilalagay sa ERP window ang PC ID ng computer na ito ("PC na ito" sa POS), para laging tugma."""
    if ctx is None or not runner_id:
        return
    for pg in list(getattr(ctx, "pages", []) or []):
        try:
            if pg.url.startswith("http"):
                pg.evaluate(SET_THIS_PC_JS, runner_id)
        except Exception:
            continue


def erp_login_email(ctx) -> str:
    """Ang account na naka-login sa ERP window (kaliwa); blangko kapag wala pang naka-login."""
    if ctx is None:
        return ""
    for pg in list(getattr(ctx, "pages", []) or []):
        try:
            email = pg.evaluate(ERP_LOGIN_JS)
        except Exception:
            continue
        if email:
            return str(email).strip()
    return ""


# Hindi natuloy ang ERP page: hindi natapos ang mga script nito, blangko, o nasa "Loading PRIMADZ Workspace" pa rin
ERP_STUCK_JS = r"""
() => {
  const nav = performance.getEntriesByType('navigation')[0];
  if (!nav || !nav.domContentLoadedEventStart) return true;
  const text = (document.body && document.body.innerText || '').trim();
  return !text || /Loading PRIMADZ Workspace/i.test(text);
}
"""


class ErpWindowWatch:
    """Nire-reload ang ERP window kapag naiwan itong naglo-load (hal. nawalang koneksyon sa isang file ng page).
    Tinatawag ang check() sa main thread. Humahaba ang pagitan ng bawat ulit para makatapos ang mabagal na PC."""

    def __init__(self, ctx, erp_url: str, wait: float = 25):
        self.page = ctx.pages[0] if ctx is not None and ctx.pages else None
        self.erp_url, self.first_wait, self.wait = erp_url, wait, wait
        self.since: float | None = None

    def _stuck(self) -> bool:
        from urllib.parse import urlsplit
        url = self.page.url
        if not url.startswith("http"):
            return url == "about:blank" or url.startswith("chrome-error")
        if urlsplit(url).netloc != urlsplit(self.erp_url).netloc:
            return False
        return bool(self.page.evaluate(ERP_STUCK_JS))

    def check(self):
        try:
            if self.page is None or self.page.is_closed():
                return
            if not self._stuck():
                self.since, self.wait = None, self.first_wait
                return
            now = time.time()
            if self.since is None:
                self.since = now
            if now - self.since < self.wait:
                return
            print("ERP window: hindi natuloy ang pag-load, nire-reload...")
            self.wait = min(self.wait * 2, 120)
            url = self.page.url if self.page.url.startswith("http") else self.erp_url
            self.since = now
            self.page.goto(url, wait_until="commit", timeout=10000)
        except Exception:
            pass  # susubukan ulit sa susunod na check


ERP_USER_HOOK = None  # tinatawag bawat ikot: kinukuha ulit ang naka-login sa ERP (kapag nagpalit ng encoder)


def refresh_erp_user(store):
    if ERP_USER_HOOK is None:
        return
    try:
        u = ERP_USER_HOOK()
    except Exception:
        return
    if u != getattr(store, "erp_user", ""):
        store.erp_user = u
        print(f"Naka-link sa ERP account: {u} (pareho ng naka-login sa ERP)" if u else
              "Nag-logout sa ERP: walang naka-link na account hanggang may mag-login.")


def _tell_nbi_pnp_open(n: int) -> None:
    """Side by side ng NPC at NBI: sinasabi sa NBI kung ilang NPC Chromium ang bukas (inaayos ng NBI ang sarili nito)."""
    try:
        import nbi_encoder
        nbi_encoder.PNP_OPEN = int(n)
        nbi_encoder.SIDE_BY_SIDE = bool(LAYOUT["side_by_side"])
    except Exception:
        pass


def screen_size() -> tuple[int, int]:
    """Laki ng screen (logical pixels), bawas ang taskbar / menu bar. Fallback 1920x1080."""
    try:
        if sys.platform.startswith("win"):
            import ctypes
            u = ctypes.windll.user32
            return int(u.GetSystemMetrics(0)), int(u.GetSystemMetrics(1)) - 48
        if sys.platform == "darwin":
            import subprocess
            out = subprocess.run(["osascript", "-e",
                                  'tell application "Finder" to get bounds of window of desktop'],
                                 capture_output=True, text=True, timeout=5).stdout
            nums = [int(x) for x in re.findall(r"-?\d+", out)]
            if len(nums) == 4:
                return nums[2] - nums[0], nums[3] - nums[1] - 30
    except Exception:
        pass
    return 1920, 1032


def half_window_args(side: str, slot: int = 0) -> list[str]:
    """--window-position/--window-size para sa kaliwa o kanang kalahati ng screen.
    slot: pang-ilang sabay na window (bahagyang inuusog para makita ang bawat isa)."""
    w, h = screen_size()
    half = w // 2
    off = 40 * max(0, slot)
    x = (0 if side == "left" else half) + off
    return [f"--window-position={x},{off}", f"--window-size={max(600, half - off)},{max(500, h - off)}"]


def _browser_channels():
    return ["chrome", None, "msedge"] if sys.platform == "darwin" else [None, "chrome", "msedge"]


SIGNIN_URL = "https://pnpclearance.ph/signin"


def open_in_own_chrome(url: str) -> bool:
    """Binubuksan ang URL sa SARILING Google Chrome ng PC (hindi sa browser ng program).
    Kailangan ito sa LandBank: hinaharang nila ang browser na kontrolado ng program."""
    import subprocess, webbrowser
    try:
        if sys.platform.startswith("win"):
            import os
            for base in (os.environ.get("PROGRAMFILES", r"C:\Program Files"),
                         os.environ.get("PROGRAMFILES(X86)", r"C:\Program Files (x86)"),
                         os.environ.get("LOCALAPPDATA", "")):
                exe = Path(base) / "Google" / "Chrome" / "Application" / "chrome.exe"
                if base and exe.exists():
                    subprocess.Popen([str(exe), url])
                    return True
        if sys.platform == "darwin":
            # -n + default profile: napupunta sa SARILING Chrome, hindi sa Chrome ng program
            r = subprocess.run(["open", "-na", "Google Chrome", "--args", url], capture_output=True)
            if r.returncode == 0:
                return True
    except Exception:
        pass
    try:
        return bool(webbrowser.open(url))
    except Exception:
        return False


def copy_to_clipboard(text: str) -> bool:
    import subprocess
    try:
        if sys.platform.startswith("win"):
            subprocess.run(["clip"], input=text.encode("utf-16-le"), check=True)
            return True
        if sys.platform == "darwin":
            subprocess.run(["pbcopy"], input=text.encode(), check=True)
            return True
    except Exception:
        pass
    return False


def with_sandbox(launch, *args, **kw):
    """Binubuksan ang Chrome/Chromium nang NAKA-sandbox (gaya ng karaniwang Chrome). Kung hindi, nilalagyan ng
    Playwright ng --no-sandbox, kaya lumalabas sa Chrome ang "You are using an unsupported command-line flag".
    Kapag pumalya ang may sandbox, ang dating paraan ang gagamitin."""
    if sys.platform in ("win32", "darwin"):
        try:
            return launch(*args, chromium_sandbox=True, **kw)
        except Exception as e:
            print(f"[i] Hindi mabuksan nang naka-sandbox ({str(e).splitlines()[0][:120]}); dating paraan.")
    return launch(*args, **kw)


# tuloy ang page kahit naka-minimize (hindi pinapabagal ng Chrome ang timers)
MINIMIZED_ARGS = ["--start-minimized", "--disable-background-timer-throttling", "--disable-renderer-backgrounding",
                  "--disable-backgrounding-occluded-windows"]
BACKGROUND_ARGS = MINIMIZED_ARGS + ["--window-size=1366,900"]


def minimize_window(page) -> bool:
    """Mini-minimize ang window ng page. False kapag hindi nagawa (mananatiling nakikita; hindi kritikal)."""
    try:
        cdp = page.context.new_cdp_session(page)
        try:
            win = cdp.send("Browser.getWindowForTarget")["windowId"]
            cdp.send("Browser.setWindowBounds", {"windowId": win, "bounds": {"windowState": "minimized"}})
        finally:
            cdp.detach()
        return True
    except Exception:
        return False


def launch_browser(pw, slot: int = 0, background: bool = False):
    t_launch = time.time()
    b = _launch_browser(pw, slot, background)
    print(f"[TIMING] Pagbukas ng browser: {time.time() - t_launch:.1f}s")
    return b


def _launch_browser(pw, slot: int = 0, background: bool = False):
    """Sa Mac, ang naka-install na Google Chrome ang uunahin (may Mac na hindi
    suportado ng Chromium ng Playwright, hal. macOS 13). Sa Windows, Chromium muna.
    Kapag side_by_side: sa KANANG kalahati ng screen lalabas ang automation."""
    for channel in _browser_channels():
        try:
            kw = {"headless": False, "slow_mo": SLOW_MO}
            if background:
                # naka-minimize: hindi nakaharang sa encoder. Pagbukas niya, kasinglaki ng ibang window ng automation
                kw["args"] = (half_window_args("right", slot - BACKGROUND_SLOT_BASE) + MINIMIZED_ARGS
                              if LAYOUT["side_by_side"] else list(BACKGROUND_ARGS))
            else:
                args = half_window_args("right", slot) if LAYOUT["side_by_side"] else []
                if LAYOUT["start_minimized"]:
                    args += MINIMIZED_ARGS
                if args:
                    kw["args"] = args
            if channel:
                kw["channel"] = channel
            b = with_sandbox(pw.chromium.launch, **kw)
            print("Browser:", channel or "chromium (Playwright)")
            return b
        except Exception as e:
            print(f"Hindi mabuksan ang {channel or 'chromium'}: {str(e).splitlines()[0]}")
    return None


def open_erp_window(pw, here: Path, erp_url: str):
    """Binubuksan ang ERP sa KALIWANG kalahati ng screen, sa sariling profile para
    matandaan ang login (folder erp-profile/, hindi isinasama sa GitHub)."""
    for channel in _browser_channels():
        try:
            kw = {"headless": False, "no_viewport": True, "args": half_window_args("left")}
            if channel:
                kw["channel"] = channel
            ctx = with_sandbox(pw.chromium.launch_persistent_context, str(here / "erp-profile"), **kw)
            # Huwag hayaang kusang i-dismiss ng Playwright ang confirm/prompt ng ERP:
            # ang tao ang sasagot sa mga iyon.
            keep = lambda d: None
            for pg in ctx.pages:
                pg.on("dialog", keep)
            ctx.on("page", lambda pg: pg.on("dialog", keep))
            page = ctx.pages[0] if ctx.pages else ctx.new_page()
        except Exception as e:
            print(f"Hindi mabuksan ang ERP window ({channel or 'chromium'}): {str(e).splitlines()[0]}")
            continue
        # Bukas na ang window: hindi na lilipat sa ibang browser kahit mabagal ang ERP (naka-lock ang erp-profile).
        # Hindi hinihintay matapos ang page; ErpWindowWatch ang uulit kapag hindi ito natuloy.
        try:
            page.goto(erp_url, wait_until="commit", timeout=20000)
            print("ERP window: bukas sa kaliwa ng screen")
        except Exception as e:
            print(f"ERP window: mabagal ang koneksyon sa ERP, uulitin ({str(e).splitlines()[0]})")
        return ctx
    return None


def setup_config(here: Path) -> bool:
    """Unang takbo: gagawa ng config.json para sa ERP mode (walang Excel)."""
    import json
    print("=" * 60)
    print(" UNANG SETUP: kukunin ang mga applicant sa erp.primadz.com")
    print("=" * 60)
    try:
        token = input("I-paste ang PNP_RUNNER_TOKEN (galing sa Hostinger / admin): ").strip()
        if len(token) < 24:
            print("[X] Mukhang mali ang token (dapat 24+ characters). Patakbuhin ulit ang run.bat.")
            return False
        b = input("Branch ng PC na ito? [1] San Pablo  [2] Cabuyao  [Enter] Lahat: ").strip()
        branch = {"1": "SAN_PABLO", "2": "CABUYAO"}.get(b, "")
        runner_id = input("Pangalan ng PC na ito (hal. SP-PC1): ").strip() or ""
        encoder = ""
        erp_username = ""  # kinukuha sa naka-login sa ERP window (hindi na itinatanong)
        pnp_password = OFFICE_PNP_PASSWORD  # universal password ng office; hindi na itinatanong
    except (EOFError, KeyboardInterrupt):
        return False
    cfg = {
        "source": "erp",
        "erp_url": "https://erp.primadz.com",
        "runner_token": token,
        "pnp_password": pnp_password,
        "branch": branch,
        "runner_id": runner_id,
        "encoder_name": encoder,
        "erp_username": erp_username,
        "watch_seconds": 3,
        "auto_confirm": True,
        "payment_checkpoint": True,
        "profile_checkpoint": True,
        "schedule_checkpoint": True,
        "keep_open_on_error": True,
        "pace_ms": 300,
        "side_by_side": True,
        "open_erp_window": True,
        "include_errors": False,
        "max_parallel": 3,
        "background_parallel": 3,
    }
    (here / "config.json").write_text(json.dumps(cfg, indent=2), encoding="utf-8")
    print(f"[OK] Nagawa ang config.json sa {here}")
    return True


# Mga file na hindi ginagalaw ng update (setting at log ng bawat PC)
KEEP_ON_UPDATE = {"config.json"}
# Ang launcher na nagpapatakbo ngayon ng program: binabasa ng Windows cmd ang .bat habang tumatakbo,
# kaya hindi ito pinapalitan habang bukas; ise-save bilang <pangalan>.new kapag may pagbabago.
RUNNING_LAUNCHERS = {"run.bat", "run.command", "run-primeone.bat", "run-primeone.command"}


def apply_update(here: Path, data: dict) -> bool:
    """Pinapalitan ang buong package (ZIP mula sa ERP) maliban sa config.json at logs. Sinusuri muna ang
    checksum, ang VERSION sa loob, at kung tamang Python ang pnp_encoder.py. May backup na pnp_encoder.prev.py.
    Ibinabalik kung napalitan."""
    import base64
    import hashlib
    import io
    import zipfile
    version = str(data.get("version") or "")
    if not data.get("zipBase64") or not version or version == VERSION:
        return False
    raw = base64.b64decode(data["zipBase64"])
    if hashlib.sha256(raw).hexdigest() != data.get("sha256"):
        raise ValueError("hindi tugma ang checksum")
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        mains = [n for n in z.namelist() if n.rsplit("/", 1)[-1] == "pnp_encoder.py"]
        if len(mains) != 1:
            raise ValueError("walang pnp_encoder.py sa ZIP")
        root = mains[0][: -len("pnp_encoder.py")]
        code = z.read(mains[0]).decode("utf-8")
        compile(code, "pnp_encoder.py", "exec")  # SyntaxError: hindi papalitan
        if f'VERSION = "{version}"' not in code:
            raise ValueError("hindi tugma ang VERSION sa loob ng pnp_encoder.py")
        files = {}
        for n in z.namelist():
            rel = n[len(root):]
            if not n.startswith(root) or not rel or n.endswith("/"):
                continue
            if rel in KEEP_ON_UPDATE or rel.startswith(("logs/", "erp-profile/", "primeone-profile/", "nbi-profile")) or ".." in rel.split("/"):
                continue
            files[rel] = z.read(n)
    (here / "pnp_encoder.prev.py").write_bytes((here / "pnp_encoder.py").read_bytes())
    for rel, content in files.items():
        target = here / rel
        if target.exists() and target.read_bytes() == content:
            continue  # walang pagbabago: huwag galawin
        target.parent.mkdir(parents=True, exist_ok=True)
        tmp = target.with_name(target.name + ".new")
        tmp.write_bytes(content)
        if rel in RUNNING_LAUNCHERS and target.exists():
            print(f"[UPDATE] May bagong {rel}: naka-save bilang {tmp.name}. Isara ang program, burahin ang "
                  f"{rel}, at palitan ang pangalan ng {tmp.name} ng {rel}.")
            continue
        tmp.replace(target)
        if rel.endswith((".command", ".sh")) and not sys.platform.startswith("win"):
            try:
                target.chmod(0o755)  # para ma-double-click sa Mac
            except OSError:
                pass
    return True


UPDATE_SECONDS = 60  # pinakamatagal na paghihintay sa update bago ituloy ang kasalukuyang bersyon


def fetch_update(url: str, token: str) -> dict:
    """Kinukuha ang update nang may hangganan ang KABUUANG oras (ang timeout ng koneksyon ay bawat basa lang)."""
    import http.client
    out: dict = {}

    def run():
        for wait in (1, 3, None):  # pag-download lang ito, kaya ligtas ulitin kapag naputol (hal. WinError 10054)
            try:
                out["data"] = http_json("GET", url, token)
                return
            except (OSError, http.client.HTTPException, ValueError) as e:
                if wait is None:
                    out["error"] = e
                    return
                print(f"[UPDATE] Naputol ang koneksyon ({e}). Uulitin...")
                time.sleep(wait)
            except Exception as e:  # sumagot ang ERP nang may error: huwag ulitin
                out["error"] = e
                return
    t = threading.Thread(target=run, daemon=True, name="self-update")
    t.start()
    t.join(UPDATE_SECONDS)
    if "error" in out:
        raise out["error"]
    if "data" not in out:
        raise TimeoutError(f"lampas {UPDATE_SECONDS}s ang pag-download; susubukan ulit sa susunod na bukas")
    return out["data"]


def self_update(cfg: dict, here: Path, entry: str = "pnp_encoder.py"):
    """Sa pagbukas: kung may bagong bersyon sa ERP, i-download, palitan ang package at buksan ulit.
    Hindi kailanman pinipigilan ang encode: kapag may problema, tuloy sa kasalukuyang bersyon."""
    import subprocess
    if cfg.get("auto_update") is False or not cfg.get("erp_url") or not cfg.get("runner_token"):
        return
    try:
        platform = "mac" if sys.platform == "darwin" else "windows"
        print("Tinitingnan kung may update...")
        data = fetch_update(f"{str(cfg['erp_url']).rstrip('/')}/api/pnp-runner/update"
                            f"?have={VERSION}&platform={platform}", cfg["runner_token"])
        if not apply_update(here, data):
            return
    except Exception as e:
        print(f"[!] Hindi ma-update ({e}). Tuloy sa bersyon {VERSION}.")
        return
    print(f"[UPDATE] Na-update sa bersyon {data.get('version')}: {data.get('notes') or ''}")
    print("[UPDATE] Binubuksan ulit ang program...")
    sys.exit(subprocess.call([sys.executable, str(here / entry)] + sys.argv[1:]))


APP_NAME = "Smart Encoder"


def ensure_launcher(here: Path) -> str:
    """Gumagawa ng "Smart Encoder" sa Desktop na may icon (shortcut sa Windows, .app sa Mac), kung wala pa.
    Ginagawa ito mismo sa PC (hindi dina-download), kaya walang babala ng Windows/Mac sa pagbukas.
    Ibinabalik ang path ng ginawa ('' kapag wala o may problema)."""
    import subprocess
    try:
        if (here / "launcher.failed").read_text(encoding="utf-8").strip() == VERSION:
            return ""
    except OSError:
        pass
    home = Path.home()
    desktop = next((d for d in (home / "Desktop", home / "OneDrive" / "Desktop") if d.is_dir()), None)
    if desktop is None:
        return ""
    try:
        if sys.platform.startswith("win"):
            lnk = desktop / f"{APP_NAME}.lnk"
            if lnk.exists():
                return str(lnk)
            env = dict(os.environ, LNK=str(lnk), TARGET=str(here / "run.bat"), WORKDIR=str(here),
                       ICON=str(here / "assets" / "icon.ico"))
            # 1) VBScript (mabilis, kasama sa Windows); 2) PowerShell (mas mabagal sa ilang PC)
            vbs = here / "make_shortcut.vbs"
            vbs.write_text(
                'Set e = CreateObject("WScript.Shell").Environment("PROCESS")\r\n'
                'Set s = CreateObject("WScript.Shell").CreateShortcut(e("LNK"))\r\n'
                's.TargetPath = e("TARGET")\r\ns.WorkingDirectory = e("WORKDIR")\r\n'
                's.IconLocation = e("ICON")\r\ns.Description = "PNP at TPL Smart Encoder"\r\ns.Save\r\n',
                encoding="ascii")
            attempts = [
                (["cscript", "//nologo", "//B", str(vbs)], 60),
                (["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-Command",
                  "$s=(New-Object -ComObject WScript.Shell).CreateShortcut($env:LNK);"
                  "$s.TargetPath=$env:TARGET;$s.WorkingDirectory=$env:WORKDIR;"
                  "$s.IconLocation=$env:ICON;$s.Description='PNP at TPL Smart Encoder';$s.Save()"], 120),
            ]
            last = ""
            try:
                for cmd, limit in attempts:
                    try:
                        subprocess.run(cmd, env=env, capture_output=True, timeout=limit)
                    except Exception as e:
                        last = str(e).splitlines()[0]
                    if lnk.exists():
                        return str(lnk)
            finally:
                try:
                    vbs.unlink()
                except OSError:
                    pass
            raise RuntimeError((last or "hindi pinayagan ng Windows") + ". Gawin nang mano-mano: right-click ang "
                               "run.bat > Send to > Desktop (create shortcut); sa Properties > Change Icon, "
                               "piliin ang assets\\icon.ico.")
        if sys.platform == "darwin":
            # Alisin ang "downloaded" na marka sa sariling folder ng program (walang "cannot verify" na babala)
            subprocess.run(["xattr", "-dr", "com.apple.quarantine", str(here)], capture_output=True, timeout=30)
            # Siguraduhing may execute permission ang mga .command (nawawala ito kapag na-update o na-unzip)
            for f in here.glob("*.command"):
                try:
                    f.chmod(0o755)
                except OSError:
                    pass
            # .command sa Desktop: laging nagbubukas ng Terminal ang Mac (mas maaasahan kaysa sa .app na
            # hindi napapatakbo ng ilang macOS dahil walang signature)
            cmd = desktop / f"{APP_NAME}.command"
            script = f'#!/bin/bash\nexec "{here / "run.command"}"\n'
            if not (cmd.exists() and cmd.read_text(encoding="utf-8") == script):
                cmd.write_text(script, encoding="utf-8")
            cmd.chmod(0o755)
            subprocess.run(["xattr", "-d", "com.apple.quarantine", str(cmd)], capture_output=True, timeout=10)
            icns = here / "assets" / "icon.icns"
            if icns.exists():  # icon ng file (hindi mahalaga kung pumalya)
                try:
                    subprocess.run(
                        ["osascript", "-l", "JavaScript", "-e",
                         "function run(a){ObjC.import('AppKit');var i=$.NSImage.alloc.initWithContentsOfFile(a[0]);"
                         "return $.NSWorkspace.sharedWorkspace.setIconForFileOptions(i,a[1],0);}",
                         str(icns), str(cmd)], capture_output=True, timeout=15)
                except Exception:
                    pass
            # Alisin ang dating .app na ginawa ng program na ito (hindi gumagana sa ilang Mac)
            old_app = desktop / f"{APP_NAME}.app"
            try:
                old_exe = old_app / "Contents" / "MacOS" / "SmartEncoder"
                if old_exe.exists() and "run.command" in old_exe.read_text(encoding="utf-8"):
                    import shutil
                    shutil.rmtree(old_app, ignore_errors=True)
            except Exception:
                pass
            return str(cmd)
    except Exception as e:
        print(f"[!] Hindi magawa ang {APP_NAME} sa Desktop: {e}")
        try:  # huwag nang subukan ulit sa bersyong ito (mano-mano na lang)
            (here / "launcher.failed").write_text(VERSION, encoding="utf-8")
        except OSError:
            pass
    return ""


def machine_id(here: Path) -> str:
    """Sariling ID ng computer na ito (ginagawa minsan, naka-save sa machine.id; hindi isinasama sa package)."""
    import uuid
    f = here / "machine.id"
    try:
        v = f.read_text(encoding="utf-8").strip()
        if v:
            return v[:80]
    except OSError:
        pass
    v = uuid.uuid4().hex
    try:
        f.write_text(v, encoding="utf-8")
    except OSError:
        pass
    return v


def computer_pc_id() -> str:
    """PC ID mula sa pangalan ng computer (hindi nagbabago, hindi galing sa pangalan ng tao)."""
    import socket
    host = re.sub(r"[^A-Z0-9-]", "", (socket.gethostname() or "").upper().split(".")[0])[:40]
    return host or "PC"


def resolve_runner_id(cfg: dict, here: Path) -> str:
    """Ang PC ID ng computer na ito: ang "runner_id" sa config.json; kapag wala, ang pangalan ng computer (ise-save).
    Hindi na ginagamit ang pangalan ng encoder (puwedeng pareho sa dalawang PC, kaya nag-aagawan sila sa Encode)."""
    rid = str(cfg.get("runner_id") or "").strip()
    if rid:
        return rid[:80]
    rid = computer_pc_id()
    try:
        import json
        saved = load_config(here)
        saved["runner_id"] = rid
        (here / "config.json").write_text(json.dumps(saved, indent=2), encoding="utf-8")
        cfg["runner_id"] = rid
    except Exception:
        pass
    return rid


def start_side_window(here: Path, script: str, lock_name: str, label: str) -> bool:
    """Binubuksan ang ibang encoder sa HIWALAY na window."""
    import subprocess
    py = sys.executable
    if not (here / script).exists():
        return False
    lock = here / lock_name
    try:
        if lock.exists() and time.time() - lock.stat().st_mtime < 90:
            print(f"{label}: bukas na sa ibang window.")
            return False
    except OSError:
        pass
    try:
        if sys.platform.startswith("win"):
            subprocess.Popen([py, str(here / script)], cwd=str(here),
                             creationflags=getattr(subprocess, "CREATE_NEW_CONSOLE", 0x10))
        elif sys.platform == "darwin":
            cmd = f"cd '{here}' && '{py}' {script}"
            subprocess.run(["osascript", "-e", f'tell application "Terminal" to do script "{cmd}"'],
                           capture_output=True, timeout=30)
        else:
            subprocess.Popen([py, str(here / script)], cwd=str(here))
        return True
    except Exception as e:
        print(f"[!] Hindi mabuksan ang {label} window: {e}")
        return False


def start_nbi_window(here: Path) -> bool:
    """NBI encoder: tahimik na naghihintay; bubukas lang ang Chrome kapag may NPC + NBI para sa PC na ito."""
    return start_side_window(here, "nbi_encoder.py", "nbi.lock", "NBI")


def _encoding_now() -> bool:
    if RUN_STATE["busy"] > 0:
        return True
    for name in ("nbi_encoder", "primeone_encoder"):
        mod = sys.modules.get(name)
        if mod is not None and getattr(mod, "BUSY", None):
            return True
    return False


def _taken_over():
    """Binuksan ulit ang Smart Encoder: ihinto ito para ang bago ang tumakbo (isa lang sa notification area)."""
    print("[i] Binuksan ulit ang Smart Encoder: isinasara ang window na ito (ang bago na ang tatakbo).")
    RUN_STATE["takeover"] = True
    STOP_EVENT.set()

    def force():  # kapag hindi tumigil (hal. naghihintay ng login sa ERP): isara na
        time.sleep(15)
        try:
            import tray
            tray.close_console()
        except Exception:
            pass
        os._exit(0)
    threading.Thread(target=force, daemon=True).start()


def single_instance(here: Path) -> bool:
    """Isang Smart Encoder lang bawat PC. Ibinabalik ang False kapag ang dating bukas ang mananatili."""
    try:
        import instance
        import tray
    except Exception:
        return True
    try:
        res = instance.claim(here, _encoding_now, _taken_over, tray.show_console)
    except Exception as e:
        print(f"[i] Hindi masuri kung may bukas pang Smart Encoder: {e}")
        return True
    if res == "other":
        print("[!] Bukas pa ang Smart Encoder at may ine-encode. Hindi ito isinara; ipinakita ang terminal nito "
              "(i-click din ang icon sa tabi ng orasan). Isasara ang window na ito.")
        time.sleep(6)
        tray.close_console()
        return False
    return True


def hide_terminal(here: Path, cfg: dict):
    """Windows: terminal sa notification area (config "tray": false para i-off)."""
    try:
        import tray
        tray.start(here, cfg, on_quit=STOP_EVENT.set)
    except Exception as e:
        print(f"[tray] {e}")


def show_terminal(stop: bool = False):
    """Ipinapakita ulit ang terminal. stop: inaalis din ang icon (matatapos na ang program)."""
    try:
        import tray
        tray.stop() if stop else tray.show_console()
    except Exception:
        pass


class Background:
    """Pinapatakbo ang fn sa likod. wait(): hinihintay matapos (o ma-set ang stop); inilalabas ang error ng fn."""

    def __init__(self, fn):
        self.error: Exception | None = None

        def run():
            try:
                fn()
            except Exception as e:
                self.error = e
        self._thread = threading.Thread(target=run, daemon=True, name="erp-start")
        self._thread.start()

    def wait(self, stop: threading.Event, tick=lambda: None):
        while self._thread.is_alive() and not stop.is_set():
            tick()
            self._thread.join(0.2)
        if self.error is not None:
            raise self.error


def main():
    global USE_TK
    here = Path(__file__).resolve().parent
    xlsx_arg = len(sys.argv) > 1 and sys.argv[1].lower().endswith(".xlsx")
    if not (here / "config.json").exists() and not xlsx_arg:
        if not setup_config(here):
            return
    cfg = load_config(here)
    print(f"PNP Smart Encoder bersyon {VERSION}")
    self_update(cfg, here)
    if not single_instance(here):
        return
    # Sa likod ginagawa (hindi pinapatagal ang pagbukas ng program kahit mabagal ang PC)
    import threading as _th
    _th.Thread(target=ensure_launcher, args=(here,), daemon=True, name="desktop-launcher").start()
    if not cfg and (here / "config.json").exists() and not xlsx_arg:
        print("[X] May mali sa config.json (tingnan ang mensahe sa itaas). Ayusin ito o burahin para i-setup ulit.")
        return
    # ERP ang default; Excel lang kapag "source": "excel" o may .xlsx na ibinigay
    use_erp = str(cfg.get("source", "erp")).lower() != "excel" and not xlsx_arg
    if len(sys.argv) > 1:
        USE_TK = False  # terminal mode: walang dialog window

    if use_erp:
        missing = [k for k in ("erp_url", "runner_token") if not cfg.get(k)]
        if missing:
            print("Kulang sa config.json:", ", ".join(missing))
            return
        if not cfg.get("pnp_password") or password_problems(str(cfg["pnp_password"])):
            if cfg.get("pnp_password"):
                print("[!] Mali ang \"pnp_password\" sa config.json; ang universal password ng office ang gagamitin.")
            cfg["pnp_password"] = OFFICE_PNP_PASSWORD
        store = ErpStore(cfg["erp_url"], cfg["runner_token"], cfg["pnp_password"],
                         str(cfg.get("branch", "")).upper(), bool(cfg.get("include_errors")),
                         runner_id=resolve_runner_id(cfg, here))
        store.machine_id = machine_id(here)

        def connect_erp():
            # Iisang PC ID lang bawat computer: kapag may ibang computer na online na may parehong ID (hal. kinopya ang
            # config.json), kusang lilipat ang PC na ito sa sariling ID (PC ID + pangalan ng computer).
            if store.heartbeat(""):
                new_id = f"{store.runner_id}-{computer_pc_id()}"[:80]
                if new_id != store.runner_id:
                    print(f"[!] Ang PC ID na {store.runner_id} ay gamit ng ibang computer. Ang PC na ito ay {new_id} na.")
                    store.runner_id = new_id
                    try:
                        import json
                        saved = load_config(here)
                        saved["runner_id"] = new_id
                        (here / "config.json").write_text(json.dumps(saved, indent=2), encoding="utf-8")
                    except Exception:
                        pass
                    store.heartbeat("")
            print(f"PC ID ng computer na ito: {store.runner_id}")
            print("ERP: " + store.check_online())
            store.session_start()  # hindi kusang ie-encode ang mga naiwang naka-approve: Approve ulit sa Encoders Hub
            # NBI (NPC + NBI): tumatakbo sa loob ng program na ito, gamit ang parehong PC ID ng PNP.
            # Pagka-DONE ng PNP, kukunin agad ang NBI at bubuksan ang Google Chrome.
            if cfg.get("run_nbi", True):
                try:
                    import nbi_encoder
                    nbi_encoder.start_in_background(store.runner_id, cfg, here, machine_id=store.machine_id)
                    print(f"NBI: handa na (PC {store.runner_id}); bubukas ang Google Chrome kapag may Encode na NPC + NBI.")
                except Exception as e:
                    print(f"[!] Hindi masimulan ang NBI: {e}")
            # PrimeOne (TPL): kasama na sa run.bat sa BAWAT PC (desisyon ni Ian 2026-12-19). Walang browser
            # hangga't walang Encode sa ERP mula sa PC na ito; "primeone_off": true sa config.json para patayin.
            if not cfg.get("primeone_off"):
                try:
                    import primeone_encoder
                    if primeone_encoder.start_in_background(store.runner_id, cfg, here):
                        print(f"PrimeOne (TPL): handa na (PC {store.runner_id}); bubukas ang Chrome kapag may Encode sa TPL.")
                except Exception as e:
                    print(f"[!] Hindi masimulan ang PrimeOne (TPL): {e}")

        log_dir = here / "logs"
        print(f"Source: ERP ({cfg['erp_url']}) {('branch ' + store.branch) if store.branch else 'lahat ng branch'}")
    else:
        path = Path(sys.argv[1]).expanduser() if len(sys.argv) > 1 else choose_file()
        if not path or not path.exists():
            print("Walang napiling file.")
            return
        store = Workbook(path)
        log_dir = path.parent / "logs"

    # Sa ERP window kukunin ang naka-login (hindi na itatanong sa terminal), kapag bubuksan ang ERP window
    # Ang naka-login sa ERP window ang laging gamit (hindi ang "erp_username" o "encoder_name" sa config.json);
    # ang config ay para lang kapag walang ERP window.
    erp_from_window = bool(use_erp and cfg.get("side_by_side", True) and cfg.get("open_erp_window", True)
                           and cfg.get("erp_url"))
    if use_erp and not erp_from_window:
        erp_user = str(cfg.get("erp_username") or "").strip()
        if not erp_user:
            try:
                erp_user = input("ERP username ng naka-duty sa PC na ito (pareho ng login sa erp.primadz.com): ").strip()
            except (EOFError, KeyboardInterrupt):
                erp_user = ""
        if not erp_user:
            print("[X] Kailangan ang ERP username para ang Encode sa POS mo ay dito tumakbo.")
            return
        store.erp_user = erp_user
        print(f"Naka-link sa ERP account: {erp_user}")
    name = (("ERP" if erp_from_window else "") or cfg.get("encoder_name")
            or (getattr(store, "erp_user", "") if use_erp else "") or ask_name())
    if not name:
        print("Kailangan ang pangalan ng encoder.")
        return
    watch = int(cfg.get("watch_seconds") or 0) if use_erp else 0

    def fetch_queue():
        return [r for r in store.records() if r.status in RESUMABLE]

    hb_name = lambda: getattr(store, "erp_user", "") or ("" if erp_from_window else name)

    def start_erp_side():
        """Mga tanong sa ERP bago makapag-encode (PC ID, online, naiwang applicant, unang claim), at ang NBI, PrimeOne,
        heartbeat at site-watch. Kapag may ERP window, sa likod ito tumatakbo para hindi nito mapatagal ang window."""
        if use_erp:
            connect_erp()
        queue = fetch_queue()
        if erp_from_window and queue:
            # Huwag hawakan ang applicant habang hinihintay ang login sa ERP window: kukunin ulit pagkatapos
            for rec in queue:
                store.release(rec)
            queue = []
        if hasattr(store, "heartbeat"):
            store.heartbeat(hb_name())
            # "Online" kahit abala sa isang applicant o nasa login pa, para hindi magmukhang offline ang PC na ito sa ERP.
            # Kapag tumatakbo na ang run_parallel, siya ang nagpapadala bawat ilang segundo at wala nang idinadagdag dito.
            import threading

            def _keep_alive():
                last_beat = time.time()
                while True:
                    time.sleep(5)
                    if work_hint.age() < 10 or time.time() - last_beat < 10:
                        continue
                    last_beat = time.time()
                    try:
                        store.heartbeat(hb_name(), busy=True)
                    except Exception:
                        pass
            threading.Thread(target=_keep_alive, daemon=True, name="erp-heartbeat").start()
            # Umagang pagsusuri ng mga website (NBI, PNP, PrimeOne, webmail): iuulat sa ERP kapag may nagbago
            try:
                import site_watch
                _erp = str(cfg["erp_url"]).rstrip("/")
                site_watch.start_daily(
                    here, lambda: store.runner_id,
                    lambda rep: http_json("POST", f"{_erp}/api/pnp-runner/site-check", cfg["runner_token"], rep),
                    log=lambda m: print(f"[site-watch] {m}"),
                    enabled=bool(cfg.get("site_watch", True)))
            except Exception as e:
                print(f"[site-watch] hindi nasimulan: {str(e)[:100]}")
        return queue

    queue: list = []
    erp_side = Background(start_erp_side) if erp_from_window else None
    if erp_side is None:
        try:
            queue = start_erp_side()
        except Exception as e:
            print("Hindi makuha ang listahan:", e)
            ask_retry(f"Hindi makuha ang listahan: {e}")
            return
    if not erp_from_window:
        print(f"{len(queue)} applicant ang ipoproseso{' (isa-isa, naka-lock)' if getattr(store, 'claim_supported', False) else ''}.")
    if not erp_from_window and not queue and not watch:
        ask_retry("Walang applicant na naghihintay (Pending / Account Created / Profile Saved).")
        return

    from playwright.sync_api import sync_playwright
    auto = bool(cfg.get("auto_confirm", True))
    if auto:
        print("AUTO mode: walang checkpoint sa browser (naka-approve na sa ERP).")
    global SLOW_MO
    SLOW_MO = int(cfg.get("slow_mo") or 0)
    # Mas mabagal at mas maingat na galaw (default ON). 0 = pinakamabilis.
    pace = int(cfg.get("pace_ms", 300) or 0)
    SLOW_MO = max(SLOW_MO, pace)
    if SLOW_MO:
        print(f"BILIS: {SLOW_MO} ms sa pagitan ng bawat galaw (config: \"pace_ms\")")
    LAYOUT["side_by_side"] = bool(cfg.get("side_by_side", True))
    LAYOUT["start_minimized"] = bool(cfg.get("start_minimized", True))
    global CAPTCHA_ALERT
    CAPTCHA_ALERT = str(cfg.get("captcha_alert", True)).strip().lower() not in ("0", "false", "no", "off")
    if CAPTCHA_ALERT:
        print("CAPTCHA: kapag may CAPTCHA, hihinto at mag-aalerto (tunog + window sa harap); ang encoder ang sasagot.")
    pay_cp = bool(cfg.get("payment_checkpoint", True))
    if pay_cp:
        print("PAYMENT CHECKPOINT: titigil sa pagpili ng payment; ang tao ang magbabayad.")
    prof_cp = bool(cfg.get("profile_checkpoint", True))
    if prof_cp:
        print("PROFILE CHECKPOINT: titigil bago mag-SAVE PROFILE para masuri ng encoder.")
    sched_cp = bool(cfg.get("schedule_checkpoint", True))
    if sched_cp:
        print("SCHEDULE CHECKPOINT: ang encoder ang pipili ng schedule sa calendar.")
    enc = Encoder(store, name, log_dir, auto_confirm=auto, payment_checkpoint=pay_cp,
                  profile_checkpoint=prof_cp, schedule_checkpoint=sched_cp,
                  keep_open_on_error=bool(cfg.get("keep_open_on_error", True)))
    handled: set = set()  # mga na-proseso na sa session na ito (para hindi umikot sa error)
    # Sabay-sabay na encode: isang Chromium window bawat nakapilang applicant (ERP claim mode lang)
    max_par = max(1, int(cfg.get("max_parallel", 3) or 1)) if use_erp else 1
    with sync_playwright() as pw:
        erp_ctx = None
        if erp_from_window:
            hide_terminal(here, cfg)  # bago ang ERP window: hindi nakaharang ang terminal habang kumokonekta sa ERP
        if LAYOUT["side_by_side"] and cfg.get("open_erp_window", True) and cfg.get("erp_url"):
            erp_ctx = open_erp_window(pw, here, cfg["erp_url"])
        erp_watch = ErpWindowWatch(erp_ctx, str(cfg.get("erp_url") or ""))
        if erp_side is not None:
            try:
                erp_side.wait(STOP_EVENT, erp_watch.check)
            except Exception as e:
                print("Hindi makuha ang listahan:", e)
                ask_retry(f"Hindi makuha ang listahan: {e}")
                return
            if STOP_EVENT.is_set():  # binuksan ulit ang Smart Encoder: ang bago na ang tatakbo
                return
            if not watch:
                ask_retry("Walang applicant na naghihintay (Pending / Account Created / Profile Saved).")
                return
        if erp_ctx is not None and getattr(store, "runner_id", ""):
            set_erp_this_pc(erp_ctx, store.runner_id)
        if erp_from_window:
            global ERP_USER_HOOK

            account = erp_link.Account()
            erp_link.start(cfg["erp_url"], account, lambda: store.runner_id, VERSION)

            def _erp_user_hook():
                if erp_ctx is None:
                    return account.current or store.erp_user
                erp_watch.check()
                set_erp_this_pc(erp_ctx, getattr(store, "runner_id", ""))  # pagkatapos ng login/reload ng ERP
                return account.window(erp_login_email(erp_ctx))
            ERP_USER_HOOK = _erp_user_hook
            if erp_ctx is None:
                show_terminal()  # sa terminal ilalagay ang username
                print("[!] Hindi mabuksan ang ERP window.")
                store.erp_user = str(cfg.get("erp_username") or "").strip()
                if not store.erp_user:
                    try:
                        store.erp_user = input("ERP username ng naka-duty sa PC na ito: ").strip()
                    except (EOFError, KeyboardInterrupt):
                        store.erp_user = ""
                if store.erp_user:
                    print(f"Naka-link sa ERP account: {store.erp_user}")
            else:
                if not erp_login_email(erp_ctx):
                    print("Mag-login sa ERP (window sa kaliwa o sa karaniwang Chrome). Ang naka-login doon ang gagamitin dito.")
                while not store.erp_user:
                    if STOP_EVENT.is_set():  # binuksan ulit habang naghihintay ng login: magsara agad
                        return
                    store.erp_user = _erp_user_hook()
                    if not store.erp_user:
                        try:
                            erp_ctx.pages[0].wait_for_timeout(1500)
                        except Exception:
                            time.sleep(1.5)
                print(f"Naka-link sa ERP account: {store.erp_user} (pareho ng naka-login sa ERP)")
        # ERP lang ang bukas sa simula; ang window ng PNP ay bubukas lang kapag may Encode (isa bawat applicant)
        if getattr(store, "claim_supported", False):
            if max_par > 1:
                print(f"SABAY-SABAY: hanggang {max_par} window (config: \"max_parallel\"). "
                      "Ang STOP o error sa isang window ay para sa client na iyon lang; tuloy ang iba.")

            def make_enc():
                # pangalan ng encoder = ang naka-login sa ERP ngayon (sumusunod kapag nagpalit)
                return Encoder(store, getattr(store, "erp_user", "") or name, log_dir, auto_confirm=auto, payment_checkpoint=pay_cp,
                               profile_checkpoint=prof_cp, schedule_checkpoint=sched_cp,
                               keep_open_on_error=bool(cfg.get("keep_open_on_error", True)))

            hide_terminal(here, cfg)
            try:
                bg_slots = background_slots_from(cfg)
                if bg_slots:
                    print(f"QR AUTO-ENCODE: hanggang {bg_slots} sabay na naka-minimize na window para sa mga customer mula sa QR form "
                          "(hihinto bago ang SAVE PROFILE at sa schedule; ON/OFF sa ERP > Encoders Hub > QR Customers). "
                          "Config: \"background_parallel\" (0 = off).")
                run_parallel(store, queue, handled, max_par, watch, make_enc, name, background_slots=bg_slots)
            finally:
                if not RUN_STATE["takeover"]:
                    show_terminal(stop=True)  # ipakita ulit ang terminal bago matapos
            print("Tapos. Na-update ang ERP.")
            return
        browser = launch_browser(pw)
        if browser is None:
            ask_retry("Hindi mabuksan ang browser. I-install ang Google Chrome "
                      "(https://www.google.com/chrome/) o patakbuhin ulit ang install.")
            return
        _tell_nbi_pnp_open(1)  # bukas ang NPC Chromium habang tumatakbo ito (side by side sa NBI)
        try:
            claim_mode = bool(getattr(store, "claim_supported", False))
            while True:
                did_work = False
                for rec in queue:
                    key = handled_key(rec)
                    if key in handled:
                        if hasattr(store, "release"):
                            store.release(rec)
                        continue
                    handled.add(key)
                    enc.process(browser, rec)
                    did_work = True
                claim_mode = bool(getattr(store, "claim_supported", False))
                if not (claim_mode and did_work):
                    if not watch:
                        break
                    if not getattr(enc, "_waiting_msg", False):
                        print(f"Naghihintay ng applicant mula sa POS (bawat {watch}s). Ctrl+C para huminto.")
                        enc._waiting_msg = True
                    if hasattr(store, "heartbeat"):
                        store.heartbeat(hb_name())
                    time.sleep(watch)
                else:
                    enc._waiting_msg = False
                try:
                    queue = fetch_queue()
                except Exception as e:
                    print("Hindi makuha ang listahan (susubukan ulit):", e)
                    queue = []
        except (StopAll, KeyboardInterrupt) as e:
            print("Itinigil:", e)
        finally:
            _tell_nbi_pnp_open(0)
            browser.close()
    print("Tapos." + (" Na-update ang ERP." if use_erp else " Tingnan ang Excel at ang logs folder."))


if __name__ == "__main__":
    try:
        main()
    finally:
        if not RUN_STATE["takeover"]:
            show_terminal(stop=True)  # kahit saan natapos: makita ang mensahe at ang "pause" ng run.bat
    if RUN_STATE["takeover"]:  # pinalitan ng bagong bukas: isara ang terminal na ito (walang "pause")
        try:
            import tray
            tray.close_console()
        except Exception:
            pass

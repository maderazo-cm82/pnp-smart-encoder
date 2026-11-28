"""End-to-end test of pnp_encoder against a mock of pnpclearance.ph (same selectors).
The 'encoder' is simulated by timers in the mock pages that click through after the app fills."""
import json, shutil, sys, time
from datetime import date, datetime, timedelta
from pathlib import Path

sys.path.insert(0, str(__import__("pathlib").Path(__file__).resolve().parents[1]))
import pnp_encoder as pe
from openpyxl import load_workbook

CAPTURE = {}
TODAY = datetime.now(pe.PH_TZ).date()

def opts(vals):
    return "".join(f'<option value="{v}">{t}</option>' for v, t in vals)

CAPJS = """
<script>
function cap(step, next, delay){
  setTimeout(()=>{
    const d={};
    document.querySelectorAll('input,select').forEach(e=>{const k=e.name||e.id; if(!k) return;
      d[k]= e.type==='checkbox'? e.checked : (e.tagName==='SELECT'? (e.selectedOptions[0]||{}).text : e.value);});
    if (window.extra) Object.assign(d, window.extra());
    fetch('/capture?step='+step,{method:'POST',body:JSON.stringify(d)}).then(()=>{location.href=next;});
  }, delay||2500);
}
</script>"""

TERMS_JS = r"""<script>
let st=0; function openTerms(){ modal.style.display='block'; }
function go(d){ const cur=document.querySelector('section[data-s="'+st+'"]');
  if([...cur.querySelectorAll('input')].some(i=>!i.checked)) return;
  cur.style.display='none'; st+=d; document.querySelector('section[data-s="'+st+'"]').style.display='';
  if(st===3){ mnext.style.display='none'; mfin.style.display=''; } }
function fin(){ if([...document.querySelectorAll('[name="term_con[]"]')].every(i=>i.checked)){ modal.style.display='none'; agree.checked=true; } }
const iv=setInterval(()=>{ if(agree.checked){ clearInterval(iv); cap('register','/signin?ok=1',800);} },300);
"""

REGISTER = f"""<html><body>{CAPJS}
<input name=email><input name=password type=password><input name=confirm_password type=password>
<input name=firstname><input name=middlename><input name=surname>
<select name=qualifier><option value="">Choose a qualifier</option>{opts([('JR','JR'),('SR','SR'),('III','III')])}</select>
<select name=gender><option value="">Select gender</option>{opts([('1','Male'),('2','Female')])}</select>
<input name=birthday placeholder="Birth Date">
<input type=checkbox name=agree id=agree onclick="event.preventDefault(); openTerms()">
<div id=modal style="display:none">
 <section data-s=0><input type=checkbox name="term_con[]"><input type=checkbox name="term_con[]"></section>
 <section data-s=1 style="display:none"><input type=checkbox name="term_con[]"></section>
 <section data-s=2 style="display:none"><input type=checkbox name="term_con[]"><input type=checkbox name="term_con[]"></section>
 <section data-s=3 style="display:none"><input type=checkbox name="term_con[]"><input type=checkbox name="term_con[]"><input type=checkbox name="term_con[]"></section>
 <a href="#next" id=mnext onclick="go(1);return false">Next</a><a href="#finish" id=mfin style="display:none" onclick="fin();return false">Agree</a>
</div>
""" + TERMS_JS + """</script></body></html>"""

SIGNIN = """<html><body><input type=email placeholder=Email><input type=password>
<button onclick="location.href='/profile'">Sign in</button>
<div id=pop><button onclick="this.parentNode.remove()">Remind Me Later</button></div></body></html>"""

PROFILE_SUMMARY = """<html><body>Profile summary<div><button onclick="this.remove()">Remind Me Later</button></div></body></html>"""

PROFILE = f"""<html><body>{CAPJS}
<select id=qualifier name=qualifier><option value="">-</option>{opts([('JR','JR')])}</select>
<select id=gender name=gender><option value="">-</option>{opts([('1','Male'),('2','Female')])}</select>
<select id=civilstatus name=civilstatus><option value="">-</option>{opts([('1','Single'),('2','Married')])}</select>
<input id=brn name=brn>
<input type=checkbox id=pwd name=pwd onchange="pwdnum.disabled=!this.checked;pwd_category.disabled=!this.checked">
<input id=pwdnum name=pwdnum disabled>
<select id=pwd_category name=pwd_category disabled><option value="">-</option>{opts([('9','Physical Disablity'),('6','Visual Disability;')])}</select>
<input type=checkbox id=ftjs onclick="event.preventDefault(); ftm.style.display='block'">
<div id=ftm style="display:none"><button id=ftjs_no type=button onclick="ftm.style.display='none'">NO</button><button id=ftjs_yes type=button onclick="ftjs.checked=true;ftm.style.display='none'">YES</button></div>
<select id=nationality name=nationality><option value="">-</option>{opts([('1','FILIPINO'),('2','JAPANESE')])}</select>
<select id=birthplace name=birthplace><option value="">-</option>{opts([('0','OTHER COUNTRY'),('1','SAN PABLO CITY, LAGUNA')])}</select>
<input id=birthplaceother name=birthplaceother disabled>
<input id=houseno name=houseno>
<select id=province name=province><option value="">-</option>{opts([('139000000','MAGUINDANAO'),('173800000','MAGUINDANAO'),('043400000','LAGUNA')])}</select>
<select id=city name=city><option value="">Choose City</option></select>
<select id=barangay name=barangay><option value="">Choose Barangay</option></select>
<input id=cellphone name=cellphone><input id=telephone name=telephone>
<input id=height name=height><input id=weight name=weight>
<select id=complexion name=complexion><option value="">-</option>{opts([('1','Light'),('2','Fair')])}</select>
<input id=identifyingmarks name=identifyingmarks>
<select id=bloodtype name=bloodtype><option value="">-</option>{opts([('7','O+'),('9','Unknown')])}</select>
<select id=religion name=religion><option value="">-</option>{opts([('19','Roman Catholic')])}</select>
<select id=educationlevel name=educationlevel><option value="">-</option>{opts([('7','Senior High School Graduate'),('9','College Graduate')])}</select>
<select id=occupation name=occupation><option value="">-</option>{opts([('72','Others'),('87','Service Crew')])}</select>
<input id=fathergivenname name=fathergivenname><input id=fathermiddlename name=fathermiddlename><input id=fathersurname name=fathersurname>
<select id=fatherqualifier name=fatherqualifier><option value="">-</option></select>
<select id=fatherbirthplace name=fatherbirthplace><option value="">-</option>{opts([('1','SAN PABLO CITY, LAGUNA')])}</select>
<input id=mothergivenname name=mothergivenname><input id=mothermiddlename name=mothermiddlename><input id=mothersurname name=mothersurname>
<select id=motherqualifier name=motherqualifier><option value="">-</option></select>
<select id=motherbirthplace name=motherbirthplace><option value="">-</option></select>
<input id=spousegivenname name=spousegivenname><input id=spousemiddlename name=spousemiddlename><input id=spousesurname name=spousesurname>
<select id=spousequalifier name=spousequalifier><option value="">-</option></select>
<script>
const CITIES={{'173800000':[['1','DATU PIANG']],'139000000':[['2','COTABATO CITY']],'043400000':[['3','SAN PABLO CITY'],['4','CABUYAO CITY']]}};
const BRGY={{'3':[['31','Atisan'],['32','Barangay IV-A (Pob.)']],'1':[['11','Poblacion']],'2':[],'4':[]}};
province.addEventListener('change',()=>{{city.innerHTML='<option value="">Choose City</option>';barangay.innerHTML='<option value="">Choose Barangay</option>';
  setTimeout(()=>{{(CITIES[province.value]||[]).forEach(([v,t])=>city.add(new Option(t,v)));}},400);}});
city.addEventListener('change',()=>{{barangay.innerHTML='<option value="">Choose Barangay</option>';
  setTimeout(()=>{{(BRGY[city.value]||[]).forEach(([v,t])=>barangay.add(new Option(t,v)));}},400);}});
birthplace.addEventListener('change',()=>{{birthplaceother.disabled = birthplace.value!=='0';}});
window.extra=()=>({{ftjs:ftjs.checked, province_value:province.value}});
// simulated encoder presses Save Profile once barangay is chosen
const iv=setInterval(()=>{{ if(barangay.value && document.getElementById('pnp-enc-panel')) {{ clearInterval(iv); cap('profile','/profile',1500); }} }},300);
</script></body></html>"""

def appointment_html():
    d0 = TODAY
    days = [d0 + timedelta(days=i) for i in range(0, 6)]
    cells = ""
    for i, d in enumerate(days):
        if d.weekday() >= 5:
            cells += f'<td data-date="{d.isoformat()}"></td>'
            continue
        am_slots = 0 if i == 1 else 70
        cells += (f'<td data-date="{d.isoformat()}">'
                  f'<a class="fc-event" style="background:rgb(55,136,216)" onclick="pick(this,\'{d.isoformat()}\')">AM<div><small>{am_slots} slots</small></div></a>'
                  f'<a class="fc-event" style="background:rgb(55,136,216)" onclick="pick(this,\'{d.isoformat()}\')">PM<div><small>60 slots</small></div></a></td>')
    return f"""<html><body>{CAPJS}
<select id=purpose name=purpose><option value="">Select</option>{opts([('0','General'),('1','LTOPF Application')])}</select>
<select id=pstation name=pstation><option value="">Select</option>{opts([('043404000','Cabuyao PS, LAGUNA PPO'),('043424000','San Pablo City PS, LAGUNA PPO')])}</select>
<div class=calendarapp-content><table><tr>{cells}</tr></table><button class=fc-next-button>next</button></div>
<div id=dateschedule></div><a href="#next" onclick="steps++">Next</a>
<script>
let steps=0, chosen='';
function pick(el,d){{document.querySelectorAll('.fc-event').forEach(e=>e.style.background='rgb(55, 136, 216)');el.style.background='#ff0000';
 const dt=new Date(d+'T00:00:00'); const s=dt.toLocaleDateString('en-US',{{year:'numeric',month:'short',day:'2-digit'}});
 chosen=s+' '+(el.innerText.startsWith('AM')?'8:00 AM to 12:00 PM':'1:00 PM to 5:00 PM');
 document.getElementById('dateschedule').innerText='Schedule of Appointment : '+chosen;}}
window.extra=()=>({{chosen, steps}});
const iv=setInterval(()=>{{ if(steps>=2 && document.getElementById('pnp-enc-panel')) {{ clearInterval(iv); cap('appointment','/viewTransaction',1500); }} }},300);
</script></body></html>"""

def view_tx_html():
    s = CAPTURE.get("appointment", {}).get("chosen", "")
    date_part = s[:12]
    time_part = s[13:]
    return f"""<html><body>Transaction History
Transaction #1
 PENDING
Reference #
:
20261126TESTREF01
Payment Channel
:
LandBank of the Phils.
Amount To Pay
:
₱ 120.00
Appointment Date
:
{date_part} / {time_part}
Police Station
:
San Pablo City PS - LAGUNA PPO
<div class=swal2-popup><button class="swal2-confirm" onclick="this.parentNode.remove()">OK</button></div>
</body></html>"""

def handler(route, request):
    url = request.url
    path = url.split("pnpclearance.ph", 1)[1].split("?")[0]
    if path.startswith("/capture"):
        step = url.split("step=")[1]
        CAPTURE[step] = json.loads(request.post_data or "{}")
        return route.fulfill(status=200, body="ok")
    pages = {"/register": REGISTER, "/signin": SIGNIN, "/profile": PROFILE_SUMMARY,
             "/view/Applicant": PROFILE, "/appointment": appointment_html(), "/viewTransaction": view_tx_html()}
    body = pages.get(path)
    if body is None:
        return route.fulfill(status=404, body="nf")
    route.fulfill(status=200, body=body, content_type="text/html; charset=utf-8")


class RoutedBrowser:
    def __init__(self, b): self.b = b
    def new_context(self, **kw):
        ctx = self.b.new_context(**kw)
        ctx.route("https://pnpclearance.ph/**", handler)
        return ctx


def main():
    src = Path(__file__).resolve().parents[1] / "PNP_Clearance_Encoding_Template.xlsx"
    tmp = Path("/tmp/flowtest"); shutil.rmtree(tmp, ignore_errors=True); tmp.mkdir()
    xl = tmp / "test.xlsx"; shutil.copy(src, xl)
    wb = load_workbook(xl); ws = wb["Encode"]
    h = {c.value: c.column for c in ws[1]}
    good = {"Status": "Pending", "Email": "delacruz.jm95@primadz.com", "Password": "Sample#Pass2026",
            "Given Name": "juan", "Middle Name": "mercado", "Surname": "dela cruz", "Qualifier": "JR",
            "Sex": "Male", "Civil Status": "Single", "Birth Date": date(1995, 5, 14), "PWD ID Number": "PWD-12345",
            "PWD Category": "Physical Disablity", "First Time Job Seeker": "YES", "Nationality": "FILIPINO",
            "Birth Place": "SAN PABLO CITY, LAGUNA", "House No/Building/Street": "98 SCHETELIG AVE",
            "Province": "LAGUNA", "City/Municipality": "SAN PABLO CITY", "Barangay": "Barangay IV-A (Pob.)",
            "Mobile Number": "09171234567", "Blood Type": "O+", "Religion": "Roman Catholic",
            "Occupation": "Welder", "Father's Given Name": "pedro", "Father's Birth Place": "SAN PABLO CITY, LAGUNA",
            "Purpose": "General", "Police Station": "San Pablo City PS, LAGUNA PPO"}
    bad = dict(good, **{"Email": "bad.x01@primadz.com", "Mobile Number": "0917", "PWD Category": None,
                        "Password": "short"})
    for r, rec in ((3, good), (4, bad)):
        for k, v in rec.items():
            ws.cell(row=r, column=h[k], value=v)
    wb.save(xl)

    from playwright.sync_api import sync_playwright
    book = pe.Workbook(xl)
    enc = pe.Encoder(book, "TEST ENCODER", tmp / "logs")
    # auto-press TULOY on the final panel
    orig_wait = enc.wait_for
    def wait_for(page, done, key, title, html, buttons, poll=0.3):
        if key.startswith(("done", "err")):
            if key.startswith("err"):
                print("ERROR PANEL:", html[:300])
            return "next"
        return orig_wait(page, done, key, title, html, buttons, poll)
    enc.wait_for = wait_for
    with sync_playwright() as p:
        b = p.chromium.launch()
        rb = RoutedBrowser(b)
        for rec in [r for r in book.records() if r.status in pe.RESUMABLE]:
            enc.process(rb, rec)
        b.close()

    print("CAPTURE register:", {k: v for k, v in CAPTURE.get("register", {}).items() if k != "password"})
    pr = CAPTURE.get("profile", {})
    print("CAPTURE profile:", {k: pr.get(k) for k in ["civilstatus", "pwd", "pwdnum", "pwd_category", "ftjs", "nationality",
                                                       "birthplace", "province", "province_value", "city", "barangay",
                                                       "height", "weight", "complexion", "educationlevel", "occupation",
                                                       "fathergivenname", "fatherbirthplace", "cellphone"]})
    print("CAPTURE appointment:", CAPTURE.get("appointment"))
    wb2 = load_workbook(xl, data_only=False); ws2 = wb2["Encode"]
    for r in (3, 4):
        print(r, {k: ws2.cell(row=r, column=h[k]).value for k in
                  ["Status", "Appointment Date", "Reference #", "Amount To Pay", "Payment Status", "Encoder", "Remarks / Error"]})
    print("validations kept:", len(ws2.data_validations.dataValidation))
    print(open(next((tmp / "logs").glob("*.csv"))).read())


if __name__ == "__main__":
    main()

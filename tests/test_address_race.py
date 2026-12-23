"""Mabagal ang listahan ng site (gaya ng /showCity at /showBarangay): nabubura ang napiling barangay kapag dumating
nang huli ang listahan. Dapat tama pa rin ang Province/City/Barangay, para sa bago at sa may laman nang profile."""
import json, sys, tempfile, time
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import pnp_encoder as pe
from playwright.sync_api import sync_playwright

CITY = {"1": [["10", "SAN PABLO CITY"], ["11", "CALAMBA CITY"]], "2": [["20", "LIPA CITY"]]}
BRGY = {"10": [["100", "San Jose"], ["101", "Atisan"]], "11": [["110", "San Jose"], ["111", "Real"]], "20": [["200", "San Jose"]]}
# start: laman ng lumang account; ang listahan ay kinukuha sa server nang may delay at pinapalitan ang buong dropdown
HTML = """<html><body>
<select id=province><option value="">-</option><option value=1>LAGUNA</option><option value=2>BATANGAS</option></select>
<select id=city><option value="">Choose City</option></select>
<select id=barangay><option value="">Choose Barangay</option></select>
<script>
const load = async (sel, url, first, then) => { const r = await (await fetch(url)).json();
  sel.innerHTML = '<option value="">' + first + '</option>'; r.forEach(([v,t]) => sel.add(new Option(t, v))); then && then(); };
const START = __START__;
province.onchange = () => load(city, '/showCity?c=' + province.value, 'Choose City');
city.onchange = () => load(barangay, '/showBarangay?c=' + city.value, 'Choose Barangay');
if (START) { province.value = START[0];
  load(city, '/showCity?c=' + START[0], 'Choose City', () => { city.value = START[1];
    load(barangay, '/showBarangay?c=' + START[1], 'Choose Barangay', () => { barangay.value = START[2]; }); }); }
</script></body></html>"""


class Book:
    pass


def run(b, start, want, delay):
    page = b.new_page()

    def route(r):
        u = r.request.url
        if "/show" in u:
            time.sleep(delay)
            r.fulfill(content_type="application/json", body=json.dumps((CITY if "City" in u else BRGY).get(u.split("c=")[1], [])))
        else:
            r.fulfill(content_type="text/html", body=HTML.replace("__START__", json.dumps(start)))
    page.route("**/*", route)
    page.goto("http://site.test/view/Applicant", wait_until="domcontentloaded")
    enc = pe.Encoder(Book(), "T", Path(tempfile.mkdtemp()), auto_confirm=True)
    rec = pe.Record(1, {"Province": want[0], "City/Municipality": want[1], "Barangay": want[2]})
    err = ""
    try:
        enc.fill_address(page, rec)
    except ValueError as e:
        err = str(e)
    page.wait_for_timeout(int(delay * 2000) + 500)  # may dumating pa bang listahan na magbubura?
    got = tuple(page.evaluate(enc.READ_FIELD_JS, s) for s in ("#province", "#city", "#barangay"))
    page.close()
    return got, err


with sync_playwright() as p:
    b = p.chromium.launch()
    for delay in (0.05, 1.2):
        for name, start in (("bago", None), ("pareho ang address", ["1", "10", "100"]), ("ibang city, parehong barangay", ["1", "11", "110"]),
                            ("ibang probinsya", ["2", "20", "200"])):
            want = ("LAGUNA", "SAN PABLO CITY", "San Jose")
            got, err = run(b, start, want, delay)
            assert got == want and not err, (name, delay, got, err)
            print("PASS", name, delay)
    got, err = run(b, None, ("LAGUNA", "SAN PABLO CITY", "Wala Ito"), 0.05)
    assert "hindi lumabas" in err, err
    print("PASS walang ganitong barangay: ang encoder ang pipili")
    b.close()
print("PASS test_address_race")

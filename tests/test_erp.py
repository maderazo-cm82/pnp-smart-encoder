"""ERP-mode test: fake ERP API (queue/result) + mock pnpclearance.ph."""
import json, sys, threading
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

sys.path.insert(0, str(__import__("pathlib").Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(__import__("pathlib").Path(__file__).resolve().parent))
import pnp_encoder as pe
import test_flow as tf

TOKEN = "x" * 32
RESULTS = []
TIMINGS = []
ITEM = {
    "id": "tx-1", "date": "2026-11-26", "branchId": "SAN_PABLO", "customerEmail": "santos.mr90@primadz.com",
    "pnpProfile": {
        "firstName": "MARIA", "middleName": "REYES", "lastName": "SANTOS", "sex": "Female", "civilStatus": "Married",
        "birthDate": "03/02/1990", "pwdIdNumber": "", "firstTimeJobSeeker": False, "nationality": "FILIPINO",
        "birthPlace": "SAN PABLO CITY, LAGUNA", "houseNo": "12 RIZAL ST", "province": "LAGUNA", "city": "SAN PABLO CITY",
        "barangay": "Atisan", "mobileNumber": "09181234567", "heightCm": "160", "weightKg": "55",
        "complexion": "Fair", "bloodType": "O+", "religion": "Roman Catholic",
        "educationalAttainment": "College Graduate", "occupation": "Others", "spouseGivenName": "JOSE",
        "purpose": "General", "policeStation": "San Pablo City PS, LAGUNA PPO", "complete": True},
    "pnpResult": {"stage": "PENDING"},
}


class H(BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def _send(self, code, obj):
        b = json.dumps(obj).encode()
        self.send_response(code); self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(b))); self.end_headers(); self.wfile.write(b)

    def do_GET(self):
        if self.headers.get("X-PNP-Runner-Token") != TOKEN:
            return self._send(401, {"error": "Invalid PNP runner token."})
        if self.path.split("?")[0].endswith("/options"):
            return self._send(200, {"success": True, "lists": {"civilstatus": ["Single", "Married"]},
                                    "address": {"LAGUNA": {"SAN PABLO CITY": ["Atisan", "San Roque"], "CABUYAO": ["Banay-banay"]},
                                                "BATANGAS": {"LIPA": ["Sabang"]}}})
        self._send(200, {"success": True, "items": [ITEM]})

    def do_POST(self):
        body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        if self.path.split("?")[0].endswith("/timing"):
            TIMINGS.append(body)  # oras ng bawat hakbang: hindi resulta ng encode
        else:
            RESULTS.append(body)
        self._send(200, {"success": True})


def main():
    srv = HTTPServer(("127.0.0.1", 0), H)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    base = f"http://127.0.0.1:{srv.server_port}"
    # bad token
    try:
        pe.ErpStore(base, "wrong", "Testpass1234!").records()
    except Exception as e:
        print("bad token ->", e)
    store = pe.ErpStore(base, TOKEN, "Testpass1234!")
    store.claim_supported = False
    recs = store.records()
    print("validate:", pe.validate(recs[0]))
    enc = pe.Encoder(store, "ERP TESTER", Path("/tmp/flowtest/logs_erp"))
    orig = enc.wait_for
    enc.wait_for = lambda page, done, key, *a, **k: "next" if key.startswith(("done", "err")) else orig(page, done, key, *a, **k)
    from playwright.sync_api import sync_playwright
    with sync_playwright() as p:
        b = p.chromium.launch()
        enc.process(tf.RoutedBrowser(b), recs[0])
        b.close()
    for r in RESULTS:
        print("POST", r)
    pr = tf.CAPTURE.get("profile", {})
    print("profile civil/spouse/barangay:", pr.get("civilstatus"), pr.get("spousegivenname"), pr.get("barangay"))
    print("register name/bday:", tf.CAPTURE.get("register", {}).get("firstname"), tf.CAPTURE.get("register", {}).get("birthday"))
    srv.shutdown()


if __name__ == "__main__":
    main()

"""PrimeOne module: ERP item -> PrimeOne fields, at paghahanap ng AUTH CODE (walang browser)."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import primeone_encoder as po

ITEM = {
    "id": "tpl-1", "customerName": "Ashley Mercado", "contactNumber": "N/A",
    "primeOne": {
        "transactionType": "RENEWAL", "authenticationType": "MANUAL", "vehicleOrTrailer": "VEHICLE",
        "vehicleType": "Motorcycles/Tricycles Trailers", "ltoMvType": "TC", "ltoBranch": "0472 - San Pablo DO",
        "plateNo": "o712a3", "mvFileNo": "040125-1234567", "engineNo": "rf156", "chassisNo": "rfc123",
        "make": "YAMAHA", "model": "MIO", "yearModel": "2010", "bodyType": "MTC/MC", "color": "BLACK",
        "unladenWeightKg": "100", "authorizedCapacity": "2", "address": "San Pablo City",
        "inceptionDate": "2026-11-29", "cocNo": "19764015", "policyNo": "", "orNo": "", "email": "", "tin": "",
    },
}


def test_renewal_fields():
    f = {label: (kind, val) for label, kind, val in po.plan_fields(ITEM)}
    assert f["Plate #"] == ("search", "O712A3")
    assert f["MV File #"] == ("search", "040125-1234567")
    assert f["LTO Branch"] == ("select", "0472")
    assert f["Assured Name"][1] == "ASHLEY MERCADO"
    assert f["Authentication Type"][1] == "Manual"
    assert "Contact" not in f, "N/A is not typed"
    assert "Policy #" not in f, "empty fields are skipped"
    assert "Coverage" not in f


def test_new_registration_has_coverage_not_plate():
    item = {**ITEM, "primeOne": {**ITEM["primeOne"], "transactionType": "NEW", "coverageYears": 3}}
    f = {label: val for label, _, val in po.plan_fields(item)}
    assert "Plate #" not in f and "MV File #" not in f
    assert f["Coverage"] == "3 Years"


def test_find_issuance_row_and_dates():
    rows = [{"coc": "19765012", "authCode": "A"}, {"coc": "1976-4015", "authCode": "7B58"}]
    assert po.find_issuance_row(rows, "19764015")["authCode"] == "7B58"
    assert po.find_issuance_row(rows, "1") is None
    assert po.ymd_to_mdy("2026-11-29") == "11/29/2026"
    assert po.branch_code("Cabuyao DO") == "Cabuyao DO"


def test_error_notice_604():
    texts = ["Version: f836039",
             "Issuance ID: 67100906 | COC NO.: 06019755121 - [Error : 604-The MV File No. does not exist.]",
             'Issuance ID: 62413067 | COC NO.: 06020101755 - [Error : 603-Vehicle classification does not match with LTMS classification "Utility Vehicle".]']
    n = po.notice_for_coc(texts, "06019755121")
    assert n == {"issuanceId": "67100906", "coc": "06019755121", "code": "604", "message": "The MV File No. does not exist."}
    assert "MV File" in po.notice_remarks(n) and "604" in po.notice_remarks(n)
    assert po.notice_for_coc(texts, "06020101755")["code"] == "603"
    assert po.notice_for_coc(texts, "999") is None


def test_no_saved_credentials(tmp_path=None):
    import tempfile, json
    here = Path(tempfile.mkdtemp())
    cfg = {"erp_url": "https://erp.example", "runner_token": "x" * 30, "runner_id": "PC1",
           "primeone_username": "old", "primeone_password": "secret"}
    out = po.setup_primeone(here, dict(cfg))
    assert "primeone_username" not in out and "primeone_password" not in out
    saved = json.loads((here / "config.json").read_text(encoding="utf-8"))
    assert "primeone_password" not in saved, "the old saved password is removed from config.json"
    src = (Path(__file__).resolve().parents[1] / "primeone_encoder.py").read_text(encoding="utf-8")
    assert "#login-username" not in src and "#password" not in src, "the program never types the login"


def test_panel_never_submits():
    src = (Path(__file__).resolve().parents[1] / "primeone_encoder.py").read_text(encoding="utf-8")
    assert 'name="Submit"' not in src and "'Submit'" not in src, "the program must never click Submit"


if __name__ == "__main__":
    for name, fn in list(globals().items()):
        if name.startswith("test_"):
            fn()
            print("ok", name)

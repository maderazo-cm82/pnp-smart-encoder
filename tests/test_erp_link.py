"""Isang login: ang ERP sa karaniwang Chrome ang nagsasabi kung sino ang naka-login, at sinasagot ito ng PC ID."""
import http.client, json, sys, time
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import erp_link

ERP = "https://erp.primadz.com"
acc = erp_link.Account()
srv = erp_link.start(ERP + "/dashboard", acc, lambda: "MELISA-PC", "1", port=0)
port = srv.server_address[1]


def call(user="", origin=ERP, host=None, method="POST", body=None):
    c = http.client.HTTPConnection("127.0.0.1", port, timeout=5)
    h = {"Host": host or f"127.0.0.1:{port}"}
    if origin:
        h["Origin"] = origin
    c.request(method, "/this-pc", body if body is not None else json.dumps({"user": user}), h)
    r = c.getresponse(); data = r.read(); c.close()
    return r.status, r.getheader("Access-Control-Allow-Origin"), (json.loads(data) if data else None)


st, cors, d = call("melisa@primadz.com")
assert (st, cors, d["runnerId"], acc.current) == (200, ERP, "MELISA-PC", "melisa@primadz.com")
print("PASS naka-login sa Chrome = account ng Smart Encoder")
for kw in (dict(origin="https://evil.test"), dict(origin=None), dict(host="evil.test"), dict(host=f"evil.test:{port}")):
    st, cors, d = call("hacker@evil.test", **kw)
    assert st == 403 and cors is None and d is None, kw
assert call(body="x" * 5000)[0] == 400 and call(body="[1]")[0] == 400 and call("<b>@x.com")[0] == 400
assert acc.current == "melisa@primadz.com" and call(method="OPTIONS")[0] == 204
print("PASS ang ERP lang ang sinasagot")

a = erp_link.Account()
assert a.window("anna@x") == "anna@x"
assert a.browser("melisa@x") == "melisa@x" and a.window("anna@x") == "melisa@x", "hindi binabawi ng nakabukas lang na window"
assert a.browser("") == "anna@x", "nag-logout sa Chrome: ang nasa ERP window"
assert a.window("") == "anna@x" and a.window("") == "anna@x", "reload lang"
assert a.window("") == "", "nag-logout"
assert a.browser("") == "" and a.window("karen@x") == "karen@x"
print("PASS palit ng staff at logout")

erp_link.RETRY_EVERY = 0.2
new = erp_link.Account()
assert erp_link.start(ERP, new, lambda: "NEW", port=port) is None, "hawak pa ng lumang program"
srv.shutdown(); srv.server_close(); time.sleep(0.8)
assert call("karen@primadz.com")[2]["runnerId"] == "NEW" and new.current == "karen@primadz.com"
print("PASS pag-restart: kukunin ang port kapag binitawan ng luma")
print("PASS test_erp_link")

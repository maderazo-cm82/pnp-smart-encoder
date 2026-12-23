"""Ang ERP account sa terminal ay ang naka-login sa ERP window (hindi na itinatanong)."""
import sys, time, http.server, socketserver, threading, tempfile
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import pnp_encoder as pe
from playwright.sync_api import sync_playwright

root = Path(tempfile.mkdtemp()); (root / "index.html").write_text("<p>ERP</p>")


class H(http.server.SimpleHTTPRequestHandler):
    def __init__(self, *a, **k): super().__init__(*a, directory=str(root), **k)
    def log_message(self, *a): pass


srv = socketserver.ThreadingTCPServer(("127.0.0.1", 0), H); srv.daemon_threads = True
threading.Thread(target=srv.serve_forever, daemon=True).start()
url = f"http://127.0.0.1:{srv.server_address[1]}/"
with sync_playwright() as pw:
    b = pw.chromium.launch(); ctx = b.new_context(); pg = ctx.new_page(); pg.goto(url)
    assert pe.erp_login_email(ctx) == "", "walang naka-login"
    pg.evaluate("() => localStorage.setItem('primadz_auth_session_v1', JSON.stringify({employeeId: 'e1', email: 'olvis.m95@primadz.com', expiresAt: Date.now() + 3600e3}))")
    assert pe.erp_login_email(ctx) == "olvis.m95@primadz.com"

    class S: erp_user = "olvis.m95@primadz.com"
    st = S()
    account = pe.erp_link.Account()
    pe.ERP_USER_HOOK = lambda: account.window(pe.erp_login_email(ctx))
    pg.evaluate("() => localStorage.setItem('primadz_auth_session_v1', JSON.stringify({employeeId: 'e2', email: 'ramos.j95@primadz.com', expiresAt: Date.now() + 3600e3}))")
    pe.refresh_erp_user(st)
    assert st.erp_user == "ramos.j95@primadz.com", "nagpalit ng naka-login sa ERP: sumusunod"
    pg.evaluate("() => localStorage.setItem('primadz_auth_session_v1', JSON.stringify({employeeId: 'e2', email: 'x@primadz.com', expiresAt: Date.now() - 1000}))")
    assert pe.erp_login_email(ctx) == "", "expired na session: hindi gagamitin"
    pe.refresh_erp_user(st)
    pe.refresh_erp_user(st)
    assert st.erp_user == "ramos.j95@primadz.com", "saglit na blangko (reload): hindi binubura ang dati"
    pe.refresh_erp_user(st)
    assert st.erp_user == "", "nag-logout: hindi na naka-link sa PC na ito (Ian, 2026-12-23)"
    b.close()
srv.shutdown()
print("PASS test_erp_login")

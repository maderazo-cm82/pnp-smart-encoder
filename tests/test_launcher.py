"""Smart Encoder sa Desktop (Mac .app na may icon) at isang PrimeOne window lang."""
import os, sys, tempfile, time
from pathlib import Path
from unittest import mock
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import pnp_encoder as pe
import primeone_encoder as po

ROOT = Path(__file__).resolve().parents[1]


def test_mac_app_bundle():
    home = Path(tempfile.mkdtemp()); (home / "Desktop").mkdir()
    with mock.patch.object(pe.sys, "platform", "darwin"), mock.patch.object(pe.Path, "home", return_value=home), \
         mock.patch("subprocess.run") as run:
        made = pe.ensure_launcher(ROOT)
    app = home / "Desktop" / "Smart Encoder.app"
    assert made == str(app)
    exe = app / "Contents" / "MacOS" / "SmartEncoder"
    assert os.access(exe, os.X_OK) and str(ROOT / "run.command") in exe.read_text()
    assert (app / "Contents" / "Resources" / "icon.icns").stat().st_size > 1000
    plist = (app / "Contents" / "Info.plist").read_text()
    assert "<key>CFBundleIconFile</key><string>icon</string>" in plist
    assert any("com.apple.quarantine" in " ".join(c.args[0]) for c in run.call_args_list), "removes the download mark"


def test_single_primeone_window():
    here = Path(tempfile.mkdtemp())
    assert po.hold_single_instance(here) is True
    assert po.hold_single_instance(here) is False, "second PrimeOne window is refused"
    with mock.patch("subprocess.Popen") as popen:
        assert pe.start_primeone_window(here) is False and not popen.called
    old = time.time() - 200
    os.utime(here / "primeone.lock", (old, old))
    assert po.hold_single_instance(here) is True, "stale lock (closed window) is taken over"


if __name__ == "__main__":
    test_mac_app_bundle(); print("ok test_mac_app_bundle")
    test_single_primeone_window(); print("ok test_single_primeone_window")
    print("PASS test_launcher")

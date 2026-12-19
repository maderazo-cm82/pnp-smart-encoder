"""Smart Encoder sa Desktop (Mac .command na may icon) at isang PrimeOne window lang."""
import os, sys, tempfile, time
from pathlib import Path
from unittest import mock
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import pnp_encoder as pe
import primeone_encoder as po

ROOT = Path(__file__).resolve().parents[1]


def test_mac_command_launcher():
    home = Path(tempfile.mkdtemp()); (home / "Desktop").mkdir()
    old = home / "Desktop" / "Smart Encoder.app" / "Contents" / "MacOS"
    old.mkdir(parents=True); (old / "SmartEncoder").write_text('#!/bin/bash\nopen -a Terminal "x/run.command"\n')
    with mock.patch.object(pe.sys, "platform", "darwin"), mock.patch.object(pe.Path, "home", return_value=home), \
         mock.patch("subprocess.run") as run:
        made = pe.ensure_launcher(ROOT)
    cmd = home / "Desktop" / "Smart Encoder.command"
    assert made == str(cmd)
    assert os.access(cmd, os.X_OK) and str(ROOT / "run.command") in cmd.read_text() and cmd.read_text().startswith("#!/bin/bash")
    assert not (home / "Desktop" / "Smart Encoder.app").exists(), "dating .app ay inalis"
    assert any("com.apple.quarantine" in " ".join(c.args[0]) for c in run.call_args_list), "removes the download mark"
    assert any(c.args[0][0] == "osascript" for c in run.call_args_list), "sets the icon"


def test_windows_shortcut_vbscript_first():
    here = Path(tempfile.mkdtemp()); home = Path(tempfile.mkdtemp()); (home / "Desktop").mkdir()
    calls = []
    def fake_run(cmd, env=None, **k):
        calls.append(cmd[0])
        if cmd[0] == "cscript":
            Path(env["LNK"]).write_bytes(b"lnk")
    with mock.patch.object(pe.sys, "platform", "win32"), mock.patch.object(pe.Path, "home", return_value=home), \
         mock.patch("subprocess.run", fake_run):
        made = pe.ensure_launcher(here)
    assert made.endswith("Smart Encoder.lnk") and calls == ["cscript"], calls
    assert not (here / "make_shortcut.vbs").exists(), "temporary script removed"


def test_windows_shortcut_failure_is_quiet_next_time():
    here = Path(tempfile.mkdtemp()); home = Path(tempfile.mkdtemp()); (home / "Desktop").mkdir()
    def slow(cmd, env=None, timeout=None, **k):
        import subprocess
        raise subprocess.TimeoutExpired(cmd, timeout)
    with mock.patch.object(pe.sys, "platform", "win32"), mock.patch.object(pe.Path, "home", return_value=home), \
         mock.patch("subprocess.run", slow):
        assert pe.ensure_launcher(here) == ""
        assert (here / "launcher.failed").read_text() == pe.VERSION
        with mock.patch("subprocess.run") as again:
            assert pe.ensure_launcher(here) == "" and not again.called, "not retried in the same version"


def test_single_primeone_window():
    here = Path(tempfile.mkdtemp())
    assert po.hold_single_instance(here) is True
    assert po.hold_single_instance(here) is False, "second PrimeOne window is refused"
    with mock.patch("threading.Thread") as th:
        assert po.start_in_background("PC1", {"erp_url": "http://x", "runner_token": "t"}, here, lambda m: None) is False
        assert not th.called, "PrimeOne is not started twice on one PC"
    old = time.time() - 200
    os.utime(here / "primeone.lock", (old, old))
    assert po.hold_single_instance(here) is True, "stale lock (closed window) is taken over"


if __name__ == "__main__":
    test_mac_command_launcher(); print("ok test_mac_command_launcher")
    test_windows_shortcut_vbscript_first(); print("ok test_windows_shortcut_vbscript_first")
    test_windows_shortcut_failure_is_quiet_next_time(); print("ok test_windows_shortcut_failure_is_quiet_next_time")
    test_single_primeone_window(); print("ok test_single_primeone_window")
    print("PASS test_launcher")

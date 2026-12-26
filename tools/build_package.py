"""Gumagawa ng dalawang ZIP ng PNP Smart Encoder (Windows at Mac) para sa ERP repo
(Primadz-blends/automation/pnp-encoder/). Patakbuhin mula sa repo folder:  python3 tools/build_package.py
Lalabas ang dist/PNP-Encoder-Windows-<VERSION>.zip at dist/PNP-Encoder-Mac-<VERSION>.zip.
Hindi kasama ang config.json, logs, tests at docs."""
import re
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
COMMON = ["pnp_encoder.py", "primeone_encoder.py", "nbi_encoder.py", "webmail.py", "instance.py", "tray.py", "site_watch.py", "captcha_watch.py", "taskbar_alert.py", "erp_link.py", "work_hint.py", "requirements.txt", "config.example.json",
          "assets/icon.ico", "assets/panel-logo.png"]
# icon.icns: Mac lang (620 KB; sa Windows ito dati ang 3/4 ng dina-download na update)
PACKAGES = {  # platform: (folder sa loob ng ZIP, mga file)
    "Windows": ("PNP-Encoder", COMMON + ["README.txt", "install.bat", "run.bat", "run-primeone.bat", "find_python.bat"]),
    "Mac": ("PNP-Encoder-Mac", COMMON + ["assets/icon.icns", "README-MAC.txt", "install.command", "run.command", "run-primeone.command"]),
}


def main():
    m = re.search(r'^VERSION = "([^"]+)"', (ROOT / "pnp_encoder.py").read_text(encoding="utf-8"), re.M)
    if not m:
        raise SystemExit("Walang VERSION sa pnp_encoder.py")
    version = m.group(1)
    (ROOT / "dist").mkdir(exist_ok=True)
    print(f"Version: {version}")
    for platform, (folder, files) in PACKAGES.items():
        out = ROOT / "dist" / f"PNP-Encoder-{platform}-{version}.zip"
        with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as z:
            for name in files:
                src = ROOT / name
                if not src.exists():
                    raise SystemExit(f"Kulang ang file: {name}")
                info = zipfile.ZipInfo(f"{folder}/{name}")
                info.compress_type = zipfile.ZIP_DEFLATED
                mode = 0o755 if name.endswith(".command") else 0o644  # para ma-double-click sa Mac
                info.external_attr = (0o100000 | mode) << 16
                z.writestr(info, src.read_bytes())
        print(f"{platform}: {out}  ({out.stat().st_size // 1024} KB)")

if __name__ == "__main__":
    main()

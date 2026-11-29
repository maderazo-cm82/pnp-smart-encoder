"""Gumagawa ng ZIP ng buong PNP Smart Encoder package para i-upload sa ERP
(Operations > Automation Updates). Patakbuhin mula sa repo folder:  python3 tools/build_package.py
Lalabas ang dist/PNP-Encoder-<VERSION>.zip. Hindi kasama ang config.json, logs, tests at docs."""
import re
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
FILES = ["pnp_encoder.py", "README.txt", "README-MAC.txt", "requirements.txt", "config.example.json",
         "install.bat", "run.bat", "find_python.bat", "install.command", "run.command"]


def main():
    m = re.search(r'^VERSION = "([^"]+)"', (ROOT / "pnp_encoder.py").read_text(encoding="utf-8"), re.M)
    if not m:
        raise SystemExit("Walang VERSION sa pnp_encoder.py")
    version = m.group(1)
    out = ROOT / "dist" / f"PNP-Encoder-{version}.zip"
    out.parent.mkdir(exist_ok=True)
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as z:
        for name in FILES:
            src = ROOT / name
            if not src.exists():
                raise SystemExit(f"Kulang ang file: {name}")
            info = zipfile.ZipInfo(f"PNP-Encoder/{name}")
            info.compress_type = zipfile.ZIP_DEFLATED
            mode = 0o755 if name.endswith(".command") else 0o644  # para ma-double-click sa Mac
            info.external_attr = (0o100000 | mode) << 16
            z.writestr(info, src.read_bytes())
    print(f"Version: {version}")
    print(f"ZIP: {out}  ({out.stat().st_size // 1024} KB)")


if __name__ == "__main__":
    main()

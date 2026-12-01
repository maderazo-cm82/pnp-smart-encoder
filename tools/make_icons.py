"""Gumagawa ng icon ng Smart Encoder mula sa logo ng Primadz (assets/primadz-logo.png):
assets/icon.ico (Windows), assets/icon.icns (Mac), assets/icon.png, at assets/panel-logo.png (asul na panel).
Patakbuhin kapag pinalitan ang logo:  python3 tools/make_icons.py"""
from pathlib import Path
from PIL import Image

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "assets"


def square(size: int) -> Image.Image:
    """Logo na nakagitna sa parisukat na transparent (hindi binabago ang hugis ng logo)."""
    logo = Image.open(OUT / "primadz-logo.png").convert("RGBA")
    scale = size / max(logo.size)
    resized = logo.resize((max(1, round(logo.width * scale)), max(1, round(logo.height * scale))), Image.LANCZOS)
    canvas = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    canvas.paste(resized, ((size - resized.width) // 2, (size - resized.height) // 2), resized)
    return canvas


def main():
    big = square(1024)
    big.save(OUT / "icon.png")
    square(256).save(OUT / "icon.ico", sizes=[(16, 16), (24, 24), (32, 32), (48, 48), (64, 64), (128, 128), (256, 256)])
    big.save(OUT / "icon.icns")
    square(64).save(OUT / "panel-logo.png")
    for f in ("icon.png", "icon.ico", "icon.icns", "panel-logo.png"):
        print(f, (OUT / f).stat().st_size, "bytes")


if __name__ == "__main__":
    main()

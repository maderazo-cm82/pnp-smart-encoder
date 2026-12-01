"""Gumagawa ng icon ng Smart Encoder (assets/icon.ico para sa Windows, assets/icon.icns para sa Mac).
Patakbuhin kapag binago ang disenyo:  python3 tools/make_icons.py"""
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "assets"


def draw(size: int = 1024) -> Image.Image:
    img = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    pad = size // 16
    d.rounded_rectangle([pad, pad, size - pad, size - pad], radius=size // 5, fill=(31, 56, 100, 255))
    # check mark + "SE"
    w = size // 14
    d.line([(size * 0.27, size * 0.62), (size * 0.42, size * 0.76), (size * 0.74, size * 0.40)],
           fill=(76, 175, 80, 255), width=w, joint="curve")
    try:
        font = ImageFont.truetype("DejaVuSans-Bold.ttf", size // 4)
    except OSError:
        font = ImageFont.load_default()
    d.text((size / 2, size * 0.28), "SE", fill=(255, 255, 255, 255), font=font, anchor="mm")
    return img


def main():
    OUT.mkdir(exist_ok=True)
    img = draw()
    img.save(OUT / "icon.png")
    img.save(OUT / "icon.ico", sizes=[(16, 16), (24, 24), (32, 32), (48, 48), (64, 64), (128, 128), (256, 256)])
    img.save(OUT / "icon.icns")
    for f in ("icon.png", "icon.ico", "icon.icns"):
        print(f, (OUT / f).stat().st_size, "bytes")


if __name__ == "__main__":
    main()

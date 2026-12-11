"""Regenerate the application icons (desktop + the iPhone home-screen icon).

    python scripts/make_icons.py

Draws everything with Pillow, so there are no binary assets to trust.
"""
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter

ROOT = Path(__file__).resolve().parent.parent / "macroforge"
S = 1024


def draw() -> Image.Image:
    img = Image.new("RGB", (S, S), (11, 14, 20))
    # soft blue glow
    glow = Image.new("RGB", (S, S), (11, 14, 20))
    ImageDraw.Draw(glow).ellipse([140, 60, 900, 820], fill=(46, 92, 220))
    img = Image.blend(img, glow.filter(ImageFilter.GaussianBlur(170)), 0.75)
    d = ImageDraw.Draw(img)
    # rounded "screen"
    d.rounded_rectangle([200, 250, 824, 720], radius=70, outline=(236, 240, 250), width=34)
    d.rounded_rectangle([200, 250, 824, 340], radius=70, fill=(236, 240, 250))
    d.rectangle([200, 300, 824, 340], fill=(236, 240, 250))
    for i, c in enumerate(((255, 95, 86), (255, 189, 46), (39, 201, 63))):
        d.ellipse([245 + i * 52, 282, 245 + i * 52 + 26, 308], fill=c)
    # cursor arrow
    arrow = [(470, 430), (470, 880), (580, 780), (660, 940), (740, 900), (660, 745), (810, 745)]
    shadow = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    ImageDraw.Draw(shadow).polygon([(x + 14, y + 18) for x, y in arrow], fill=(0, 0, 0, 150))
    img.paste(shadow.filter(ImageFilter.GaussianBlur(14)), (0, 0), shadow.filter(ImageFilter.GaussianBlur(14)))
    d = ImageDraw.Draw(img)
    d.polygon(arrow, fill=(79, 140, 255), outline=(255, 255, 255))
    d.line(arrow + [arrow[0]], fill=(255, 255, 255), width=14, joint="curve")
    return img


def main():
    icon = draw()
    static = ROOT / "remote" / "static"
    res = ROOT / "resources"
    static.mkdir(parents=True, exist_ok=True)
    res.mkdir(parents=True, exist_ok=True)
    # iOS rounds the corners itself, so the home-screen icon must be a full square
    icon.resize((180, 180), Image.LANCZOS).save(static / "icon-180.png")
    icon.resize((512, 512), Image.LANCZOS).save(static / "icon-512.png")
    icon.resize((256, 256), Image.LANCZOS).save(res / "icon.png")
    icon.save(res / "icon.ico", sizes=[(16, 16), (32, 32), (48, 48), (64, 64), (128, 128), (256, 256)])
    print("icons written")


if __name__ == "__main__":
    main()

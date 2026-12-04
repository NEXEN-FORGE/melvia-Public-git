"""Crops decorative artwork / product art out of reference/melvia-reference.png.
Run: python crop_assets.py   (needs Pillow). Output -> static/img/"""
from pathlib import Path
from PIL import Image, ImageDraw, ImageFilter
SRC = Path(__file__).parent / "reference" / "melvia-reference.webp"
OUT = Path(__file__).parent / "static" / "img"
(OUT / "cat").mkdir(parents=True, exist_ok=True)
(OUT / "prod").mkdir(parents=True, exist_ok=True)
(OUT / "deco").mkdir(parents=True, exist_ok=True)
im = Image.open(SRC).convert("RGB")

def crop(name, box, size=None, q=88):
    c = im.crop(box)
    if size: c = c.resize(size, Image.LANCZOS)
    output = (OUT / name).with_suffix(".webp")
    c.save(output, "WEBP", quality=q, method=6)

def circle(name, cx, cy, r, out=300):
    c = im.crop((cx-r, cy-r, cx+r, cy+r)).resize((out, out), Image.LANCZOS)
    m = Image.new("L", (out, out), 0)
    ImageDraw.Draw(m).ellipse((0, 0, out-1, out-1), fill=255)
    c.putalpha(m)
    c.save(OUT / "cat" / name, "WEBP", quality=88)

def soft_png(name, box, feather=14):
    """crop with feathered edges so it blends into the dark background"""
    c = im.crop(box).convert("RGBA")
    w, h = c.size
    m = Image.new("L", (w, h), 0)
    ImageDraw.Draw(m).rectangle((feather, feather, w-feather, h-feather), fill=255)
    m = m.filter(ImageFilter.GaussianBlur(feather/2))
    c.putalpha(m)
    c.save(OUT / "deco" / name, "WEBP", quality=88)

# hero
crop("hero-model.webp", (0, 96, 480, 436))
crop("hero-deer.webp", (748, 100, 1024, 440))
crop("hero-full.webp", (0, 96, 1024, 436), q=86)
# promo banner art (deer + swan + cosmetics)
crop("promo-art.webp", (380, 690, 1024, 945))
crop("promo-full.webp", (0, 690, 1024, 945), q=86)
# categories (circles from the reference)
circle("lips.webp", 148, 592, 50)
circle("skin.webp", 408, 592, 50)
circle("eyes.webp", 758, 592, 50)
circle("face.webp", 345, 215, 105)

# products
crop("prod/palette.webp", (48, 1010, 205, 1130), (480, 368))
crop("prod/lipstick.webp", (238, 1010, 385, 1130), (480, 392))
crop("prod/cream.webp", (612, 1010, 735, 1130), (480, 468))
# decorations
soft_png("flowers-bl.webp", (0, 1235, 200, 1410))
soft_png("flowers-br.webp", (835, 1235, 1024, 1410))
soft_png("bow.webp", (55, 685, 195, 790), 10)
soft_png("angel.webp", (870, 1105, 1010, 1235), 10)
soft_png("leaves-l.webp", (0, 105, 70, 430), 12)
soft_png("leaves-r.webp", (955, 440, 1024, 700), 12)
soft_png("lace.webp", (0, 1325, 1024, 1385), 8)
print("ok")

"""Build img/share.jpg (1200x630), the link-preview image for Facebook, TikTok, X, iMessage...

A 4x2 grid of real product-video thumbnails, darkened, with "TOOLS I TESTED" on a band.
Run again whenever you want a fresh grid:  python make_share.py
"""
import io
import requests
from PIL import Image, ImageDraw, ImageEnhance, ImageFont

VIDEOS = ["GC9GCkPl0pQ", "5KyiI4gwKDg", "pBscAYe1viU", "j0r5NmkZpZA",   # router sled, block plane, nailer, car jack
          "q4TcK-FL-iI", "HGXxYQxrJvI", "_rSHtHmbcPU", "SesybM9bGpk"]   # drill chuck, mallet, bar clamps, shelving
W, H, COLS, ROWS = 1200, 630, 4, 2
CW, CH = W // COLS, H // ROWS


def thumb(vid):
    for name in ("maxresdefault", "hqdefault"):
        r = requests.get(f"https://i.ytimg.com/vi/{vid}/{name}.jpg", timeout=30)
        if r.status_code == 200 and len(r.content) > 5000:
            return Image.open(io.BytesIO(r.content)).convert("RGB")
    raise SystemExit(f"no thumbnail for {vid}")


def cover(img, w, h):
    s = max(w / img.width, h / img.height)
    img = img.resize((round(img.width * s), round(img.height * s)), Image.LANCZOS)
    x, y = (img.width - w) // 2, (img.height - h) // 2
    return img.crop((x, y, x + w, y + h))


canvas = Image.new("RGB", (W, H), "#000")
for i, vid in enumerate(VIDEOS):
    canvas.paste(cover(thumb(vid), CW - 4, CH - 4), ((i % COLS) * CW + 2, (i // COLS) * CH + 2))
canvas = ImageEnhance.Brightness(canvas).enhance(0.35)

d = ImageDraw.Draw(canvas, "RGBA")
d.rectangle((0, 0, W, H), fill=(20, 14, 8, 120))

# Big carved logo on the left (1024px source so it stays sharp), text on the right
LOGO = "E:/Banner and Logos/Jay's Woodworking/jays_carved_logo_1024.png"
try:
    logo = Image.open(LOGO).convert("RGBA")
except OSError:
    logo = Image.open("img/logo.png").convert("RGBA")
logo.thumbnail((500, 500), Image.LANCZOS)
canvas.paste(logo, (50, (H - logo.height) // 2), logo)

big = ImageFont.truetype("C:/Windows/Fonts/impact.ttf", 118)
small = ImageFont.truetype("C:/Windows/Fonts/arialbd.ttf", 40)
tx = 50 + 500 + (W - 550) // 2
d.text((tx, 230), "TOOLS", font=big, fill="#ffffff", anchor="mm")
d.text((tx, 350), "I TESTED", font=big, fill="#ffffff", anchor="mm")
d.text((tx, 450), "jaysmarti.com", font=small, fill="#f0c36a", anchor="mm")

canvas.save("img/share.jpg", quality=88)
print("img/share.jpg", canvas.size)

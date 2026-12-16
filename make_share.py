"""Build img/share.jpg (1200x630), the link-preview image for Facebook, TikTok, X, Telegram, iMessage...

Just Jay's carved logo, centered on a plain dark background (Jay's choice, 2026-12-16).
1200x630 so apps show the big preview card; a square image gets shrunk to a small thumbnail.
Run again after changing the logo:  python make_share.py
"""
from PIL import Image

W, H = 1200, 630
LOGO = "E:/Banner and Logos/Jay's Woodworking/jays_carved_logo_1024.png"

try:
    logo = Image.open(LOGO).convert("RGBA")
except OSError:
    logo = Image.open("img/logo.png").convert("RGBA")
logo.thumbnail((580, 580), Image.LANCZOS)

canvas = Image.new("RGB", (W, H), "#1c140d")
canvas.paste(logo, ((W - logo.width) // 2, (H - logo.height) // 2), logo)
canvas.save("img/share.jpg", quality=90)
print("img/share.jpg", canvas.size)

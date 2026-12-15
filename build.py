"""Build index.html from products.json (the storefront grid).
    python build.py
Add a product = add one entry to products.json (name, cat, video, video_title, link, date), then run this and push.
Pin a product to the top = add "pin": 1 (2, 3 ... sets the order). Remove "pin" to unpin.
"""
import html
import json
import re
from pathlib import Path

ROOT = Path(__file__).parent
products = json.loads((ROOT / "products.json").read_text(encoding="utf-8"))
products.sort(key=lambda p: p["date"], reverse=True)  # newest first...
products.sort(key=lambda p: p.get("pin", 999))  # ...then pinned ones on top, in pin order (stable sort)
CATS = ["Woodworking", "Shop", "Tech", "Car", "Home"]
LABEL = {"Woodworking": "Woodworking", "Shop": "Shop & Garage", "Tech": "Tech", "Car": "Car", "Home": "Home"}
e = html.escape


def card(p):
    v = p["video"]
    return f"""    <article class="card" data-cat="{p['cat']}" data-q="{e((p['name'] + ' ' + p['video_title']).lower())}">
      <button class="thumb" data-v="{v}" aria-label="Play video: {e(p['video_title'])}">
        <img src="https://i.ytimg.com/vi/{v}/hqdefault.jpg" alt="" loading="lazy" width="480" height="360">
        <span class="play" aria-hidden="true"></span>{'<span class="pin">📌 Top pick</span>' if p.get('pin') else ''}
      </button>
      <div class="body">
        <span class="cat">{LABEL[p['cat']]}</span>
        <h3>{e(p['name'])}</h3>
        <a class="buy" href="{e(p['link'])}" target="_blank" rel="sponsored noopener" data-goatcounter-click="Amazon click: {e(p['name'])}" data-goatcounter-title="youtu.be/{v}">View on Amazon</a>
        <a class="watch" href="https://youtu.be/{v}" target="_blank" rel="noopener" data-goatcounter-click="yt-{v}">Watch on YouTube</a>
      </div>
    </article>"""


chips = '<button class="chip on" data-f="all">All</button>' + "".join(
    f'<button class="chip" data-f="{c}">{LABEL[c]} <small>{sum(p["cat"] == c for p in products)}</small></button>'
    for c in CATS if any(p["cat"] == c for p in products))

tpl = (ROOT / "index.template.html").read_text(encoding="utf-8")
out = tpl.replace("{{COUNT}}", str(len(products))).replace("{{CHIPS}}", chips).replace(
    "{{CARDS}}", "\n".join(card(p) for p in products))
assert "{{" not in out
(ROOT / "index.html").write_text(out, encoding="utf-8")
print("index.html:", len(products), "products")

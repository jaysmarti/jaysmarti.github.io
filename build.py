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
products.sort(key=lambda p: (p.get("pin", 999), p["cat"] != "Woodworking"))  # ...pinned on top, then Woodworking, then the rest
CATS = ["Woodworking", "Shop", "Tech", "Car", "Home"]
LABEL = {"Woodworking": "Woodworking", "Shop": "Shop & Garage", "Tech": "Tech", "Car": "Car", "Home": "Home"}
e = html.escape


def card(p):
    v = p["video"]
    return f"""    <article class="card" data-cat="{p['cat']}" data-q="{e((p['name'] + ' ' + p['video_title']).lower())}">
      <button class="thumb" data-v="{v}" aria-label="Play video: {e(p['video_title'])}">
        <img src="https://i.ytimg.com/vi/{v}/hqdefault.jpg" alt="" loading="lazy" width="480" height="360">
        <span class="play" aria-hidden="true"></span>
      </button>
      <div class="body">
        <h3>{'<span class="pin" title="Top pick">📌</span> ' if p.get('pin') else ''}{e(p['name'])}</h3>
        <a class="buy" href="{e(p['link'])}" target="_blank" rel="sponsored noopener" title="Buy on Amazon" aria-label="Buy {e(p['name'])} on Amazon" data-goatcounter-click="Amazon click: {e(p['name'])}" data-goatcounter-title="youtu.be/{v}"><svg viewBox="0 0 24 24" aria-hidden="true"><use href="#i-amazon"/></svg><span>Buy</span></a>
      </div>
    </article>"""


chips = '<button class="chip on" data-f="all">All</button>' + "".join(
    f'<button class="chip" data-f="{c}">{LABEL[c]} <small>{sum(p["cat"] == c for p in products)}</small></button>'
    for c in CATS if any(p["cat"] == c for p in products))

def board_buy():
    """Stripe Buy button for the handmade board. Uses the LIVE link from shop_links.json; until one exists the
    button emails shop@ instead (a sandbox link must never go on the public site). `python build.py --test`
    uses the sandbox link for a local preview only: don't push that build."""
    import sys
    links = json.loads((ROOT / "shop_links.json").read_text(encoding="utf-8")) if (ROOT / "shop_links.json").exists() else {}
    mode = "test" if "--test" in sys.argv else "live"
    item = links.get(mode, {}).get("endgrain-walnut-board")
    track = 'data-goatcounter-click="Shop: end grain board" data-goatcounter-title="Stripe (Made in my shop)"'
    if item:
        return f'<a class="etsy shopbuy" href="{e(item["url"])}" target="_blank" rel="noopener" {track}>Buy now, $249</a>'
    return (f'<a class="etsy shopbuy" href="mailto:shop@jaysmarti.com?subject=End%20grain%20walnut%20board" {track}>'
            'Email me to buy it</a>')


tpl = (ROOT / "index.template.html").read_text(encoding="utf-8")
out = tpl.replace("{{COUNT}}", str(len(products))).replace("{{CHIPS}}", chips).replace(
    "{{CARDS}}", "\n".join(card(p) for p in products)).replace("{{BOARD_BUY}}", board_buy())
assert "{{" not in out
(ROOT / "index.html").write_text(out, encoding="utf-8")
print("index.html:", len(products), "products")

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
CATS = ["Handmade", "Woodworking", "Shop", "Tech", "Car", "Home"]
LABEL = {"Handmade": "Handmade", "Woodworking": "Woodworking", "Shop": "Shop & Garage", "Tech": "Tech", "Car": "Car", "Home": "Home"}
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


mine = [{"cat": i.get("cat", "Woodworking")} for i in json.loads((ROOT / "shop.json").read_text(encoding="utf-8"))]
counted = products + mine  # my handmade items sit in the same grid, so they count in the chips and the search box
chips = '<button class="chip on" data-f="all">All</button>' + "".join(
    f'<button class="chip" data-f="{c}">{LABEL[c]} <small>{sum(p["cat"] == c for p in counted)}</small></button>'
    for c in CATS if any(p["cat"] == c for p in counted))

def my_cards():
    """Cards for my own handmade items (shop.json), same look as the product cards, Buy button with my logo.
    Uses the LIVE Stripe link from shop_links.json; without one the button emails shop@ (a sandbox link must never
    go on the public site). "sold": true in shop.json greys the button out. `python build.py --test` uses the
    sandbox links for a local preview only: don't push that build."""
    import sys
    items = json.loads((ROOT / "shop.json").read_text(encoding="utf-8"))
    links = json.loads((ROOT / "shop_links.json").read_text(encoding="utf-8")) if (ROOT / "shop_links.json").exists() else {}
    mode = "test" if "--test" in sys.argv else "live"
    out = []
    for it in items:
        link = links.get(mode, {}).get(it["id"])
        price = f"${it['price_cents'] / 100:,.0f}"
        track = f'data-goatcounter-click="Shop: {e(it["short"])}" data-goatcounter-title="Stripe (my items)"'
        if it.get("sold"):
            btn = '<span class="buy mybuy sold"><span>Sold</span></span>'
        else:
            href = link["url"] if link else f"mailto:shop@jaysmarti.com?subject={e(it['short'])}"
            btn = (f'<a class="buy mybuy" href="{e(href)}" target="_blank" rel="noopener" title="Buy from Jay" '
                   f'aria-label="Buy {e(it["short"])} from Jay, {price}" {track}>'
                   f'<img src="img/logo-48.png" alt="" width="22" height="22"><span>Buy</span></a>')
        if it.get("video"):  # same play-on-tap / hover preview as the product cards, my photo as the cover
            media = (f'<button class="thumb" data-v="{e(it["video"])}" aria-label="Play video: {e(it["short"])}">'
                     f'<img src="{e(it["photo"])}" alt="{e(it["name"])}, made by Jay" width="960" height="444">'
                     f'<span class="play" aria-hidden="true"></span></button>')
        else:
            media = (f'<a class="mythumb" href="{e(it["photo"])}" target="_blank" rel="noopener">'
                     f'<img src="{e(it["photo"])}" alt="{e(it["name"])}, made by Jay" width="960" height="444"></a>')
        q = e((it["short"] + " " + it["name"] + " handmade walnut cutting board").lower())
        out.append(f"""    <article class="card" data-cat="{e(it.get('cat', 'Woodworking'))}" data-q="{q}">
      {media}
      <div class="body">
        <h3 title="{e(it['description'])}">{e(it['short'])}, {price}</h3>
        {btn}
      </div>
    </article>""")
    return "\n".join(out)


tpl = (ROOT / "index.template.html").read_text(encoding="utf-8")
out = tpl.replace("{{COUNT}}", str(len(counted))).replace("{{CHIPS}}", chips).replace(
    "{{CARDS}}", "\n".join(card(p) for p in products)).replace("{{MY_CARDS}}", my_cards())
assert "{{" not in out
(ROOT / "index.html").write_text(out, encoding="utf-8")
print("index.html:", len(products), "products")

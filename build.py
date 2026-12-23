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
CATS = ["Tools", "Tech", "Car", "Home", "Handmade"]   # 12-22: Handmade last (all sold right now)
LABEL = {"Handmade": "🪵 My woodwork", "Tools": "🔧 Tools", "Tech": "💻 Tech", "Car": "🚗 Car", "Home": "🏠 Home"}
# 12-22 Jay: Woodworking + Shop (garage) show as ONE chip, "Tools". products.json keeps its own cat values.
GROUP = {"Woodworking": "Tools", "Shop": "Tools"}
chip_cat = lambda c: GROUP.get(c, c)
e = html.escape


def card(p):
    v = p["video"]
    return f"""    <article class="card" data-cat="{chip_cat(p['cat'])}" data-q="{e((p['name'] + ' ' + p['video_title']).lower())}">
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
    f'<button class="chip" data-f="{c}">{LABEL[c]} <small>{sum(chip_cat(p["cat"]) == c for p in counted)}</small></button>'
    for c in CATS if any(chip_cat(p["cat"]) == c for p in counted))

def my_cards():
    """Cards for my own handmade items (shop.json), same look as the product cards, Buy button with my logo.
    Uses the LIVE Stripe link from shop_links.json; without one the button emails shop@ (a sandbox link must never
    go on the public site). "sold": true in shop.json greys the button out. `python build.py --test` uses the
    sandbox links for a local preview only: don't push that build."""
    import sys
    items = json.loads((ROOT / "shop.json").read_text(encoding="utf-8"))
    links = json.loads((ROOT / "shop_links.json").read_text(encoding="utf-8")) if (ROOT / "shop_links.json").exists() else {}
    mode = "test" if "--test" in sys.argv else "live"
    out, sold_out = [], []   # 12-22: sold pieces go BELOW the Amazon picks, pieces for sale stay on top
    for it in items:
        link = links.get(mode, {}).get(it["id"])
        c = it.get("price_cents")   # a sold piece may have no price
        price = "" if not c else (f"${c / 100:,.0f}" if c % 100 == 0 else f"${c / 100:,.2f}")   # $249 / $99.99
        page = f"handmade/{it['id']}"   # its own page (Cloudflare serves handmade/<id>.html at this path)
        item_page(it, link, price)
        track = f'data-goatcounter-click="Open item page: {e(it["short"])}" data-goatcounter-title="card Buy button"'
        if it.get("sold"):
            btn = f'<a class="buy mybuy sold" href="{page}"><span>Sold</span></a>'
        else:
            btn = (f'<a class="buy mybuy" href="{page}" title="See details and buy from Jay" '
                   f'aria-label="See details and buy {e(it["short"])}, {price}" {track}>'
                   f'<img src="img/logo-48.png" alt="" width="22" height="22"><span>Buy</span></a>')
        badge = ""  # Jay 12-16: no corner badge (the line + green logo button set them apart)
        if it.get("video"):  # same play-on-tap / hover preview as the product cards, my photo as the cover
            media = (f'<button class="thumb" data-v="{e(it["video"])}" aria-label="Play video: {e(it["short"])}">{badge}'
                     f'<img src="{e(it["photo"])}" alt="{e(it["name"])}, made by Jay" width="960" height="444">'
                     f'<span class="play" aria-hidden="true"></span></button>')
        else:
            media = (f'<a class="mythumb" href="{e(it["photo"])}" target="_blank" rel="noopener">{badge}'
                     f'<img src="{e(it["photo"])}" alt="{e(it["name"])}, made by Jay" width="960" height="444"></a>')
        q = e((it["short"] + " " + it["name"] + " handmade walnut cutting board").lower())
        (sold_out if it.get("sold") else out).append(f"""    <article class="card mine" data-cat="{e(chip_cat(it.get('cat', 'Woodworking')))}" data-q="{q}">
      {media}
      <div class="body">
        <h3 title="{e(it['description'])}"><a class="itemlink" href="{page}">{e(it['short'])}{', ' + price if price else ''}</a></h3>
        {btn}
      </div>
    </article>""")
    return "\n".join(out), "\n".join(sold_out)


def item_page(it, link, price):
    """handmade/<id>.html: photos, video, details, shipping/returns and the Stripe Buy button for one item."""
    folder = f"/img/handmade/{it['id']}/"
    photos = [folder + p for p in it.get("photos", [])] or ["/" + it["photo"]]
    tlist = [f'<button type="button" data-src="{p}"{" class=on" if i == 0 else ""} aria-label="Photo {i + 1}">'
             f'<img src="{p}" alt="" loading="lazy" width="64" height="64"></button>' for i, p in enumerate(photos)]
    if it.get("video"):  # the video sits in the photo list as the 2nd item (like Etsy) and plays in the big stage
        v = e(it["video"])
        tlist.insert(1, f'<button type="button" class="vthumb" data-video="{v}" aria-label="Play the video">'
                        f'<img src="https://i.ytimg.com/vi/{v}/hqdefault.jpg" alt="" loading="lazy" width="64" height="64">'
                        f'<span aria-hidden="true"></span></button>')
    thumbs = "".join(tlist)
    n_items = len(tlist)
    if it.get("sold"):
        buy = '<span class="bigbuy sold">Sold</span>'
    else:
        href = link["url"] if link else f"mailto:shop@jaysmarti.com?subject={e(it['short'])}"
        buy = (f'<a class="bigbuy" href="{e(href)}" data-goatcounter-click="Stripe checkout: {e(it["short"])}" '
               f'data-goatcounter-title="item page"><img src="/img/logo-48.png" alt="" width="28" height="28">'
               f'Buy now, {price}</a>')
    feats = "".join(f"<li>{e(f)}</li>" for f in it.get("features", []))
    specs = "".join(f"<tr><th>{e(k)}</th><td>{e(v)}</td></tr>" for k, v in it.get("specs", []))
    sold = bool(it.get("sold"))
    sections = (f'<h2>About this piece</h2><p>{e(it.get("intro", it["description"]))}</p>'
                + (f"<ul>{feats}</ul>" if feats else "")
                + (f"<h2>Details</h2><table>{specs}</table>" if specs else "")
                + (f'<h2>Care</h2><p>{e(it["care"])}</p>' if it.get("care") else ""))
    if sold:
        sections += ('<h2>Want one like it?</h2><p>This piece has sold. Every piece is one of a kind, but I can tell you '
                     f'when I make something similar: <a href="mailto:shop@jaysmarti.com?subject={e(it["short"])}">shop@jaysmarti.com</a></p>')
    else:
        sections += ('<h2>Shipping and returns</h2><p>Ships within 3-5 business days, then about 5-10 business days in transit. '
                     'US addresses only.</p><p>Returns within 30 days of delivery, in unused condition. The buyer pays return '
                     "shipping; refund once it's back with me.</p>"
                     f'<h2>Questions?</h2><p>Email me: <a href="mailto:shop@jaysmarti.com?subject={e(it["short"])}">shop@jaysmarti.com</a></p>')
    data = {"@context": "https://schema.org", "@type": "Product", "name": it["name"], "description": it["description"],
            "image": ["https://jaysmarti.com" + p for p in photos], "brand": {"@type": "Brand", "name": "Jay Smarti"}}
    if it.get("price_cents"):
        data["offers"] = {"@type": "Offer", "price": f"{it['price_cents'] / 100:.2f}", "priceCurrency": "USD",
                          "availability": "https://schema.org/" + ("SoldOut" if sold else "InStock"),
                          "url": f"https://jaysmarti.com/handmade/{it['id']}",
                          "shippingDetails": {"@type": "OfferShippingDetails", "shippingRate": {"@type": "MonetaryAmount", "value": 0, "currency": "USD"},
                                              "shippingDestination": {"@type": "DefinedRegion", "addressCountry": "US"}}}
    ld = json.dumps(data)
    head_price = f" · {price}" if price else ""
    html_ = f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{e(it['name'])}{head_price} · Jay Smarti</title>
<meta name="description" content="{e(it['description'])}">
<meta property="og:title" content="{e(it['name'])}{head_price}">
<meta property="og:description" content="{e(it['description'])}">
<meta property="og:image" content="https://jaysmarti.com{photos[0]}">
<link rel="canonical" href="https://jaysmarti.com/handmade/{it['id']}">
<link rel="icon" type="image/png" sizes="48x48" href="/img/logo-48.png">
<script>try {{ var t = localStorage.getItem('theme'); if (t) document.documentElement.dataset.theme = t; }} catch (e) {{}}</script>
<script type="application/ld+json">{ld}</script>
<style>
  :root {{ --bg: #e9e0d4; --card: #f4ede4; --text: #2b241e; --muted: #6f6357; --accent: #8b2f3a; --ring: #d8ccbd;
          --shadow: 0 2px 10px rgba(60, 40, 20, .10); --stage: #f6f3ef; }}
  @media (prefers-color-scheme: dark) {{ :root:not([data-theme="light"]) {{ --bg: #1f1a16; --card: #2c2520; --text: #f1e9e0;
          --muted: #b3a597; --accent: #e0909a; --ring: #3d342d; --shadow: 0 2px 10px rgba(0, 0, 0, .35); --stage: #2a2420; }} }}
  :root[data-theme="dark"] {{ --bg: #1f1a16; --card: #2c2520; --text: #f1e9e0; --muted: #b3a597; --accent: #e0909a;
          --ring: #3d342d; --shadow: 0 2px 10px rgba(0, 0, 0, .35); --stage: #2a2420; }}
  * {{ box-sizing: border-box; }}
  body {{ margin: 0; background: var(--bg); color: var(--text); font-family: system-ui, -apple-system, "Segoe UI", Roboto, Arial, sans-serif; line-height: 1.5; }}
  main {{ max-width: 1440px; margin: 0 auto; padding: 10px 24px 30px; }}
  @media (max-width: 600px) {{ main {{ padding: 8px 12px 24px; }} }}
  .back {{ display: inline-block; color: var(--muted); text-decoration: none; font-size: .9rem; padding: 8px 0 12px; }}
  .back:hover {{ color: var(--text); }}
  .wrap {{ display: grid; grid-template-columns: minmax(0, 1.6fr) minmax(320px, 1fr); gap: 24px; align-items: start; }}
  .wrap > div {{ min-width: 0; }}
  .info {{ position: sticky; top: 14px; }}
  @media (max-width: 820px) {{ .wrap {{ grid-template-columns: minmax(0, 1fr); }} .info {{ position: static; }} }}
  /* Etsy-style gallery: thumbnail column on the left, whole photo on a light stage, round arrows */
  .gallery {{ display: grid; grid-template-columns: 64px minmax(0, 1fr); gap: 12px; }}
  .stage {{ position: relative; aspect-ratio: 4 / 3; max-height: 82vh; width: 100%; background: var(--stage); border-radius: 12px; overflow: hidden; touch-action: pan-y; }}
  .main-photo {{ position: absolute; inset: 0; width: 100%; height: 100%; object-fit: contain; display: block; }}
  .nav {{ position: absolute; top: 50%; transform: translateY(-50%); width: 44px; height: 44px; border-radius: 50%; border: 0;
         background: #fff; color: #222; box-shadow: 0 2px 8px rgba(0,0,0,.25); cursor: pointer; display: flex; align-items: center; justify-content: center; }}
  .nav svg {{ width: 20px; height: 20px; }}
  .nav:hover {{ background: #f3f3f3; }}
  .prev {{ left: 12px; }} .next {{ right: 12px; }}
  .count {{ position: absolute; right: 12px; bottom: 10px; background: rgba(0,0,0,.55); color: #fff; font-size: .75rem; padding: 2px 8px; border-radius: 999px; }}
  .thumbs {{ position: relative; display: flex; flex-direction: column; gap: 8px; overflow-y: auto; overflow-x: hidden; min-width: 0; scrollbar-width: thin; height: 0; min-height: 100%; }}  /* as tall as the photo, scrolls past that */
  .thumbs button {{ flex: none; padding: 0; border: 2px solid transparent; border-radius: 8px; background: none; cursor: pointer; opacity: .75; }}
  .thumbs button.on {{ border-color: var(--text); opacity: 1; }}
  .thumbs img {{ width: 60px; height: 60px; object-fit: cover; border-radius: 6px; display: block; }}
  @media (max-width: 600px) {{
    .gallery {{ grid-template-columns: minmax(0, 1fr); }}
    .thumbs {{ order: 2; flex-direction: row; overflow-x: auto; overflow-y: hidden; height: auto; min-height: 0; }}
    .nav {{ width: 38px; height: 38px; }}
  }}
  .stage iframe {{ position: absolute; top: 0; bottom: 0; left: 50%; transform: translateX(-50%); height: 100%; aspect-ratio: 9 / 16; border: 0; background: #000; }}
  .vthumb {{ position: relative; }}
  .vthumb span {{ position: absolute; inset: 0; margin: auto; width: 26px; height: 26px; border-radius: 50%; background: rgba(0,0,0,.6); }}
  .vthumb span::after {{ content: ""; position: absolute; left: 10px; top: 7px; border-style: solid; border-width: 6px 0 6px 9px;
                        border-color: transparent transparent transparent #fff; }}
  .info {{ background: var(--card); border: 1px solid var(--ring); border-radius: 14px; padding: 18px; box-shadow: var(--shadow); }}
  .cat {{ font-size: .72rem; text-transform: uppercase; letter-spacing: .04em; color: var(--muted); }}
  h1 {{ font-size: 1.35rem; margin: 4px 0 6px; line-height: 1.25; }}
  .price {{ font-size: 1.6rem; font-weight: 800; margin: 0; }}
  .ship {{ color: var(--muted); font-size: .9rem; margin: 0 0 14px; }}
  .bigbuy {{ display: flex; align-items: center; justify-content: center; gap: 10px; background: linear-gradient(#2e9a4f, #1f7a3a);
            color: #fff; font-weight: 800; font-size: 1.05rem; text-decoration: none; border-radius: 999px; padding: 12px 18px; min-height: 52px; }}
  .bigbuy img {{ border-radius: 50%; background: #fff; }}
  .bigbuy:hover {{ filter: brightness(1.06); }}
  .bigbuy.sold {{ background: #888; }}
  .note {{ text-align: center; color: var(--muted); font-size: .78rem; margin: 8px 0 0; }}
  h2 {{ font-size: 1rem; margin: 18px 0 6px; }}
  ul {{ margin: 0; padding-left: 20px; }} li {{ margin: 3px 0; }}
  table {{ border-collapse: collapse; width: 100%; font-size: .92rem; }}
  th, td {{ text-align: left; padding: 6px 4px; border-bottom: 1px solid var(--ring); vertical-align: top; }}
  th {{ width: 32%; color: var(--muted); font-weight: 600; }}
  p {{ margin: 0 0 8px; }}
  a {{ color: var(--accent); }}
  footer {{ text-align: center; color: var(--muted); font-size: .76rem; padding: 0 16px 30px; }}
</style>
</head>
<body>
<main>
  <a class="back" href="/">&larr; All products</a>
  <div class="wrap">
    <div>
      <div class="gallery">
        <div class="thumbs">{thumbs}</div>
        <div class="stage" id="stage">
          <img class="main-photo" id="main" src="{photos[0]}" alt="{e(it['name'])}, made by Jay">
          <button type="button" class="nav prev" aria-label="Previous photo"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.5"><path d="M15 5l-7 7 7 7"/></svg></button>
          <button type="button" class="nav next" aria-label="Next photo"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.5"><path d="M9 5l7 7-7 7"/></svg></button>
          <span class="count" id="count">1 / {n_items}</span>
        </div>
      </div>
    </div>
    <div class="info">
      <span class="cat">Handmade by Jay{' · One of a kind' if it.get('one_of_a_kind') else ''}</span>
      <h1>{e(it['name'])}</h1>
      {f'<p class="price">{price}</p>' if price else ''}
      {'' if sold else '<p class="ship">Free shipping in the US</p>'}
      {buy}
      {'' if sold else '<p class="note">Secure checkout by Stripe. Cards, Apple Pay, Google Pay and more.</p>'}
      {sections}
    </div>
  </div>
</main>
<footer>Made and sold by Jay, Charlotte, NC. <a href="/">jaysmarti.com</a></footer>
<script>
  (function () {{
    var tb = Array.prototype.slice.call(document.querySelectorAll('.thumbs button')), cur = 0;
    var main = document.getElementById('main'), count = document.getElementById('count'), stage = document.getElementById('stage');
    function show(i) {{
      cur = (i + tb.length) % tb.length;
      var old = stage.querySelector('iframe'); if (old) old.remove();   // stop the video when leaving it
      var vid = tb[cur].dataset.video;
      if (vid) {{
        var f = document.createElement('iframe');
        f.src = 'https://www.youtube-nocookie.com/embed/' + vid + '?autoplay=1&playsinline=1&rel=0';
        f.title = 'Video'; f.allow = 'autoplay; encrypted-media; picture-in-picture'; f.allowFullscreen = true;
        stage.insertBefore(f, stage.querySelector('.nav'));
        main.style.visibility = 'hidden';
      }} else {{
        main.style.visibility = ''; main.src = tb[cur].dataset.src;
      }}
      count.textContent = (cur + 1) + ' / ' + tb.length;
      tb.forEach(function (x, k) {{ x.classList.toggle('on', k === cur); }});
      var tc = tb[cur].parentNode;   // scroll only the thumbnail list, never the page
      tc.scrollTo({{ top: tb[cur].offsetTop - 60, left: tb[cur].offsetLeft - 60, behavior: 'smooth' }});
    }}
    tb.forEach(function (b, k) {{ b.addEventListener('click', function () {{ show(k); }}); }});
    document.querySelector('.prev').onclick = function () {{ show(cur - 1); }};
    document.querySelector('.next').onclick = function () {{ show(cur + 1); }};
    document.addEventListener('keydown', function (ev) {{ if (ev.key === 'ArrowLeft') show(cur - 1); if (ev.key === 'ArrowRight') show(cur + 1); }});
    var x0 = null;   // swipe on phones
    stage.addEventListener('touchstart', function (ev) {{ x0 = ev.touches[0].clientX; }}, {{ passive: true }});
    stage.addEventListener('touchend', function (ev) {{
      if (x0 === null) return; var dx = ev.changedTouches[0].clientX - x0; x0 = null;
      if (Math.abs(dx) > 40) show(cur + (dx < 0 ? 1 : -1));
    }});
    tb.forEach(function (b) {{ if (b.dataset.src) {{ var im = new Image(); im.src = b.dataset.src; }} }});   // preload so arrows feel instant
  }})();
</script>
<script data-goatcounter="https://jaysmarti.goatcounter.com/count" async src="//gc.zgo.at/count.js"></script>
</body>
</html>
"""
    (ROOT / "handmade").mkdir(exist_ok=True)
    (ROOT / "handmade" / f"{it['id']}.html").write_text(html_, encoding="utf-8")


def walmart_cards():
    """Walmart section (walmart.json): product photo + blue Buy button. An item's own affiliate link if it has one
    (Walmart Creator extension, 'Copy affiliate link'), otherwise my storefront, which tracks the commission itself."""
    w = json.loads((ROOT / "walmart.json").read_text(encoding="utf-8"))
    out = []
    for it in w["items"]:
        link = it.get("link") or w["store"]
        img = f"https://i5.walmartimages.com/{it['img']}?odnHeight=400&odnWidth=400&odnBg=FFFFFF"
        out.append(f"""    <article class="card wm">
      <a class="wmthumb" href="{e(link)}" target="_blank" rel="sponsored noopener" tabindex="-1" aria-hidden="true"><img src="{e(img)}" alt="" loading="lazy" width="400" height="400"></a>
      <div class="body">
        <h3>{e(it['name'])}</h3>
        <a class="buy wmbuy" href="{e(link)}" target="_blank" rel="sponsored noopener" title="Buy on Walmart" aria-label="Buy {e(it['name'])} on Walmart" data-goatcounter-click="Walmart click: {e(it['name'])}" data-goatcounter-title="walmart section"><svg viewBox="0 0 24 24" aria-hidden="true"><use href="#i-walmart"/></svg><span>Buy</span></a>
      </div>
    </article>""")
    return "\n".join(out), w["store"], len(w["items"])


wm_cards, wm_store, wm_n = walmart_cards()
for_sale, sold_cards = my_cards()
tpl = (ROOT / "index.template.html").read_text(encoding="utf-8")
out = tpl.replace("{{COUNT}}", str(len(counted))).replace("{{CHIPS}}", chips).replace(
    "{{CARDS}}", "\n".join(card(p) for p in products)).replace("{{MY_CARDS}}", for_sale).replace("{{SOLD_CARDS}}", sold_cards).replace(
    "{{WALMART_CARDS}}", wm_cards).replace("{{WALMART_STORE}}", e(wm_store)).replace("{{WALMART_COUNT}}", str(wm_n))
assert "{{" not in out
(ROOT / "index.html").write_text(out, encoding="utf-8")
print("index.html:", len(products), "products")


def links_page(store_walmart):
    """jaysmarti.com/links: link-in-bio page. Newest product first, one tap to Amazon.
    Bios use /links?src=yt (tt, ig, fb, gist...) so GoatCounter shows which app sent the visit and the tap."""
    rows = []
    for p in sorted(products, key=lambda p: p["date"], reverse=True):
        v = p["video"]
        rows.append(
            f'<a class="row" href="{e(p["link"])}" target="_blank" rel="sponsored noopener" '
            f'data-n="{e((p["name"] + " " + p.get("video_title", "")).lower())}" '
            f'data-goatcounter-click="Links: {e(p["name"])}">'
            f'<img src="https://i.ytimg.com/vi/{v}/mqdefault.jpg" alt="" loading="lazy" width="64" height="64">'
            f'<span class="t">{e(p["name"])}</span><span class="go">Amazon ›</span></a>')
    tpl = """<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>Jay Smarti - links</title>
<meta name="description" content="Every tool and gadget Jay tested on video, one tap to Amazon.">
<link rel="icon" type="image/png" sizes="48x48" href="/img/logo-48.png">
<link rel="apple-touch-icon" href="/img/logo-180.png">
<style>
  :root { --bg:#e9e0d4; --card:#f4ede4; --hover:#fbf6f0; --text:#2b241e; --muted:#6f6357; --ring:#d8ccbd; --buy:#ffa41c; }
  @media (prefers-color-scheme: dark) { :root { --bg:#1f1a16; --card:#2c2520; --hover:#362e28; --text:#f1e9e0; --muted:#b3a597; --ring:#3d342d; } }
  * { box-sizing: border-box; }
  body { margin:0; background:var(--bg); color:var(--text); font-family:system-ui,-apple-system,"Segoe UI",Roboto,Arial,sans-serif; }
  header { display:flex; align-items:center; gap:14px; padding:18px 20px 8px; flex-wrap:wrap; }
  header img { width:56px; height:56px; border-radius:50%; }
  header h1 { margin:0; font-size:1.35rem; } header p { margin:2px 0 0; color:var(--muted); font-size:.95rem; }
  .top { display:flex; gap:10px; padding:8px 20px; flex-wrap:wrap; }
  #q { flex:1 1 260px; font-size:1.05rem; padding:12px 14px; border-radius:12px; border:1px solid var(--ring); background:var(--card); color:var(--text); }
  .pill { display:inline-flex; align-items:center; padding:12px 16px; border-radius:12px; background:var(--buy); color:#1b1b1b; font-weight:700; text-decoration:none; }
  .pill.alt { background:var(--card); color:var(--text); border:1px solid var(--ring); }
  main { display:grid; grid-template-columns:repeat(auto-fill,minmax(340px,1fr)); gap:10px; padding:10px 20px 20px; }
  .row { display:flex; align-items:center; gap:12px; min-height:76px; padding:6px 14px 6px 6px; border-radius:14px; background:var(--card);
         border:1px solid var(--ring); color:var(--text); text-decoration:none; }
  .row:hover, .row:focus { background:var(--hover); }
  .row img { width:64px; height:64px; object-fit:cover; border-radius:10px; flex:none; }
  .row .t { flex:1; font-weight:600; line-height:1.25; }
  .row .go { flex:none; font-weight:700; color:#1b1b1b; background:var(--buy); padding:8px 10px; border-radius:10px; font-size:.9rem; }
  #none { display:none; padding:0 20px; color:var(--muted); }
  footer { display:flex; flex-wrap:wrap; gap:10px; padding:10px 20px 24px; }
  footer small { flex-basis:100%; color:var(--muted); margin-top:6px; }
  @media (max-width:480px) { main { grid-template-columns:1fr; padding:8px 12px 16px; } header, .top, footer { padding-left:12px; padding-right:12px; } }
</style>
</head>
<body>
<header><img src="/img/logo-180.png" alt="Jay Smarti logo">
  <div><h1>Jay Smarti</h1><p>Tools and gadgets I tested on video. Tap one to see it on Amazon.</p></div></header>
<div class="top">
  <input id="q" type="search" placeholder="Search {{N}} products (jack, router, light...)" aria-label="Search products">
  <a class="pill" href="https://www.amazon.com/shop/jaysmarti?tag=jaysmartibio-20" target="_blank" rel="noopener" data-goatcounter-click="Links: Amazon storefront">All on Amazon</a>
</div>
<main id="list">
{{ROWS}}
</main>
<p id="none">Nothing found. Try another word, or open <a href="/">the full page</a>.</p>
<footer>
  <a class="pill alt" href="/" data-goatcounter-click="Links: full site">Full page with videos</a>
  <a class="pill alt" href="https://www.youtube.com/@jaytechtakes" target="_blank" rel="noopener" data-goatcounter-click="Links: YouTube">YouTube</a>
  <a class="pill alt" href="https://www.tiktok.com/@jaytechtakes" target="_blank" rel="noopener" data-goatcounter-click="Links: TikTok">TikTok</a>
  <a class="pill alt" href="https://www.instagram.com/jaytechtakes/" target="_blank" rel="noopener" data-goatcounter-click="Links: Instagram">Instagram</a>
  <a class="pill alt" href="https://www.instagram.com/jaysmarti/" target="_blank" rel="noopener" data-goatcounter-click="Links: woodworking IG">My woodworking</a>
  {{WALMART}}
  <small>As an Amazon Associate I earn from qualifying purchases. Some products were sent to me for review.</small>
</footer>
<script>
  const src = (new URLSearchParams(location.search).get("src") || "direct").replace(/[^\\w-]/g, "").slice(0, 20);
  window.goatcounter = { path: "/links-" + src };
  document.querySelectorAll("[data-goatcounter-click]").forEach(a => a.dataset.goatcounterTitle = "from " + src);
  const q = document.getElementById("q"), rows = [...document.querySelectorAll(".row")], none = document.getElementById("none");
  q.addEventListener("input", () => {
    const w = q.value.trim().toLowerCase().split(/\\s+/).filter(Boolean); let n = 0;
    rows.forEach(r => { const ok = w.every(x => r.dataset.n.includes(x)); r.style.display = ok ? "" : "none"; n += ok; });
    none.style.display = n ? "none" : "block";
  });
</script>
<script data-goatcounter="https://jaysmarti.goatcounter.com/count" async src="//gc.zgo.at/count.js"></script>
</body>
</html>
"""
    wm = (f'<a class="pill alt" href="{e(store_walmart)}" target="_blank" rel="sponsored noopener" '
          f'data-goatcounter-click="Links: Walmart">Walmart picks</a>') if store_walmart else ""
    page = tpl.replace("{{ROWS}}", "\n".join(rows)).replace("{{N}}", str(len(rows))).replace("{{WALMART}}", wm)
    (ROOT / "links").mkdir(exist_ok=True)
    (ROOT / "links" / "index.html").write_text(page, encoding="utf-8")
    print("links/index.html:", len(rows), "products")


links_page(wm_store)

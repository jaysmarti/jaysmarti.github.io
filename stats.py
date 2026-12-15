"""Plain-English visitor report for jaysmarti.com, from GoatCounter.

    python stats.py            # last 7 days
    python stats.py --days 30

Needs a GoatCounter API key in the user env var GOATCOUNTER_TOKEN
(GoatCounter -> Settings -> API -> New API key, tick "Read statistics").
The key is never printed.
"""
import argparse, datetime as dt, json, os, re, sys, time
from pathlib import Path
import requests

SITE = "https://jaysmarti.goatcounter.com/api/v0"
HERE = Path(__file__).parent

# Old event names used the YouTube id (play-<id>, buy-<id>); map them to product names.
NAMES = {p["video"]: p["name"] for p in json.loads((HERE / "products.json").read_text(encoding="utf-8")) if p.get("video")}

REF_NAMES = [
    (r"^ig$|instagram bio", "Instagram"), (r"^tt$|tiktok bio", "TikTok"), (r"^yt$|youtube channel", "YouTube"),
    (r"^fb$", "Facebook"),
    (r"instagram|^ig$", "Instagram"), (r"tiktok", "TikTok"), (r"youtube|youtu\.be", "YouTube"),
    (r"facebook|fb\.com|^m\.facebook", "Facebook"), (r"google", "Google search"), (r"bing", "Bing search"),
    (r"amazon", "Amazon"), (r"t\.co$|twitter|x\.com", "X / Twitter"), (r"linkedin|lnkd", "LinkedIn"),
]


def get(path, **params):
    tok = os.environ.get("GOATCOUNTER_TOKEN")
    if not tok:
        sys.exit("GOATCOUNTER_TOKEN is not set. See the top of stats.py for how to get one.")
    for _ in range(3):
        r = requests.get(f"{SITE}/{path}", params=params, timeout=30,
                         headers={"Authorization": f"Bearer {tok}", "Content-Type": "application/json"})
        if r.status_code == 429:
            time.sleep(2); continue
        if r.status_code == 401 or r.status_code == 403:
            sys.exit("GoatCounter refused the API key (check it has 'Read statistics').")
        r.raise_for_status()
        return r.json()
    sys.exit("GoatCounter rate limit, try again in a minute.")


def all_rows(path, key, **params):
    """Fetch every row. stats/hits pages with exclude_paths, the other lists with offset."""
    rows = []
    while True:
        extra = {}
        if rows and path == "stats/hits":
            extra["exclude_paths"] = ",".join(str(r["path_id"]) for r in rows)
        elif rows:
            extra["offset"] = len(rows)
        d = get(path, **params, **extra)
        batch = d.get(key) or []
        rows += batch
        if not d.get("more") or not batch:
            return rows


def source_name(raw):
    raw = (raw or "").strip()
    if not raw:
        return "Typed the address / unknown"
    low = raw.lower()
    for pat, name in REF_NAMES:
        if re.search(pat, low):
            return name
    return raw


def product_of(path):
    """'Amazon click: X' / 'Played video: X' / old 'buy-<id>' / 'play-<id>' -> (kind, product)."""
    for prefix, kind in (("Amazon click: ", "buy"), ("Played video: ", "play")):
        if path.startswith(prefix):
            return kind, path[len(prefix):]
    m = re.match(r"(buy|play)-(.+)$", path)
    if m:
        return m.group(1), NAMES.get(m.group(2), m.group(2))
    if path == "click-amazon":
        return "store", "Amazon storefront button"
    return None, path


def line(n, label, width=5):
    return f"  {n:>{width}}  {label}"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--days", type=int, default=7)
    a = ap.parse_args()
    end = dt.date.today()
    start = end - dt.timedelta(days=a.days - 1)
    # Full timestamps: a bare end date means midnight, which would drop today.
    span = dict(start=f"{start.isoformat()}T00:00:00Z",
                end=dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"))

    hits = all_rows("stats/hits", "hits", **span)
    pages = [h for h in hits if not h.get("event")]
    events = [h for h in hits if h.get("event")]
    visits = sum(h.get("count", 0) for h in pages)

    buys, plays, store = {}, {}, 0
    for h in events:
        kind, name = product_of(h.get("path", ""))
        n = h.get("count", 0)
        if kind == "buy":
            buys[name] = buys.get(name, 0) + n
        elif kind == "play":
            plays[name] = plays.get(name, 0) + n
        elif kind == "store":
            store += n

    print(f"\njaysmarti.com  -  {start:%b %d} to {end:%b %d} ({a.days} days)")
    print("=" * 52)
    print(f"Visits to the page:            {visits}")
    total_buy = sum(buys.values()) + store
    rate = f"  ({total_buy / visits:.0%} of visits)" if visits else ""
    print(f"Clicks that went to Amazon:    {total_buy}{rate}")
    print(f"Videos watched with sound:     {sum(plays.values())}")

    # Sources, devices and countries: count page visits only, not button clicks.
    only_visits = dict(span, include_paths=",".join(str(h["path_id"]) for h in pages)) if pages else span
    srcs = {}
    for r in all_rows("stats/toprefs", "stats", **only_visits):
        nm = source_name(r.get("name"))
        srcs[nm] = srcs.get(nm, 0) + r.get("count", 0)
    if srcs:
        print("\nWhere visitors came from")
        for nm, n in sorted(srcs.items(), key=lambda x: -x[1]):
            print(line(n, nm))

    print("\nAmazon clicks (people heading to buy)")
    if store:
        print(line(store, "Storefront button at the top"))
    for nm, n in sorted(buys.items(), key=lambda x: -x[1]):
        print(line(n, nm))
    if not total_buy:
        print("  none yet")

    print("\nVideos watched")
    for nm, n in sorted(plays.items(), key=lambda x: -x[1])[:10]:
        print(line(n, nm))
    if not plays:
        print("  none yet")

    for path, title in (("stats/sizes", "Phone or computer"), ("stats/locations", "Countries")):
        rows = sorted(get(path, **only_visits).get("stats") or [], key=lambda r: -r.get("count", 0))[:5]
        rows = [r for r in rows if r.get("count")]
        if rows:
            print(f"\n{title}")
            merged = {}
            for r in rows:
                nm = r.get("name") or r.get("id") or "unknown"
                nm = {"phone": "Phone", "tablet": "Tablet", "desktop": "Computer", "desktophd": "Computer"}.get(nm.lower(), nm)
                merged[nm] = merged.get(nm, 0) + r["count"]
            for nm, n in sorted(merged.items(), key=lambda x: -x[1]):
                print(line(n, nm))
    print("\nSales: Amazon Associates -> Reports (tag jaysmartibio-20). This only counts clicks.\n")


if __name__ == "__main__":
    main()

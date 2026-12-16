"""Plain-English visitor report for jaysmarti.com, from GoatCounter.

    python stats.py            # last 7 days
    python stats.py --days 30

Needs a GoatCounter API key in the user env var GOATCOUNTER_TOKEN
(GoatCounter -> Settings -> API -> New API key, tick "Read statistics").
Optional: CLARITY_TOKEN (Clarity -> Settings -> Data Export) adds a Clarity section.
Clarity allows 10 calls a day and only covers the last 3 days, so its answer is
cached for an hour. Keys are never printed.
"""
import argparse, datetime as dt, json, os, re, sys, time
from pathlib import Path
import requests, tempfile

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
    clarity_report()
    print("\nSales: Amazon Associates -> Reports (tag jaysmartibio-20). This only counts clicks.\n")


def clarity_report():
    tok = os.environ.get("CLARITY_TOKEN")
    if not tok:
        return
    cache = Path(tempfile.gettempdir()) / "jaysmarti_clarity.json"
    if cache.exists() and time.time() - cache.stat().st_mtime < 3600:
        data = json.loads(cache.read_text(encoding="utf-8"))
    else:
        try:
            r = requests.get("https://www.clarity.ms/export-data/api/v1/project-live-insights",
                             params={"numOfDays": 3}, headers={"Authorization": f"Bearer {tok}"}, timeout=60)
        except requests.RequestException:
            print("\nClarity: no answer (slow or down), try again later."); return
        if r.status_code == 429:
            print("\nClarity: daily limit reached (10 a day), try tomorrow."); return
        if r.status_code != 200:
            print(f"\nClarity: error {r.status_code}"); return
        data = r.json()
        cache.write_text(json.dumps(data), encoding="utf-8")
    m = {x["metricName"]: (x.get("information") or [{}]) for x in data}
    first = lambda k: m.get(k, [{}])[0] if m.get(k) else {}
    t, eng, sc = first("Traffic"), first("EngagementTime"), first("ScrollDepth")
    print("\nMicrosoft Clarity (last 3 days)  -  recordings and heatmaps: clarity.microsoft.com")
    n = t.get("totalSessionCount") or 0
    if not n:
        print("  no visits processed yet (Clarity takes up to 2 hours)"); return
    print(f"  Visits: {n}  from {t.get('distinctUserCount') or 0} different people"
          + (f"  ({t['totalBotSessionCount']} bot visits left out)" if t.get("totalBotSessionCount") else ""))
    secs = lambda v: f"{int(float(v)) // 60} min {int(float(v)) % 60} s" if v not in (None, "") else "?"
    print(f"  Time on page: {secs(eng.get('totalTime'))} on average, actively using it {secs(eng.get('activeTime'))}")
    if sc.get("averageScrollDepth") is not None:
        print(f"  Scrolled down: {float(sc['averageScrollDepth']):.0f}% of the page on average")
    for key, label in (("RageClickCount", "angry repeated taps"), ("DeadClickCount", "taps on something that did nothing"),
                       ("QuickbackClick", "left a link and came straight back")):
        pct = first(key).get("sessionsWithMetricPercentage") or 0
        if pct:
            print(f"  {float(pct):.0f}% of visits had {label}")


if __name__ == "__main__":
    main()

"""Put a script on jaysmarti.com/tele (same storage as the Telegram bot), instantly.

    python tele_push.py "Router sled review" script.txt     # add / replace from a file
    python tele_push.py "Router sled review" - < script.txt # from stdin
    python tele_push.py --delete "Router sled review"
    python tele_push.py --list

Key: TELE_PUSH_KEY user env var (only its hash is in worker.js). Never print it.
"""
import os, sys, requests

BASE = "https://jaysmarti.com/tele"


def key():
    k = os.environ.get("TELE_PUSH_KEY")
    if not k and os.name == "nt":
        import winreg
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, "Environment") as h:
            k = winreg.QueryValueEx(h, "TELE_PUSH_KEY")[0]
    if not k:
        sys.exit("TELE_PUSH_KEY is not set")
    return k


def post(body):
    r = requests.post(f"{BASE}/push", json=body, headers={"x-tele-key": key(), "Accept-Encoding": "gzip"}, timeout=30)
    if r.status_code != 200:
        sys.exit(f"failed: {r.status_code} {r.text[:200]}")
    return r.json()


a = sys.argv[1:]
if a[:1] == ["--list"]:
    r = requests.get(f"{BASE}/scripts", headers={"Accept-Encoding": "gzip"}, timeout=30)   # Python 3.8 requests can't read zstd
    r.encoding = "utf-8"
    print(r.text or "(no scripts)")
elif a[:1] == ["--delete"] and len(a) == 2:
    print(post({"delete": a[1]}))
elif len(a) == 2:
    text = sys.stdin.read() if a[1] == "-" else open(a[1], encoding="utf-8").read()
    print(post({"title": a[0], "text": text}))
else:
    sys.exit(__doc__)

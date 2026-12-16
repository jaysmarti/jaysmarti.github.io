"""Create Stripe Payment Links for the handmade items in shop.json.

    python stripe_shop.py          # create links for items that don't have one yet (for the key's mode)
    python stripe_shop.py --list   # show the links saved in shop_links.json

Key: user env var STRIPE_KEY (sk_test_ = sandbox, rk_live_/sk_live_ = real money). Never printed.
Each link: free US shipping, collects the shipping address and phone, and for one-of-a-kind items
stops accepting payments after 1 sale (so a board can't be sold twice from the site).
Results go to shop_links.json, keyed by mode (test/live) and item id. Not a public file.
"""
import json, os, sys
from pathlib import Path
import requests

HERE = Path(__file__).parent
API = "https://api.stripe.com/v1"
LINKS = HERE / "shop_links.json"


def key():
    k = os.environ.get("STRIPE_KEY") or ""
    if not k:
        import winreg  # VS Code started before the key was saved: read the user env directly
        try:
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER, "Environment") as h:
                k = winreg.QueryValueEx(h, "STRIPE_KEY")[0]
        except OSError:
            sys.exit("STRIPE_KEY is not set.")
    return k


def post(path, data):
    r = requests.post(f"{API}/{path}", data=data, auth=(key(), ""), timeout=30)
    d = r.json()
    if r.status_code >= 400:
        sys.exit(f"Stripe error on {path}: {d.get('error', {}).get('message')}")
    return d


def main():
    mode = "live" if "_live_" in key() else "test"
    saved = json.loads(LINKS.read_text(encoding="utf-8")) if LINKS.exists() else {}
    if "--list" in sys.argv:
        print(json.dumps(saved, indent=1)); return
    saved.setdefault(mode, {})
    ship = saved[mode].get("_free_shipping") or post("shipping_rates", {
        "display_name": "Free shipping (US)", "type": "fixed_amount",
        "fixed_amount[amount]": 0, "fixed_amount[currency]": "usd",
        "delivery_estimate[minimum][unit]": "business_day", "delivery_estimate[minimum][value]": 5,
        "delivery_estimate[maximum][unit]": "business_day", "delivery_estimate[maximum][value]": 10,
    })["id"]
    saved[mode]["_free_shipping"] = ship
    for item in json.loads((HERE / "shop.json").read_text(encoding="utf-8")):
        if item["id"] in saved[mode]:
            print(f"{item['id']}: already has a {mode} link {saved[mode][item['id']]['url']}"); continue
        prod = post("products", {"name": item["name"], "description": item["description"],
                                 "images[0]": item["image"], "shippable": "true"})
        price = post("prices", {"product": prod["id"], "unit_amount": item["price_cents"], "currency": "usd"})
        data = {"line_items[0][price]": price["id"], "line_items[0][quantity]": 1,
                "shipping_address_collection[allowed_countries][0]": "US",
                "shipping_options[0][shipping_rate]": ship,
                "phone_number_collection[enabled]": "true",
                "after_completion[type]": "hosted_confirmation",
                "after_completion[hosted_confirmation][custom_message]":
                    "Thank you! Jay will email you when your order ships."}
        if item.get("one_of_a_kind"):
            data["restrictions[completed_sessions][limit]"] = 1
            data["inactive_message"] = "Sorry, this one-of-a-kind piece has already sold."
        link = post("payment_links", data)
        saved[mode][item["id"]] = {"url": link["url"], "link": link["id"], "price": price["id"], "product": prod["id"]}
        print(f"{item['id']}: {mode} link {link['url']}")
    LINKS.write_text(json.dumps(saved, indent=1), encoding="utf-8")


if __name__ == "__main__":
    main()

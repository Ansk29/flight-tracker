"""
BLR -> IDR (Indore) price tracker, 24 Dec 2026, one-way.
Sends a phone notification (via ntfy.sh, free, no signup) telling you which
price range the cheapest fare is in: <=7000, <=7500, <=8000, <=8500.

Setup:
  pip install requests
  Env vars: SERPAPI_KEY, NTFY_TOPIC (any unique secret name you choose)
"""
import json
import os

import requests

ORIGIN, DESTINATION, DATE = "BLR", "IDR", "2026-12-24"
TIERS = [7000, 7500, 8000, 8500]
STATE_FILE = "last_tier.json"

SERPAPI_KEY = os.environ["SERPAPI_KEY"]
NTFY_TOPIC = os.environ["NTFY_TOPIC"]


def get_lowest_price():
    r = requests.get(
        "https://serpapi.com/search.json",
        params={
            "engine": "google_flights",
            "departure_id": ORIGIN,
            "arrival_id": DESTINATION,
            "outbound_date": DATE,
            "type": 2,
            "currency": "INR",
            "hl": "en",
            "api_key": SERPAPI_KEY,
        },
        timeout=30,
    )
    r.raise_for_status()
    d = r.json()
    flights = d.get("best_flights", []) + d.get("other_flights", [])
    prices = [f["price"] for f in flights if "price" in f]
    return min(prices) if prices else None


def tier_for(price):
    for t in TIERS:
        if price <= t:
            return t
    return None


def range_label(tier):
    i = TIERS.index(tier)
    return f"under Rs {tier}" if i == 0 else f"Rs {TIERS[i-1]}-{tier}"


def send_alert(text):
    requests.post(
        f"https://ntfy.sh/{NTFY_TOPIC}",
        data=text.encode("utf-8"),
        headers={"Title": "Flight price alert", "Priority": "high"},
        timeout=30,
    ).raise_for_status()


def load_last():
    try:
        with open(STATE_FILE) as f:
            return json.load(f).get("tier")
    except Exception:
        return None


def save_last(tier):
    with open(STATE_FILE, "w") as f:
        json.dump({"tier": tier}, f)


if __name__ == "__main__":
    price = get_lowest_price()
    print("Lowest price now:", price)
    if price is None:
        raise SystemExit("No prices found")

    tier = tier_for(price)
    if tier is not None and tier != load_last():
        send_alert(f"BLR to Indore, 24 Dec: Rs {price} (range: {range_label(tier)})")
        print("Alert sent.")
    save_last(tier)

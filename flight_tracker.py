"""
BLR -> IDR (Indore) price tracker, 24 Dec 2026, one-way.
Sends a phone notification (via ntfy.sh, free, no signup) telling you which
price range the cheapest fare is in: <=7000, <=7500, <=8000, <=8500.

Setup:
  pip install requests
  Env vars: SEARCHAPI_KEY (or SERPAPI_KEY), NTFY_TOPIC (any unique secret name you choose)
"""
import json
import os

import requests

ORIGIN, DESTINATION, DATE = "BLR", "IDR", "2026-12-24"
TIERS = [7000, 7500, 8000, 8500]
STATE_FILE = "last_tier.json"
NOTIFY_EVERY_RUN = True  # True = notify with the price on every run; False = only when range changes

API_KEY = os.environ.get("SEARCHAPI_KEY") or os.environ["SERPAPI_KEY"]
NTFY_TOPIC = os.environ["NTFY_TOPIC"]


def get_lowest_price():
    r = requests.get(
        "https://www.searchapi.io/api/v1/search",
        params={
            "engine": "google_flights",
            "flight_type": "one_way",
            "departure_id": ORIGIN,
            "arrival_id": DESTINATION,
            "outbound_date": DATE,
            "currency": "INR",
            "hl": "en",
        },
        headers={"Authorization": f"Bearer {API_KEY}"},
        timeout=60,
    )
    r.raise_for_status()
    d = r.json()

    # SearchApi returns groups of flights; price is at the group level
    prices = []
    for group in d.get("best_flights", []) + d.get("other_flights", []):
        p = group.get("price")
        if isinstance(p, (int, float)):
            prices.append(p)

    if not prices:
        print("No prices found. Response keys:", list(d.keys()))
        # Print a snippet to help debug
        for key in ("best_flights", "other_flights"):
            sample = d.get(key, [])
            if sample:
                print(f"  First {key} entry keys:", list(sample[0].keys()))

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
        raise SystemExit("No prices found — check response debug output above")

    tier = tier_for(price)
    if tier is not None:
        label = f"range: {range_label(tier)}"
    else:
        label = f"above Rs {TIERS[-1]}"

    if NOTIFY_EVERY_RUN:
        send_alert(f"BLR→Indore, 24 Dec: Rs {price} ({label})")
        print("Notification sent.")
    elif tier is not None and tier != load_last():
        send_alert(f"BLR→Indore, 24 Dec: Rs {price} ({label})")
        print("Alert sent (tier changed).")
    else:
        print("No alert (tier unchanged).")

    save_last(tier)

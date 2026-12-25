"""Find waste-related events in transactions: duplicates, price increases, stopped billing.

Reads  data/synthetic/transactions_waste.csv  (run seed_waste.py first)
Writes data/synthetic/events_detected.csv and scores it against ground_truth_events.csv.
"""
import csv
import json
from collections import defaultdict
from datetime import date
from pathlib import Path

from generate_transactions import END_DATE  # the "today" of the synthetic company
from normalizer import VendorMatcher

DATA = Path(__file__).resolve().parent.parent / "data" / "synthetic"
VENDORS_PATH = Path(__file__).resolve().parent.parent / "data" / "vendors.json"

DUPLICATE_WINDOW_DAYS = 5     # same amount again within this many days = duplicate
PRICE_RISE_THRESHOLD = 0.02   # ignore changes smaller than 2%
STOPPED_AFTER_DAYS = 45       # no charge for this long = probably cancelled
MIN_CHARGES = 3               # need some history before judging stopped billing


def find_events(vendor_id, charges, as_of):
    """charges: list of (date, amount). Returns a list of event dicts."""
    charges = sorted(charges)
    events = []

    for (d1, a1), (d2, a2) in zip(charges, charges[1:]):
        gap = (d2 - d1).days
        if a1 == a2 and gap <= DUPLICATE_WINDOW_DAYS:
            events.append({"vendor_id": vendor_id, "event_type": "duplicate_charge",
                           "date": d2.isoformat(), "wasted_inr": a2})
        elif a2 > a1 * (1 + PRICE_RISE_THRESHOLD) and gap > DUPLICATE_WINDOW_DAYS:
            events.append({"vendor_id": vendor_id, "event_type": "price_increase",
                           "date": d2.isoformat(), "wasted_inr": ""})

    last_date = charges[-1][0]
    if len(charges) >= MIN_CHARGES and (as_of - last_date).days > STOPPED_AFTER_DAYS:
        events.append({"vendor_id": vendor_id, "event_type": "stopped_billing",
                       "date": last_date.isoformat(), "wasted_inr": 0})
    return events


def main():
    with open(DATA / "transactions_waste.csv", encoding="utf-8") as f:
        txns = list(csv.DictReader(f))

    matcher = VendorMatcher()
    by_vendor = defaultdict(list)
    for t in txns:
        vendor_id, _, _ = matcher.match(t["description"])
        if vendor_id:
            by_vendor[vendor_id].append((date.fromisoformat(t["date"]), int(t["amount_inr"])))

    detected = []
    for vid, charges in by_vendor.items():
        detected.extend(find_events(vid, charges, END_DATE))
    detected.sort(key=lambda e: (e["event_type"], e["vendor_id"]))

    fields = ["vendor_id", "event_type", "date", "wasted_inr"]
    with open(DATA / "events_detected.csv", "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=fields)
        writer.writeheader()
        writer.writerows(detected)

    print("Detected events:")
    for e in detected:
        print(f"  {e['event_type']:<17} {e['vendor_id']:<18} {e['date']}")

    # Score against the answer key: an event counts if vendor AND type both match
    with open(DATA / "ground_truth_events.csv", encoding="utf-8") as f:
        truth = {(r["vendor_id"], r["event_type"]) for r in csv.DictReader(f)}
    found = {(e["vendor_id"], e["event_type"]) for e in detected}

    print("\nScore vs answer key:")
    for etype in ("duplicate_charge", "price_increase", "stopped_billing"):
        t = {k for k in truth if k[1] == etype}
        d = {k for k in found if k[1] == etype}
        print(f"  {etype:<17} found {len(t & d)}/{len(t)}, false alarms {len(d - t)}")


if __name__ == "__main__":
    main()
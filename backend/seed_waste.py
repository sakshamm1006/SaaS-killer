"""Seed known problems into the synthetic company, and record them as an answer key.

Reads  data/synthetic/transactions.csv + ground_truth_vendors.csv  (left untouched)
Writes data/synthetic/transactions_waste.csv
       data/synthetic/ground_truth_events.csv   <- what the detector should find
"""
import csv
import random
from collections import defaultdict
from datetime import date, timedelta
from pathlib import Path

SEED = 43  # different from the base generator, so the base data never changes
N_DUPLICATES = 2
N_PRICE_INCREASES = 2
N_STOPPED = 2
PRICE_INCREASE_PCT = 0.15
STOP_AFTER_CHARGES = 7  # a stopped subscription keeps only its first 7 charges

DATA = Path(__file__).resolve().parent.parent / "data" / "synthetic"


def read_csv(name):
    with open(DATA / name, encoding="utf-8") as f:
        return list(csv.DictReader(f))


def write_csv(name, fieldnames, rows):
    with open(DATA / name, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(rows)


def main():
    rng = random.Random(SEED)
    txns = read_csv("transactions.csv")
    truth = {r["txn_id"]: r["vendor_id"] for r in read_csv("ground_truth_vendors.csv")}

    by_vendor = defaultdict(list)  # vendor_id -> its rows, in date order
    for t in txns:
        if truth[t["txn_id"]]:
            by_vendor[truth[t["txn_id"]]].append(t)
    for rows in by_vendor.values():
        rows.sort(key=lambda r: r["date"])

    # 6 different vendors, so no vendor gets two problems at once
    chosen = rng.sample(sorted(by_vendor), N_DUPLICATES + N_PRICE_INCREASES + N_STOPPED)
    dup_ids = chosen[:N_DUPLICATES]
    price_ids = chosen[N_DUPLICATES:N_DUPLICATES + N_PRICE_INCREASES]
    stop_ids = chosen[N_DUPLICATES + N_PRICE_INCREASES:]

    events = []
    removed = set()
    extra_rows = []

    for i, vid in enumerate(dup_ids, start=1):
        original = rng.choice(by_vendor[vid][1:-1])  # a mid-year charge
        d = date.fromisoformat(original["date"]) + timedelta(days=rng.randint(1, 3))
        extra_rows.append({**original, "date": d.isoformat(), "txn_id": f"D{i:03d}"})
        events.append({"vendor_id": vid, "event_type": "duplicate_charge",
                       "date": d.isoformat(), "wasted_inr": original["amount_inr"]})

    for vid in price_ids:
        start = rng.randint(4, 8)  # price rises from this charge onward
        rows = by_vendor[vid]
        old = int(rows[0]["amount_inr"])
        new = round(old * (1 + PRICE_INCREASE_PCT))
        for r in rows[start:]:
            r["amount_inr"] = str(new)
        events.append({"vendor_id": vid, "event_type": "price_increase",
                       "date": rows[start]["date"],
                       "wasted_inr": (new - old) * len(rows[start:])})

    for vid in stop_ids:
        rows = by_vendor[vid]
        for r in rows[STOP_AFTER_CHARGES:]:
            removed.add(r["txn_id"])
        events.append({"vendor_id": vid, "event_type": "stopped_billing",
                       "date": rows[STOP_AFTER_CHARGES - 1]["date"], "wasted_inr": 0})

    out = [t for t in txns if t["txn_id"] not in removed] + extra_rows
    out.sort(key=lambda r: (r["date"], r["description"]))

    write_csv("transactions_waste.csv", ["date", "description", "amount_inr", "txn_id"], out)
    write_csv("ground_truth_events.csv", ["vendor_id", "event_type", "date", "wasted_inr"], events)

    print(f"{len(txns)} rows -> {len(out)} rows ({len(extra_rows)} added, {len(removed)} removed)")
    for e in events:
        print(f"  seeded {e['event_type']:<17} {e['vendor_id']:<18} {e['date']}  wasted={e['wasted_inr']}")


if __name__ == "__main__":
    main()
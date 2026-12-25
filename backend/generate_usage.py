"""Generate per-user usage for every per-seat subscription, with some seeded inactive seats.

Reads  data/synthetic/subscriptions_truth.csv  (written by generate_transactions.py)
Writes data/synthetic/usage.csv                 <- what a vendor admin API would return
       data/synthetic/ground_truth_inactive.csv <- the answer key
"""
import csv
import random
from datetime import timedelta
from pathlib import Path

from generate_transactions import END_DATE  # the "today" of the synthetic company

SEED = 44
INACTIVE_DAYS = 30          # a seat unused for MORE than this many days counts as inactive
INACTIVE_SHARES = [0, 0, 0.15, 0.25, 0.40]  # some vendors are clean, some very wasteful

DATA = Path(__file__).resolve().parent.parent / "data" / "synthetic"


def main():
    rng = random.Random(SEED)
    with open(DATA / "subscriptions_truth.csv", encoding="utf-8") as f:
        subs = [s for s in csv.DictReader(f) if s["pricing_model"] == "per_seat"]

    usage, truth = [], []
    for s in subs:
        seats = int(s["seats"])
        n_inactive = round(seats * rng.choice(INACTIVE_SHARES))
        inactive_idx = set(rng.sample(range(seats), n_inactive))

        for i in range(seats):
            email = f"user{i + 1:02d}@acme.in"
            if i in inactive_idx:
                if rng.random() < 0.25:
                    last_active = ""  # never logged in
                else:
                    last_active = (END_DATE - timedelta(days=rng.randint(45, 240))).isoformat()
            elif rng.random() < 0.2:
                # active, but close to the line: a good test of the threshold
                last_active = (END_DATE - timedelta(days=rng.randint(21, 29))).isoformat()
            else:
                last_active = (END_DATE - timedelta(days=rng.randint(0, 14))).isoformat()
            usage.append({"vendor_id": s["vendor_id"], "user_email": email, "last_active": last_active})

        truth.append({"vendor_id": s["vendor_id"], "seats": seats, "inactive_seats": n_inactive})

    for name, fields, rows in [
        ("usage.csv", ["vendor_id", "user_email", "last_active"], usage),
        ("ground_truth_inactive.csv", ["vendor_id", "seats", "inactive_seats"], truth),
    ]:
        with open(DATA / name, "w", newline="", encoding="utf-8") as f:
            writer = csv.DictWriter(f, fieldnames=fields)
            writer.writeheader()
            writer.writerows(rows)

    total_inactive = sum(t["inactive_seats"] for t in truth)
    print(f"{len(usage)} usage rows for {len(subs)} per-seat subscriptions; "
          f"{total_inactive} seats seeded as inactive (> {INACTIVE_DAYS} days)")
    for t in truth:
        print(f"  {t['vendor_id']:<18} seats={t['seats']:<3} inactive={t['inactive_seats']}")


if __name__ == "__main__":
    main()
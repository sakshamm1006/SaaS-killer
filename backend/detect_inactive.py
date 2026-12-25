"""Find inactive seats and put a rupee value on them.

Reads  data/synthetic/usage.csv and subscriptions_detected.csv (run detect_subscriptions.py first)
Writes data/synthetic/inactive_seats_detected.csv and scores it against the answer key.
"""
import csv
from collections import defaultdict
from datetime import date
from pathlib import Path

from generate_transactions import END_DATE  # the "today" of the synthetic company

DATA = Path(__file__).resolve().parent.parent / "data" / "synthetic"
INACTIVE_DAYS = 30
SWEEP = [14, 21, 30, 45, 60]


def is_inactive(last_active, as_of, days):
    """Blank = never used. Otherwise inactive if unused for MORE than `days` days."""
    if not last_active:
        return True
    return (as_of - date.fromisoformat(last_active)).days > days


def count_inactive(users, days):
    return sum(is_inactive(u, END_DATE, days) for u in users)


def main():
    users_by_vendor = defaultdict(list)
    with open(DATA / "usage.csv", encoding="utf-8") as f:
        for r in csv.DictReader(f):
            users_by_vendor[r["vendor_id"]].append(r["last_active"])

    with open(DATA / "subscriptions_detected.csv", encoding="utf-8") as f:
        paid = {r["vendor_id"]: int(r["typical_amount_inr"]) for r in csv.DictReader(f)}

    rows = []
    for vid, users in users_by_vendor.items():
        seats = len(users)
        inactive = count_inactive(users, INACTIVE_DAYS)
        price_per_seat = paid[vid] / seats  # what the bank statement says / seats in use
        rows.append({
            "vendor_id": vid, "seats": seats, "inactive_seats": inactive,
            "monthly_waste_inr": round(inactive * price_per_seat),
            "annual_waste_inr": round(inactive * price_per_seat * 12),
        })
    rows.sort(key=lambda r: -r["annual_waste_inr"])

    fields = ["vendor_id", "seats", "inactive_seats", "monthly_waste_inr", "annual_waste_inr"]
    with open(DATA / "inactive_seats_detected.csv", "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=fields)
        writer.writeheader()
        writer.writerows(rows)

    print(f"Inactive seats (unused > {INACTIVE_DAYS} days or never):")
    print(f"  {'vendor':<18}{'seats':>6}{'inactive':>9}{'per month':>11}{'per year':>11}")
    for r in rows:
        if r["inactive_seats"]:
            print(f"  {r['vendor_id']:<18}{r['seats']:>6}{r['inactive_seats']:>9}"
                  f"{r['monthly_waste_inr']:>11,}{r['annual_waste_inr']:>11,}")
    print(f"  {'TOTAL':<18}{'':>6}{sum(r['inactive_seats'] for r in rows):>9}"
          f"{sum(r['monthly_waste_inr'] for r in rows):>11,}{sum(r['annual_waste_inr'] for r in rows):>11,}")

    # Score against the answer key
    with open(DATA / "ground_truth_inactive.csv", encoding="utf-8") as f:
        truth = {r["vendor_id"]: int(r["inactive_seats"]) for r in csv.DictReader(f)}
    exact = sum(1 for r in rows if r["inactive_seats"] == truth[r["vendor_id"]])
    print(f"\nScore vs answer key: exact seat count for {exact}/{len(truth)} subscriptions; "
          f"{sum(truth.values())} seats seeded, {sum(r['inactive_seats'] for r in rows)} found")

    print("\nWhat if the inactivity rule were different?")
    print(f"  {'days':>5}{'seats flagged':>15}{'exact vendors':>15}")
    for days in SWEEP:
        flagged = sum(count_inactive(u, days) for u in users_by_vendor.values())
        ok = sum(1 for vid, u in users_by_vendor.items() if count_inactive(u, days) == truth[vid])
        print(f"  {days:>5}{flagged:>15}{ok:>12}/{len(truth)}")


if __name__ == "__main__":
    main()
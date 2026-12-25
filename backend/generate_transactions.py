"""Generate one synthetic company's 12 months of bank transactions.

Outputs (in data/synthetic/):
  transactions.csv         -> what the normalizer is allowed to see
  ground_truth_vendors.csv -> the answer key (txn_id -> vendor_id, blank = not SaaS)
  subscriptions_truth.csv  -> plan and seat count of every subscription
"""
import csv
import json
import random
from datetime import date
from pathlib import Path

SEED = 42
END_DATE = date(2026, 11, 30)  # fixed anchor so output never changes with "today"
N_MONTHS = 12
N_VENDORS = 15
MIN_PROJECT_MGMT = 3  # guarantees overlapping tools for the redundancy detector later

ROOT = Path(__file__).resolve().parent.parent
VENDORS_PATH = ROOT / "data" / "vendors.json"
OUT_DIR = ROOT / "data" / "synthetic"

# (description, min_amount, max_amount, how many rows per month)
NOISE_SOURCES = [
    ("OFFICE RENT NEHRU PLACE", 45000, 45000, 1),
    ("SALARY TRANSFER NEFT", 280000, 340000, 1),
    ("BSES RAJDHANI ELECTRICITY BILL", 3000, 6500, 1),
    ("SWIGGY ORDER", 250, 1800, 1),
    ("INDIAN OIL FUEL STATION", 800, 3200, 1),
]


def month_dates(end, n_months, day):
    """Return n_months dates (oldest first), one per month, on the given day."""
    months = []
    for i in range(n_months):
        total = end.year * 12 + (end.month - 1) - i  # step back i months safely
        months.append(date(total // 12, total % 12 + 1, day))
    return sorted(months)


def pick_vendors(vendors, rng):
    pm = [v for v in vendors if v["category"] == "project_mgmt"]
    rest = [v for v in vendors if v["category"] != "project_mgmt"]
    chosen = rng.sample(pm, MIN_PROJECT_MGMT) + rng.sample(rest, N_VENDORS - MIN_PROJECT_MGMT)
    return chosen


def make_subscription_rows(vendors, rng):
    rows = []
    subs = []  # the truth about each subscription (plan, seats), saved for later steps
    for v in pick_vendors(vendors, rng):
        plan = rng.choice(v["plans"])
        seats = 1 if v["pricing_model"] == "flat" else rng.randint(3, 25)
        day = rng.randint(1, 28)  # 28 max -> no February problems
        amount = plan["price_per_seat_inr_monthly"] * seats
        subs.append({
            "vendor_id": v["id"],
            "pricing_model": v["pricing_model"],
            "plan": plan["name"],
            "seats": seats,
            "price_per_seat_inr": plan["price_per_seat_inr_monthly"],
            "billing_day": day,
        })
        for d in month_dates(END_DATE, N_MONTHS, day):
            rows.append({
                "date": d.isoformat(),
                "description": rng.choice(v["aliases"]),
                "amount_inr": amount,
                "vendor_id": v["id"],
            })
    return rows, subs


def make_noise_rows(rng):
    rows = []
    for desc, lo, hi, per_month in NOISE_SOURCES:
        for _ in range(per_month):
            day = rng.randint(1, 28)
            for d in month_dates(END_DATE, N_MONTHS, day):
                rows.append({
                    "date": d.isoformat(),
                    "description": desc,
                    "amount_inr": rng.randint(lo, hi),
                    "vendor_id": "",  # not a SaaS charge
                })
    return rows


def write_csv(path, fieldnames, rows):
    with open(path, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(rows)


def main():
    rng = random.Random(SEED)  # private generator: same seed -> same data, always
    with open(VENDORS_PATH, encoding="utf-8") as f:
        vendors = json.load(f)

    sub_rows, subs = make_subscription_rows(vendors, rng)
    rows = sub_rows + make_noise_rows(rng)
    rows.sort(key=lambda r: (r["date"], r["description"]))
    for i, r in enumerate(rows, start=1):
        r["txn_id"] = f"T{i:04d}"

    OUT_DIR.mkdir(parents=True, exist_ok=True)
    write_csv(OUT_DIR / "transactions.csv",
              ["date", "description", "amount_inr", "txn_id"], rows)
    write_csv(OUT_DIR / "ground_truth_vendors.csv",
              ["txn_id", "vendor_id"], rows)
    write_csv(OUT_DIR / "subscriptions_truth.csv",
              ["vendor_id", "pricing_model", "plan", "seats", "price_per_seat_inr", "billing_day"],
              subs)

    n_saas = sum(1 for r in rows if r["vendor_id"])
    print(f"{len(rows)} transactions written ({n_saas} SaaS, {len(rows) - n_saas} noise)")
    for r in rows[:5]:
        print(r["txn_id"], r["date"], r["description"], r["amount_inr"], r["vendor_id"] or "-")


if __name__ == "__main__":
    main()
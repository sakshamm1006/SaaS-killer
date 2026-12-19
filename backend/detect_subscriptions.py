"""Turn matched transactions into a subscription inventory.

Reads data/synthetic/transactions.csv, matches each row to a vendor (rules only,
no LLM cost), groups by vendor, and works out cadence, typical amount and next renewal.
Writes data/synthetic/subscriptions_detected.csv.
"""
import csv
import json
import statistics
from calendar import monthrange
from collections import defaultdict
from datetime import date, timedelta
from pathlib import Path

from normalizer import VendorMatcher

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data" / "synthetic"
VENDORS_PATH = ROOT / "data" / "vendors.json"

MONTHLY_GAP = (27, 33)   # median days between charges that counts as monthly
ANNUAL_GAP = (355, 375)
MIN_CHARGES = 2          # one charge alone tells us nothing about a pattern


def add_months(d, months):
    """Same day next month(s), clamped to the month's last day (Jan 31 -> Feb 28)."""
    total = d.year * 12 + (d.month - 1) + months
    year, month = total // 12, total % 12 + 1
    return date(year, month, min(d.day, monthrange(year, month)[1]))


def classify_cadence(median_gap):
    if MONTHLY_GAP[0] <= median_gap <= MONTHLY_GAP[1]:
        return "monthly"
    if ANNUAL_GAP[0] <= median_gap <= ANNUAL_GAP[1]:
        return "annual"
    return "irregular"


def estimate_next_renewal(last, cadence, median_gap):
    if cadence == "monthly":
        return add_months(last, 1)
    if cadence == "annual":
        return add_months(last, 12)
    return last + timedelta(days=round(median_gap))


def summarize(vendor, charges):
    """charges: list of (date, amount). Returns one inventory row."""
    charges = sorted(charges)
    dates = [c[0] for c in charges]
    amounts = [c[1] for c in charges]

    row = {
        "vendor_id": vendor["id"],
        "name": vendor["name"],
        "category": vendor["category"],
        "charges": len(charges),
        "first_charge": dates[0].isoformat(),
        "last_charge": dates[-1].isoformat(),
        "typical_amount_inr": int(statistics.median(amounts)),
        "price_changes": len(set(amounts)) - 1,
    }

    if len(charges) < MIN_CHARGES:
        row.update(cadence="one_off", next_renewal_est="", annualized_cost_inr="")
        return row

    gaps = [(b - a).days for a, b in zip(dates, dates[1:])]
    median_gap = statistics.median(gaps)
    cadence = classify_cadence(median_gap)
    row["cadence"] = cadence
    row["next_renewal_est"] = estimate_next_renewal(dates[-1], cadence, median_gap).isoformat()

    typical = row["typical_amount_inr"]
    row["annualized_cost_inr"] = {"monthly": typical * 12, "annual": typical}.get(cadence, "")
    return row


def main():
    with open(VENDORS_PATH, encoding="utf-8") as f:
        vendors = {v["id"]: v for v in json.load(f)}
    with open(DATA / "transactions.csv", encoding="utf-8") as f:
        txns = list(csv.DictReader(f))

    matcher = VendorMatcher()
    by_vendor = defaultdict(list)
    unmatched = 0
    for t in txns:
        vendor_id, _, _ = matcher.match(t["description"])
        if vendor_id is None:
            unmatched += 1
            continue
        by_vendor[vendor_id].append((date.fromisoformat(t["date"]), int(t["amount_inr"])))

    rows = [summarize(vendors[vid], charges) for vid, charges in by_vendor.items()]
    rows.sort(key=lambda r: (r["cadence"] != "monthly", -r["typical_amount_inr"]))

    fields = ["vendor_id", "name", "category", "cadence", "charges", "typical_amount_inr",
              "price_changes", "first_charge", "last_charge", "next_renewal_est",
              "annualized_cost_inr"]
    with open(DATA / "subscriptions_detected.csv", "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=fields)
        writer.writeheader()
        writer.writerows(rows)

    print(f"{len(txns)} transactions: {len(txns) - unmatched} matched to a vendor, {unmatched} not\n")
    print(f"{'vendor':<22}{'cadence':<10}{'n':>3}{'amount':>10}{'chg':>5}  {'next renewal':<13}{'per year':>10}")
    for r in rows:
        print(f"{r['name']:<22}{r['cadence']:<10}{r['charges']:>3}{r['typical_amount_inr']:>10,}"
              f"{r['price_changes']:>5}  {r['next_renewal_est']:<13}{str(r['annualized_cost_inr']):>10}")

    # Check against the answer key: which vendors are truly subscriptions?
    with open(DATA / "ground_truth_vendors.csv", encoding="utf-8") as f:
        true_ids = {r["vendor_id"] for r in csv.DictReader(f) if r["vendor_id"]}
    found = {r["vendor_id"] for r in rows if r["cadence"] in ("monthly", "annual")}
    print(f"\nCheck vs answer key: found {len(found & true_ids)}/{len(true_ids)} real subscriptions, "
          f"{len(found - true_ids)} false, {len(true_ids - found)} missed")


if __name__ == "__main__":
    main()
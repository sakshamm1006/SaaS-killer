"""Combine every detector into one savings report with confidence tiers.

Tier A  recover now   one-time money to claim back (duplicate charges)
Tier B  save yearly   firm, recurring savings (inactive seats)
Tier C  needs review  consolidating overlapping tools (never added to the headline)
Tier D  context       price increases, subscriptions that already stopped billing

Reads the CSVs written by detect_subscriptions / detect_inactive / detect_events /
detect_redundancy. Writes data/synthetic/savings_report.csv.
"""
import csv
from pathlib import Path

from generate_transactions import END_DATE

DATA = Path(__file__).resolve().parent.parent / "data" / "synthetic"


def read_csv(name):
    with open(DATA / name, encoding="utf-8") as f:
        return list(csv.DictReader(f))


def inr(n):
    return f"{int(n):,}"


def main():
    subs = {r["vendor_id"]: r for r in read_csv("subscriptions_detected.csv")}
    inactive = {r["vendor_id"]: r for r in read_csv("inactive_seats_detected.csv")}
    events = read_csv("events_detected.csv")
    redundancy = read_csv("redundancy_detected.csv")

    stopped = {e["vendor_id"] for e in events if e["event_type"] == "stopped_billing"}
    repriced = {e["vendor_id"]: e["date"] for e in events if e["event_type"] == "price_increase"}

    report = []  # rows for the CSV

    # --- Tier A: duplicate charges (one-time) ---------------------------------
    for e in events:
        if e["event_type"] == "duplicate_charge":
            report.append({"tier": "A", "type": "duplicate_charge", "vendor_id": e["vendor_id"],
                           "amount_inr": int(e["wasted_inr"]), "recurring": "no",
                           "note": f"charged twice around {e['date']}; ask for a refund"})

    # --- Tier B: inactive seats (yearly), skipping subscriptions already cancelled
    inactive_annual = {}
    for vid, r in inactive.items():
        if int(r["inactive_seats"]) == 0:
            continue
        if vid in stopped:
            continue  # nothing left to save: it stopped billing
        annual = int(r["annual_waste_inr"])
        inactive_annual[vid] = annual
        note = f"{r['inactive_seats']} of {r['seats']} seats unused for 30+ days"
        if vid in repriced:
            note += f"; price rose after {repriced[vid]}, so this is understated"
        report.append({"tier": "B", "type": "inactive_seats", "vendor_id": vid,
                       "amount_inr": annual, "recurring": "yearly", "note": note})

    # --- Tier C: consolidation, netted against inactive-seat savings -----------
    for r in redundancy:
        if r["annual_saving_inr"] == "" or r["retire"] in stopped or r["keep"] in stopped:
            continue
        full = int(r["annual_saving_inr"])
        extra = max(0, full - inactive_annual.get(r["retire"], 0))  # avoid double counting
        if extra == 0:
            continue
        report.append({"tier": "C", "type": "consolidate", "vendor_id": r["retire"],
                       "amount_inr": extra, "recurring": "yearly",
                       "note": f"move users to {r['keep']}; beyond the inactive-seat saving; "
                               f"migration effort not counted"})

    # --- Tier D: context ------------------------------------------------------
    for e in events:
        if e["event_type"] == "price_increase":
            report.append({"tier": "D", "type": "price_increase", "vendor_id": e["vendor_id"],
                           "amount_inr": "", "recurring": "", "note": f"price went up on {e['date']}; check the contract"})
        elif e["event_type"] == "stopped_billing":
            report.append({"tier": "D", "type": "stopped_billing", "vendor_id": e["vendor_id"],
                           "amount_inr": "", "recurring": "",
                           "note": f"last charge {e['date']}; looks cancelled, excluded from savings"})

    fields = ["tier", "type", "vendor_id", "amount_inr", "recurring", "note"]
    report.sort(key=lambda r: (r["tier"], -(r["amount_inr"] or 0)))
    with open(DATA / "savings_report.csv", "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=fields)
        writer.writeheader()
        writer.writerows(report)

    # --- Print ----------------------------------------------------------------
    def rows(tier):
        return [r for r in report if r["tier"] == tier]

    total_a = sum(r["amount_inr"] for r in rows("A"))
    total_b = sum(r["amount_inr"] for r in rows("B"))
    total_c = sum(r["amount_inr"] for r in rows("C"))
    yearly_spend = sum(int(s["annualized_cost_inr"]) for vid, s in subs.items()
                       if s["annualized_cost_inr"] and vid not in stopped)

    print(f"SAVINGS REPORT  (as of {END_DATE})")
    print(f"Annual SaaS spend still active: {inr(yearly_spend)}\n")

    print(f"A. Recover now (one-time): {inr(total_a)}")
    for r in rows("A"):
        print(f"   {r['vendor_id']:<16}{inr(r['amount_inr']):>10}   {r['note']}")

    print(f"\nB. Save every year (firm): {inr(total_b)}  = {total_b / yearly_spend:.1%} of spend")
    for r in rows("B"):
        print(f"   {r['vendor_id']:<16}{inr(r['amount_inr']):>10}   {r['note']}")

    print(f"\nC. Needs review before acting (not in the headline): up to {inr(total_c)}/year")
    for r in rows("C"):
        print(f"   {r['vendor_id']:<16}{inr(r['amount_inr']):>10}   {r['note']}")

    print("\nD. Context")
    for r in rows("D"):
        print(f"   {r['type']:<16}{r['vendor_id']:<14}{r['note']}")

    print(f"\nHEADLINE: recover {inr(total_a)} now and save {inr(total_b)} per year, "
          f"with up to {inr(total_c)} more per year if tool consolidation is approved.")

    # --- Check against the answer key ----------------------------------------
    truth_events = read_csv("ground_truth_events.csv")
    truth_stopped = {e["vendor_id"] for e in truth_events if e["event_type"] == "stopped_billing"}
    want_a = sum(int(e["wasted_inr"]) for e in truth_events if e["event_type"] == "duplicate_charge")
    price = {r["vendor_id"]: int(r["price_per_seat_inr"]) for r in read_csv("subscriptions_truth.csv")}
    want_b = sum(int(r["inactive_seats"]) * price[r["vendor_id"]] * 12
                 for r in read_csv("ground_truth_inactive.csv")
                 if r["vendor_id"] not in truth_stopped)
    print(f"\nCheck vs answer key: A {'OK' if total_a == want_a else f'MISMATCH (expected {inr(want_a)})'}, "
          f"B {'OK' if total_b == want_b else f'MISMATCH (expected {inr(want_b)})'}")


if __name__ == "__main__":
    main()
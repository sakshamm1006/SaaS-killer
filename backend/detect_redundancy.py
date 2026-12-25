"""Find overlapping tools and estimate what consolidating them could save.

Reads  data/synthetic/subscriptions_detected.csv   (detect_subscriptions.py)
       data/synthetic/inactive_seats_detected.csv  (detect_inactive.py)
Writes data/synthetic/redundancy_detected.csv
"""
import csv
import json
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data" / "synthetic"
VENDORS_PATH = ROOT / "data" / "vendors.json"

# Categories where tools really substitute for each other. Broad categories such as
# dev_tools (an IDE, an API tester and a hosting platform) are NOT in this list.
REDUNDANCY_CATEGORIES = {"project_mgmt", "crm", "storage"}


def read_csv(name):
    with open(DATA / name, encoding="utf-8") as f:
        return list(csv.DictReader(f))


def main():
    with open(VENDORS_PATH, encoding="utf-8") as f:
        vendors = {v["id"]: v for v in json.load(f)}
    seats_info = {r["vendor_id"]: r for r in read_csv("inactive_seats_detected.csv")}

    subs = []
    for r in read_csv("subscriptions_detected.csv"):
        if r["cadence"] != "monthly":
            continue
        s = {"vendor_id": r["vendor_id"], "name": r["name"], "category": r["category"],
             "monthly_cost": int(r["typical_amount_inr"])}
        info = seats_info.get(r["vendor_id"])  # flat-priced tools have no seat data
        if info:
            s["seats"] = int(info["seats"])
            s["active"] = int(info["seats"]) - int(info["inactive_seats"])
            s["per_seat"] = s["monthly_cost"] / s["seats"]
        subs.append(s)

    groups = defaultdict(list)
    for s in subs:
        groups[s["category"]].append(s)

    rows = []
    print("Overlapping tools worth consolidating:")
    for cat, members in sorted(groups.items()):
        if len(members) < 2 or cat not in REDUNDANCY_CATEGORIES:
            continue
        seated = [m for m in members if "per_seat" in m]
        # Keep the tool people actually use most; break ties with the cheaper seat price
        keep = max(seated, key=lambda m: (m["active"], -m["per_seat"]))

        print(f"\n  {cat}: " + ", ".join(m["name"] for m in members))
        print(f"    keep -> {keep['name']} ({keep['active']} active users, "
              f"{keep['per_seat']:,.0f}/seat/month)")
        for m in members:
            if m["vendor_id"] == keep["vendor_id"]:
                continue
            if "per_seat" not in m:
                saving, note = "", "flat-priced: saving not estimated"
            else:
                move_cost = m["active"] * keep["per_seat"]  # put its active users on the kept tool
                saving = round(m["monthly_cost"] - move_cost)
                note = "review: migration effort and feature gaps not counted"
                if saving <= 0:
                    saving, note = 0, "no saving: the kept tool costs more per seat"
            rows.append({"category": cat, "keep": keep["vendor_id"], "retire": m["vendor_id"],
                         "retire_monthly_cost": m["monthly_cost"],
                         "monthly_saving_inr": saving,
                         "annual_saving_inr": saving * 12 if saving != "" else "",
                         "note": note})
            if saving != "":
                print(f"    retire {m['name']:<12} {m['monthly_cost']:>9,}/mo now -> "
                      f"saves ~{saving:>8,}/mo ({saving * 12:,}/yr)  [{note}]")
            else:
                print(f"    retire {m['name']:<12} {m['monthly_cost']:>9,}/mo now -> {note}")

    skipped = [f"{cat}: " + ", ".join(m["name"] for m in members)
               for cat, members in sorted(groups.items())
               if len(members) >= 2 and cat not in REDUNDANCY_CATEGORIES]
    if skipped:
        print("\nShared category but NOT treated as redundant (tools do different jobs):")
        for line in skipped:
            print(f"  {line}")

    fields = ["category", "keep", "retire", "retire_monthly_cost",
              "monthly_saving_inr", "annual_saving_inr", "note"]
    with open(DATA / "redundancy_detected.csv", "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=fields)
        writer.writeheader()
        writer.writerows(rows)

    total = sum(r["annual_saving_inr"] for r in rows if r["annual_saving_inr"] != "")
    print(f"\nPotential saving if all candidates were consolidated: ~{total:,}/year (needs human review)")


if __name__ == "__main__":
    main()
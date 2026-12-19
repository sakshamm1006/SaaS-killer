"""Compare rules-only vs rules+LLM on the hard cases. Run: python evals/eval_hybrid.py"""
import csv
import sys
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "backend"))
from hybrid_matcher import HybridMatcher  # noqa: E402

CASES_PATH = ROOT / "evals" / "hard_cases.csv"


def main():
    rules_only = HybridMatcher(use_llm=False)
    hybrid = HybridMatcher(use_llm=True)

    with open(CASES_PATH, encoding="utf-8") as f:
        cases = list(csv.DictReader(f))

    tot = defaultdict(int)
    ok_rules = defaultdict(int)
    ok_hybrid = defaultdict(int)
    changes = []
    failed_calls = []

    for c in cases:
        expected = c["expected_vendor_id"] or None
        kind = c["kind"]
        r_pred, _, _ = rules_only.match(c["description"])
        h_pred, source, detail = hybrid.match(c["description"])

        tot[kind] += 1
        ok_rules[kind] += r_pred == expected
        ok_hybrid[kind] += h_pred == expected

        if "llm_error" in str(detail):
            failed_calls.append((kind, c["description"], detail))
        elif source == "llm" or (r_pred == expected) != (h_pred == expected):
            verdict = "FIXED" if h_pred == expected else "BROKE"
            changes.append((verdict, kind, c["description"], expected, h_pred, detail))

    print(f"{'kind':<14}{'rules only':>12}{'rules + LLM':>14}")
    for kind in tot:
        print(f"{kind:<14}{ok_rules[kind]:>8}/{tot[kind]:<3}{ok_hybrid[kind]:>10}/{tot[kind]:<3}")
    n, r, h = sum(tot.values()), sum(ok_rules.values()), sum(ok_hybrid.values())
    print(f"{'OVERALL':<14}{r:>8}/{n:<3}{h:>10}/{n:<3}   ({r / n:.0%} -> {h / n:.0%})\n")

    print("LLM decisions that mattered:")
    for verdict, kind, desc, expected, got, detail in changes:
        print(f"  {verdict:<5} [{kind}] '{desc}' expected={expected} got={got} | {detail}")

    if failed_calls:
        print(f"\nWARNING: {len(failed_calls)} rows were NOT judged by the LLM (call failed).")
        print("The score above is not trustworthy until this is 0. Rerun later.")
        for kind, desc, detail in failed_calls:
            print(f"  [{kind}] '{desc}' | {detail}")

    print(f"\nStats: {hybrid.stats}")


if __name__ == "__main__":
    main()
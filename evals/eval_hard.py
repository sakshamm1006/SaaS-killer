"""Run the normalizer on a hand-written set of tricky descriptions.
Run: python evals/eval_hard.py
"""
import csv
import sys
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "backend"))
from normalizer import VendorMatcher  # noqa: E402

CASES_PATH = ROOT / "evals" / "hard_cases.csv"


def main():
    matcher = VendorMatcher()
    with open(CASES_PATH, encoding="utf-8") as f:
        cases = list(csv.DictReader(f))

    totals = defaultdict(int)
    correct = defaultdict(int)
    failures = []

    for c in cases:
        expected = c["expected_vendor_id"] or None  # blank = should abstain
        pred, score, method = matcher.match(c["description"])
        kind = c["kind"]

        totals[kind] += 1
        if pred == expected:
            correct[kind] += 1
        else:
            failures.append((kind, c["description"], expected, pred, round(score), method))

    print("Hard-case results (higher is better)")
    for kind in totals:
        print(f"  {kind:<13}: {correct[kind]}/{totals[kind]} = {correct[kind] / totals[kind]:.0%}")
    all_ok, all_n = sum(correct.values()), sum(totals.values())
    print(f"  {'OVERALL':<13}: {all_ok}/{all_n} = {all_ok / all_n:.0%}\n")

    for kind, desc, expected, pred, score, method in failures:
        print(f"  FAIL [{kind}] '{desc}' expected={expected} got={pred} score={score} via={method}")


if __name__ == "__main__":
    main()
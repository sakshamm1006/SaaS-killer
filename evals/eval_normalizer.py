"""Score the normalizer against the answer key. Run: python evals/eval_normalizer.py [--noisy]"""
import csv
import random
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "backend"))
from normalizer import VendorMatcher  # noqa: E402

DATA = ROOT / "data" / "synthetic"


def add_typo(text, rng):
    """Simulate a messy statement: drop, swap or double one character."""
    if len(text) < 6:
        return text
    i = rng.randint(1, len(text) - 3)
    kind = rng.choice(["drop", "swap", "double"])
    if kind == "drop":
        return text[:i] + text[i + 1:]
    if kind == "swap":
        return text[:i] + text[i + 1] + text[i] + text[i + 2:]
    return text[:i] + text[i] + text[i:]


def main():
    noisy = "--noisy" in sys.argv
    rng = random.Random(7)
    matcher = VendorMatcher()

    with open(DATA / "transactions.csv", encoding="utf-8") as f:
        txns = list(csv.DictReader(f))
    with open(DATA / "ground_truth_vendors.csv", encoding="utf-8") as f:
        truth = {r["txn_id"]: r["vendor_id"] or None for r in csv.DictReader(f)}

    stats = Counter()
    errors = []
    for t in txns:
        desc = add_typo(t["description"], rng) if noisy else t["description"]
        pred, score, method = matcher.match(desc)
        actual = truth[t["txn_id"]]

        if actual is None:
            stats["noise_total"] += 1
            if pred is not None:
                stats["false_positive"] += 1
                errors.append((desc, actual, pred, score, method))
        else:
            stats["saas_total"] += 1
            if pred == actual:
                stats["saas_correct"] += 1
            else:
                errors.append((desc, actual, pred, score, method))

    print(f"Mode: {'NOISY (typos added)' if noisy else 'CLEAN'}")
    print(f"SaaS vendor accuracy : {stats['saas_correct']}/{stats['saas_total']}"
          f" = {stats['saas_correct'] / stats['saas_total']:.1%}")
    print(f"False positives      : {stats['false_positive']}/{stats['noise_total']} noise rows")
    for desc, actual, pred, score, method in errors[:10]:
        print(f"  MISS  '{desc}' expected={actual} got={pred} score={score} via={method}")


if __name__ == "__main__":
    main()
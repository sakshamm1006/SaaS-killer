"""Baseline vendor normalizer: messy statement text -> vendor_id (or None)."""
import json
import re
from pathlib import Path

from rapidfuzz import fuzz, process

VENDORS_PATH = Path(__file__).resolve().parent.parent / "data" / "vendors.json"

# Words that carry no vendor identity on a bank statement
STOP_TOKENS = {
    "INC", "LTD", "LLC", "PVT", "PRIVATE", "LIMITED", "CORP", "CORPORATION",
    "SRO", "BV", "PTY", "OU", "SUBSCRIPTION", "SUBSCR", "STRIPE", "PAYPAL",
    "COM", "WWW",
}
FUZZY_THRESHOLD = 80


def clean(text):
    """'STRIPE*ASANA INC' -> 'ASANA'."""
    text = re.sub(r"[^A-Z0-9]+", " ", text.upper())
    tokens = [t for t in text.split() if t not in STOP_TOKENS]
    return " ".join(tokens)


class VendorMatcher:
    def __init__(self, vendors_path=VENDORS_PATH):
        with open(vendors_path, encoding="utf-8") as f:
            vendors = json.load(f)

        owners = {}  # cleaned alias -> set of vendor ids that use it
        for v in vendors:
            for alias in v["aliases"] + [v["name"]]:
                key = clean(alias)
                if key:
                    owners.setdefault(key, set()).add(v["id"])

        # Keep only aliases that point to exactly ONE vendor; track the rest
        self.index = {k: next(iter(ids)) for k, ids in owners.items() if len(ids) == 1}
        self.ambiguous = {k for k, ids in owners.items() if len(ids) > 1}
        self.keys = list(self.index)

    def match(self, description):
        """Return (vendor_id or None, score, method)."""
        key = clean(description)
        if not key:
            return None, 0, "empty"
        if key in self.index:
            return self.index[key], 100, "exact"
        if key in self.ambiguous:
            return None, 0, "ambiguous"

        best = process.extractOne(key, self.keys, scorer=fuzz.WRatio)
        if best and best[1] >= FUZZY_THRESHOLD:
            return self.index[best[0]], best[1], "fuzzy"
        return None, best[1] if best else 0, "no_match"
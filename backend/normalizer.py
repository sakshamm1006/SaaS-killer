"""Vendor normalizer v2: messy statement text -> vendor_id (or None).

Strategy: clean text -> exact lookup -> fuzzy candidates -> guards.
When unsure, abstain (None). A wrong vendor is worse than "don't know".
"""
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
STOP_LIST = [s for s in STOP_TOKENS if len(s) >= 3]

FUZZY_THRESHOLD = 80   # minimum fuzzy score to consider a candidate
MARGIN = 3             # two different vendors this close -> too risky, abstain
TOKEN_MATCH = 70       # how well each description word must match an alias word
MIN_TOKEN_LEN = 4      # shorter leftover words (NC, OM, PRO) are ignored
STOP_LIKE = 75         # a word this similar to a stop word is a typo'd stop word


def clean(text):
    """'STRIPE*ASANA INC' -> 'ASANA'."""
    text = re.sub(r"[^A-Z0-9]+", " ", text.upper())
    tokens = [t for t in text.split() if t not in STOP_TOKENS]
    return " ".join(tokens)


def is_subsequence(short, long):
    """True if letters of `short` appear in order inside `long` (SW in SOFTWARE)."""
    it = iter(long)
    return all(ch in it for ch in short)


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

        self.index = {k: next(iter(ids)) for k, ids in owners.items() if len(ids) == 1}
        self.ambiguous = {k for k, ids in owners.items() if len(ids) > 1}
        self.keys = list(self.index)

    def _explained(self, key, alias_key):
        """Every meaningful word in the description must be accounted for by the alias.
        This is what rejects 'ASANA YOGA STUDIO': YOGA and STUDIO explain nothing."""
        alias_tokens = alias_key.split()
        for tok in key.split():
            if len(tok) < MIN_TOKEN_LEN:
                continue
            if any(fuzz.ratio(tok, s) >= STOP_LIKE for s in STOP_LIST):
                continue  # a typo'd INC / COM / SUBSCRIPTION
            ok = any(
                fuzz.ratio(tok, a) >= TOKEN_MATCH
                or a.startswith(tok) or tok.startswith(a)
                or (tok[0] == a[0] and is_subsequence(tok, a))  # abbreviations
                for a in alias_tokens
            )
            if not ok:
                return False
        return True

    def match(self, description):
        """Return (vendor_id or None, score, method)."""
        key = clean(description)
        if not key:
            return None, 0, "empty"
        if key in self.index:
            return self.index[key], 100, "exact"
        if key in self.ambiguous:
            return None, 0, "ambiguous"

        results = process.extract(key, self.keys, scorer=fuzz.WRatio, limit=10)
        cands = [(k, s) for k, s, _ in results
                 if s >= FUZZY_THRESHOLD and self._explained(key, k)]
        if not cands:
            best = results[0][1] if results else 0
            return None, best, "no_match"

        top_key, top_score = cands[0]
        # Guard 1: a close runner-up from a different vendor -> abstain
        for k, s in cands[1:]:
            if self.index[k] != self.index[top_key] and top_score - s < MARGIN:
                return None, top_score, "ambiguous"
        # Guard 2: description is LESS specific than the alias ('MICROSOFT' vs
        # 'MICROSOFT TEAMS') -> it could be any product from that company
        if set(key.split()) < set(top_key.split()):
            return None, top_score, "too_generic"

        return self.index[top_key], top_score, "fuzzy"
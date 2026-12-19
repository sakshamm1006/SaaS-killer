"""Hybrid matcher: fast string rules first, LLM only for rows the rules refuse.

The LLM never answers freely. It must pick from a short candidate list (or say
'none'), and its answer is validated before we trust it.
"""
import json
import os
import re
from pathlib import Path

from rapidfuzz import fuzz, process

from llm_client import ask
from normalizer import VendorMatcher, clean

ROOT = Path(__file__).resolve().parent.parent
VENDORS_PATH = ROOT / "data" / "vendors.json"
CACHE_PATH = ROOT / "data" / "llm_cache.json"

PROMPT_VERSION = "v2"   # bump when the prompt changes, so old cached answers are ignored
MAX_CANDIDATES = 5
MIN_CANDIDATE_SCORE = 50

PROMPT = """You map bank-statement lines to software vendors.

Statement line: "{description}"

Candidate vendors (you may ONLY choose from this list):
{candidates}

Rules:
- Answer with a candidate ONLY if the software vendor is the main subject of the line,
  i.e. the line is clearly a payment for that vendor's software or subscription.
- A vendor's name appearing as one word inside a longer business name does NOT count.
  Extra words that describe another kind of business (books, food, studio, furniture,
  cafe, travel and so on) mean the line is NOT a software payment: answer "none".
- Answer "none" if the line is a software company that is not in the list, or a parent
  company name that could mean several of the candidate products.
- Do not guess. When unsure, answer "none".

Examples (using made-up vendors):
- Candidate "acme: Acme Cloud", line "ACME CLOUD SUBSCR" -> acme, high
- Candidate "acme: Acme Cloud", line "ACME BAKERY AND CAFE" -> none, high

Reply with JSON only, no other text:
{{"vendor_id": "<candidate id or none>", "confidence": "high" or "low", "reason": "<max 12 words>"}}"""


class HybridMatcher:
    def __init__(self, use_llm=True):
        self.rules = VendorMatcher()
        self.use_llm = use_llm
        with open(VENDORS_PATH, encoding="utf-8") as f:
            self.names = {v["id"]: v["name"] for v in json.load(f)}
        self.cache = self._load_cache()
        self.stats = {"rules": 0, "llm_calls": 0, "cache_hits": 0, "llm_errors": 0}

    # ---- cache -------------------------------------------------------------
    def _load_cache(self):
        if CACHE_PATH.exists():
            with open(CACHE_PATH, encoding="utf-8") as f:
                return json.load(f)
        return {}

    def _save_cache(self):
        with open(CACHE_PATH, "w", encoding="utf-8") as f:
            json.dump(self.cache, f, indent=2, ensure_ascii=False)

    # ---- candidates --------------------------------------------------------
    def candidates(self, description):
        """Top distinct vendors by fuzzy score. Returns [(vendor_id, score), ...]."""
        key = clean(description)
        results = process.extract(key, self.rules.keys, scorer=fuzz.WRatio, limit=20)
        seen, out = set(), []
        for alias_key, score, _ in results:
            vid = self.rules.index[alias_key]
            if vid not in seen and score >= MIN_CANDIDATE_SCORE:
                seen.add(vid)
                out.append((vid, score))
            if len(out) == MAX_CANDIDATES:
                break
        return out

    # ---- LLM ---------------------------------------------------------------
    @staticmethod
    def _parse(text):
        """Pull the first JSON object out of the reply (models sometimes add fences)."""
        match = re.search(r"\{.*\}", text or "", re.DOTALL)
        if not match:
            return None
        try:
            return json.loads(match.group(0))
        except json.JSONDecodeError:
            return None

    def _ask_llm(self, description, cand_ids):
        cache_key = "|".join([PROMPT_VERSION, os.getenv("GEMINI_MODEL", ""),
                              clean(description), ",".join(cand_ids)])
        if cache_key in self.cache:
            self.stats["cache_hits"] += 1
            return self.cache[cache_key]

        lines = "\n".join(f"- {vid}: {self.names[vid]}" for vid in cand_ids)
        prompt = PROMPT.format(description=description, candidates=lines)
        try:
            reply = ask(prompt)
        except Exception as e:  # an LLM outage must never crash the pipeline
            self.stats["llm_errors"] += 1
            return {"vendor_id": "none", "confidence": "low", "reason": f"llm_error: {type(e).__name__} {getattr(e, 'code', '')}"}

        self.stats["llm_calls"] += 1
        data = self._parse(reply) or {"vendor_id": "none", "confidence": "low", "reason": "unparseable reply"}
        self.cache[cache_key] = data
        self._save_cache()
        return data

    # ---- main entry --------------------------------------------------------
    def match(self, description):
        """Return (vendor_id or None, source, detail). source: rules | llm | abstain."""
        vid, score, method = self.rules.match(description)
        if vid is not None:
            self.stats["rules"] += 1
            return vid, "rules", method

        # 'ambiguous' / 'too_generic' are findings, not failures: the text itself
        # could mean several vendors, so an LLM has no extra information to settle it.
        if method in ("ambiguous", "too_generic"):
            return None, "abstain", method

        if not self.use_llm:
            return None, "abstain", method

        cands = self.candidates(description)
        if not cands:
            return None, "abstain", "no_candidates"

        cand_ids = [c[0] for c in cands]
        data = self._ask_llm(description, cand_ids)
        answer = str(data.get("vendor_id", "none")).strip().lower()
        reason = data.get("reason", "")

        # Validate: must be a real candidate, with high confidence
        if answer in cand_ids and str(data.get("confidence")).lower() == "high":
            return answer, "llm", reason
        return None, "abstain", f"llm said {answer}/{data.get('confidence')}: {reason}"
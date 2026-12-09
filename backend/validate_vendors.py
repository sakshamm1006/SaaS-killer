"""Validate data/vendors.json before anything else is built on top of it."""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from normalizer import clean  # same cleaning the matcher uses

VENDORS_PATH = Path(__file__).resolve().parent.parent / "data" / "vendors.json"

VALID_CATEGORIES = {
    "project_mgmt", "design", "communication", "storage", "dev_tools",
    "crm", "analytics", "hr_finance", "ai_tools", "marketing",
}
VALID_PRICING_MODELS = {"per_seat", "flat"}
REQUIRED_KEYS = {"id", "name", "category", "pricing_model", "aliases", "plans"}
MIN_ALIASES = 3


def validate(vendors):
    errors = []
    seen_ids = set()
    alias_owner = {}  # alias (lowercased) -> vendor id

    for i, v in enumerate(vendors):
        label = v.get("id", f"<entry #{i}>")

        missing = REQUIRED_KEYS - v.keys()
        if missing:
            errors.append(f"{label}: missing keys {sorted(missing)}")
            continue  # can't check the rest safely

        if v["id"] in seen_ids:
            errors.append(f"{label}: duplicate id")
        seen_ids.add(v["id"])

        if v["category"] not in VALID_CATEGORIES:
            errors.append(f"{label}: invalid category '{v['category']}'")

        if v["pricing_model"] not in VALID_PRICING_MODELS:
            errors.append(f"{label}: invalid pricing_model '{v['pricing_model']}'")

        if len(v["aliases"]) < MIN_ALIASES:
            errors.append(f"{label}: needs at least {MIN_ALIASES} aliases, has {len(v['aliases'])}")

        for alias in v["aliases"]:
            key = alias.strip().lower()
            if key in alias_owner and alias_owner[key] != v["id"]:
                errors.append(f"{label}: alias '{alias}' also used by {alias_owner[key]}")
            alias_owner[key] = v["id"]

        if not v["plans"]:
            errors.append(f"{label}: needs at least one plan")
        for plan in v["plans"]:
            price = plan.get("price_per_seat_inr_monthly")
            if not isinstance(price, (int, float)) or price <= 0:
                errors.append(f"{label}: plan '{plan.get('name')}' has invalid price {price!r}")

    errors.extend(check_parent_collisions(vendors))
    return errors


def check_parent_collisions(vendors):
    """An alias must not be just the START of another vendor's alias.
    'ATLASSIAN' (Jira) vs 'ATLASSIAN TRELLO' (Trello) is a parent-company name:
    it could belong to either product, so the matcher can never be sure."""
    errors = []
    cleaned = []  # (vendor_id, alias, cleaned alias tokens)
    for v in vendors:
        for alias in v["aliases"]:
            cleaned.append((v["id"], alias, clean(alias).split()))

    for vid, alias, toks in cleaned:
        if not toks:
            continue
        for other_id, _, other_toks in cleaned:
            if other_id != vid and len(other_toks) > len(toks) and other_toks[:len(toks)] == toks:
                errors.append(
                    f"{vid}: alias '{alias}' is only a prefix of a {other_id} alias "
                    f"('{' '.join(other_toks)}') - parent-company name, too vague"
                )
                break
    return errors


def main():
    with open(VENDORS_PATH, encoding="utf-8") as f:
        vendors = json.load(f)

    errors = validate(vendors)
    if errors:
        print(f"{len(errors)} problem(s) found:")
        for e in errors:
            print(f"  - {e}")
        sys.exit(1)

    print(f"{len(vendors)} vendors OK")


if __name__ == "__main__":
    main()
"""Generate a synthetic contract for every subscription, plus an answer key.

Reads  data/synthetic/subscriptions_truth.csv  and data/vendors.json
Writes data/synthetic/contracts/<vendor_id>.txt   <- the documents the RAG will read
       data/synthetic/contracts_truth.csv         <- the facts hidden inside them
"""
import csv
import json
import random
from datetime import timedelta
from pathlib import Path

from detect_subscriptions import add_months
from generate_transactions import END_DATE

SEED = 45
ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data" / "synthetic"
OUT = DATA / "contracts"

NUM_WORDS = {30: "thirty", 45: "forty-five", 60: "sixty", 90: "ninety"}

# Several ways to say the same thing, so the reader can't just match one sentence
RENEWAL_AUTO = [
    "This Agreement renews automatically for successive terms of {term} months each, unless "
    "either party gives written notice of non-renewal at least {words} ({n}) days before the end "
    "of the then-current term.",
    "The subscription will continue for further {term}-month periods unless the Customer "
    "notifies the Provider at least {n} days prior to the renewal date that it does not wish to renew.",
    "Unless terminated in accordance with Section {cancel_sec}, the term extends automatically "
    "for another {term} months. Notice of non-renewal must be received no later than {n} days "
    "before the current term ends.",
]
RENEWAL_FIXED = [
    "This Agreement continues for an initial term of {term} months and then expires. "
    "It does not renew unless the parties sign a renewal order.",
    "The subscription term is {term} months from the Start Date. At the end of the term, access "
    "ends and no further charges apply unless a new order is agreed in writing.",
]
CANCEL_METHOD = {
    "email": "Notice of cancellation or non-renewal must be sent by email to the Provider's "
             "billing contact. Notice given in any other way is not effective.",
    "portal": "The Customer may cancel through the account portal under Billing, then Cancel Plan. "
              "Cancellation takes effect at the end of the current billing period.",
    "post": "Notice must be given in writing and delivered by registered post to the Provider's "
            "registered office. Email notice is not accepted.",
}
PRICE_CLAUSES = {
    "capped": "On renewal the Provider may increase the fees by no more than {pct}% over the "
              "previous term's fees.",
    "uncapped": "The Provider may change its fees at any time by giving the Customer 30 days' "
                "notice of the new fees.",
    "fixed": "Fees are fixed for the current term. Any change takes effect only at renewal, "
             "with at least 60 days' written notice.",
}
# Clauses that mention days or money but are NOT the answer (they confuse naive search)
DISTRACTORS = {
    "payment": "Invoices are payable within 30 days of the invoice date. Late payments may "
               "attract interest at 1.5% per month.",
    "support": "The Provider will respond to support requests within 2 business days and "
               "aims to resolve critical issues within 5 days.",
    "cure": "Either party may terminate for material breach if the breach is not cured within "
            "30 days of written notice.",
}


def main():
    rng = random.Random(SEED)
    OUT.mkdir(parents=True, exist_ok=True)
    with open(DATA / "subscriptions_truth.csv", encoding="utf-8") as f:
        subs = list(csv.DictReader(f))
    with open(ROOT / "data" / "vendors.json", encoding="utf-8") as f:
        names = {v["id"]: v["name"] for v in json.load(f)}

    truth = []
    for s in subs:
        vid = s["vendor_id"]
        vendor = names[vid]

        # --- decide the hidden facts -----------------------------------------
        monthly = rng.random() < 0.4
        term = 1 if monthly else 12
        auto_renew = True if monthly else rng.random() < 0.75
        notice = 30 if monthly else rng.choice([30, 60, 90])
        method = rng.choice(list(CANCEL_METHOD))
        price_type = rng.choice(list(PRICE_CLAUSES))
        pct = rng.choice([5, 7, 10]) if price_type == "capped" else ""

        start = END_DATE - timedelta(days=rng.randint(200, 650))
        renewal = add_months(start, term)
        while renewal <= END_DATE:
            renewal = add_months(renewal, term)
        deadline = renewal - timedelta(days=notice) if auto_renew else None

        # --- write the clauses, in a random order so section numbers vary -----
        cancel_sec_placeholder = "CANCEL_SEC"
        if auto_renew:
            renewal_text = rng.choice(RENEWAL_AUTO).format(
                term=term, words=NUM_WORDS[notice], n=notice, cancel_sec=cancel_sec_placeholder)
        else:
            renewal_text = rng.choice(RENEWAL_FIXED).format(term=term)

        sections = [
            ("Fees and Payment",
             f"The Customer will pay {s['price_per_seat_inr']} INR per seat per month for "
             f"{s['seats']} seats on the {s['plan']} plan. " + DISTRACTORS["payment"], "fees"),
            ("Term and Renewal", renewal_text, "renewal"),
            ("Cancellation and Termination",
             CANCEL_METHOD[method] + " " + DISTRACTORS["cure"], "cancel"),
            ("Price Changes", PRICE_CLAUSES[price_type].format(pct=pct), "price"),
            ("Support", DISTRACTORS["support"], "support"),
        ]
        rng.shuffle(sections)
        sec_no = {key: i + 2 for i, (_, _, key) in enumerate(sections)}  # 1 = Parties

        lines = [f"{vendor.upper()} SUBSCRIPTION AGREEMENT", "",
                 f"Start Date: {start.strftime('%d %B %Y')}", "",
                 "1. Parties",
                 f"This Agreement is between {vendor} (the Provider) and Acme Technologies Pvt Ltd "
                 f"(the Customer).", ""]
        for i, (title, text, key) in enumerate(sections):
            text = text.replace(cancel_sec_placeholder, str(sec_no["cancel"]))
            lines += [f"{i + 2}. {title}", text, ""]
        lines += [f"{len(sections) + 2}. General",
                  "This Agreement is governed by the laws of India. Disputes are subject to the "
                  "courts of Delhi."]

        (OUT / f"{vid}.txt").write_text("\n".join(lines), encoding="utf-8")

        truth.append({
            "vendor_id": vid, "term_months": term, "auto_renew": auto_renew,
            "notice_days": notice if auto_renew else "",
            "renewal_date": renewal.isoformat(),
            "notice_deadline": deadline.isoformat() if deadline else "",
            "cancellation_method": method, "price_clause": price_type, "price_cap_pct": pct,
            "renewal_section": sec_no["renewal"], "cancel_section": sec_no["cancel"],
            "price_section": sec_no["price"],
        })

    fields = list(truth[0].keys())
    with open(DATA / "contracts_truth.csv", "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=fields)
        writer.writeheader()
        writer.writerows(truth)

    print(f"{len(truth)} contracts written to {OUT}")
    print(f"{'vendor':<18}{'term':>5} {'auto':<6}{'notice':>7}  {'renews':<12}{'cancel by':<12}{'method':<7}{'price':<8}")
    for t in truth:
        print(f"{t['vendor_id']:<18}{t['term_months']:>5} {str(t['auto_renew']):<6}"
              f"{str(t['notice_days']):>7}  {t['renewal_date']:<12}{t['notice_deadline'] or '-':<12}"
              f"{t['cancellation_method']:<7}{t['price_clause']:<8}")


if __name__ == "__main__":
    main()
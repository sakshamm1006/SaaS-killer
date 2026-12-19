# SaaS Killer

> An AI agent that finds the money your company forgot it was spending on software, and only earns when you save.

**Status:** In development (Week 1 of 4). The vendor-matching layer is complete; subscription detection and waste analysis are next.

## The problem

Small and mid-size businesses pay for dozens of SaaS tools with no central view. Seats sit inactive, free trials quietly convert to paid plans, different teams buy overlapping tools, and auto-renewals lock the company in before anyone reviews them. Enterprise spend-management tools exist, but they are built and priced for large companies.

SaaS Killer targets **Indian SMEs**: it reads bank/card statements and invoices (GST, UPI), identifies every software subscription, finds waste, and drafts the fix (cancel, downgrade, remove seats). **A human approves every action. The agent never acts alone.**

Full requirements: [PRD](PRD%20SaaS%20Waste%20Killer.md)

## How it works (target pipeline)

| Stage | What it does | Status |
|---|---|---|
| 1. Ingest | Parse bank statements and invoices | Statements (synthetic): done |
| 2. Normalize | Map messy statement text to a known vendor | **Done** |
| 3. Detect subscriptions | Find recurring charges, cadence, next renewal | In progress |
| 4. Usage and redundancy | Inactive seats, overlapping tools | Planned (Week 2) |
| 5. Contract RAG | Renewal dates, notice periods, with citations | Planned (Week 3) |
| 6. Savings planner | Deterministic rupee calculations | Planned (Week 2) |
| 7. Agent with approval | LangGraph flow, human-in-the-loop, audit log | Planned (Week 3) |
| 8. Dashboard | Spend, waste, renewals, approvals | Planned (Week 4) |

## What's built so far

### Vendor knowledge base
`data/vendors.json` holds 40 SaaS vendors across 10 categories, with messy bank-statement aliases and plan prices (prices verified manually; treat as approximate). `backend/validate_vendors.py` checks it: unique ids, valid categories, enough aliases, no shared aliases, and no **parent-company aliases** (for example a bare "Atlassian" that could mean Jira or Trello).

### Synthetic data with an answer key
There is no real company data yet, so `backend/generate_transactions.py` builds a reproducible fake company: 12 months, 15 subscriptions, 180 SaaS charges plus 60 noise rows (rent, salary and so on). Alongside it writes `ground_truth_vendors.csv`, the answer key the evals score against. The matcher never sees it.

### Hybrid vendor matcher
Messy text goes in; a vendor id, or an honest "I don't know", comes out.

1. **Rules** (`backend/normalizer.py`): text cleaning, exact alias lookup, fuzzy matching with guards that reject lookalikes (`ASANA YOGA STUDIO`) and ambiguous names (`ATLASSIAN`).
2. **LLM fallback** (`backend/hybrid_matcher.py`): only rows the rules found *nothing* for are sent to Gemini. The model can only choose from a short candidate list or answer "none", and its answer is validated. Rows the rules flagged as *ambiguous* are not sent, because the text cannot settle them.
3. **Reliability:** retries with backoff, response caching, and graceful failure (an LLM outage lowers accuracy, it never crashes the pipeline).

## Results

All results are on **synthetic data**, and the hard cases were tuned against the same set they are scored on, so treat them as optimistic. A held-out evaluation is pending.

### Hard cases (35 hand-written tricky descriptions)

Kinds: abbreviations (`GOOG*WORKSPC`), SaaS tools not in the vendor list, ambiguous parent companies, and lookalike non-SaaS businesses.

| Matcher | Abbreviation | Unknown SaaS | Ambiguous | Lookalike | Overall |
|---|---|---|---|---|---|
| Fuzzy matching only | 12/12 | 8/8 | 0/5 | 0/10 | 20/35 (57%) |
| Rules with guards | 11/12 | 8/8 | 5/5 | 10/10 | 34/35 (97%) |
| Rules + LLM, prompt v1 | 12/12 | 8/8 | 5/5 | 9/10 | 34/35 (97%) |
| Rules + LLM, prompt v2 | 12/12 | 8/8 | 4/5 | 10/10 | 34/35 (97%) |
| Rules + LLM, with routing | 12/12 | 8/8 | 5/5 | 10/10 | **35/35 (100%)** |

### Synthetic company (240 transactions: 180 SaaS, 60 non-SaaS)

| Mode | SaaS vendor accuracy | False positives |
|---|---|---|
| Clean | 180/180 (100%) | 0/60 |
| One random typo per description | 180/180 (100%) | 0/60 |

### Early baseline: fuzzy threshold sweep (first matcher, typo mode)

| Fuzzy threshold | SaaS vendor accuracy | False positives (noise rows) |
|---|---|---|
| 88 | 164/180 = 91.1% | 0/60 |
| 85 | 171/180 = 95.0% | 0/60 |
| 82 | 177/180 = 98.3% | 0/60 |
| 80 | 180/180 = 100% | 0/60 |
| 75 | 180/180 = 100% | 0/60 |

This was the first matcher, before the guards and the vendor-file fixes below.

## Key findings

- **The synthetic baseline looked perfect and meant little.** A hand-written hard set dropped the same matcher to 57%.
- **Fuzzy matching accepted lookalikes.** `ASANA YOGA STUDIO` scored 90 against Asana, because partial-match scoring rewards containment. Raising the threshold could not fix it; a "every meaningful word must be explained" guard did.
- **Some failures were data bugs.** Parent-company aliases in the vendor file made `ATLASSIAN` match Jira with 100% confidence. The fix was in the data plus a new validator rule.
- **The LLM helps and can hurt.** It correctly resolved `INTUIT*QBOOKS ONLINE`, but twice overrode correct rule decisions (`NOTION PRESS BOOKS`, `INTUIT INC`). Fixes: a tighter prompt, and routing so the LLM never sees rows the rules found genuinely ambiguous.
- **Failed LLM calls silently inflate scores** if abstaining is the right answer. The eval now flags unjudged rows.

## Setup

Requires Python 3.12 and a Gemini API key with free-tier quota for the model you choose.

```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1          # Windows PowerShell
pip install -r requirements.txt
copy .env.example .env               # then add your key and model name
```

In `.env`, set `GEMINI_API_KEY` and `GEMINI_MODEL`. Pick a model that shows non-zero limits in Google AI Studio. Optionally set `GEMINI_FALLBACK_MODEL`.

## Run it

```powershell
python backend/validate_vendors.py            # check the vendor knowledge base
python backend/generate_transactions.py       # create data/synthetic/ (gitignored)
python evals/eval_normalizer.py               # rules on the synthetic company
python evals/eval_normalizer.py --noisy       # same, with typos added
python evals/eval_hard.py                     # rules on the 35 hard cases
python evals/eval_hybrid.py                   # rules + LLM (needs API key)
python backend/llm_smoke_test.py              # check the LLM connection
```

After editing `data/vendors.json`, always regenerate the synthetic data before running the evals.

## Project structure

```
backend/
  validate_vendors.py       vendor file checks
  generate_transactions.py  synthetic statements + answer key
  normalizer.py             rules-based vendor matcher
  hybrid_matcher.py         rules + LLM fallback, caching, validation
  llm_client.py             Gemini wrapper with retries
  llm_smoke_test.py         connection check
data/
  vendors.json              40-vendor knowledge base
  synthetic/                generated data (not committed)
evals/
  eval_normalizer.py        synthetic company eval
  eval_hard.py              hard-case eval (rules only)
  eval_hybrid.py            rules vs rules + LLM
  hard_cases.csv            35 hand-written cases
```

## Roadmap

- [x] Repo, vendor knowledge base, validator
- [x] Synthetic data generator with ground truth
- [x] Rules-based matcher with guards
- [x] LLM fallback with validation, caching and routing
- [ ] Held-out evaluation set (10 unseen cases)
- [ ] Recurring-charge detector (cadence, next renewal)
- [ ] SaaS vs non-SaaS classifier
- [ ] Seeded waste: inactive seats, duplicates, overlaps
- [ ] Usage checks and savings calculator
- [ ] Contract RAG with citations
- [ ] LangGraph agent with human approval and audit log
- [ ] Dashboard and deployment
- [ ] Pilot with real (anonymized) company data

## Limitations

- All data is synthetic. Real statements are messier, so real-world accuracy is unknown.
- Prices in the vendor file are approximate and will go stale.
- The hard-case results were tuned on the same cases they are scored on. A held-out set is pending.
- This is decision support, not financial or legal advice. Every action requires human approval.
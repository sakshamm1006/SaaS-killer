SaaS Killer
## Results

### Vendor normalizer (baseline: text cleaning + fuzzy matching)

Evaluated on a synthetic company: 240 transactions (180 SaaS charges, 60 non-SaaS noise rows)
with a single random typo added to each description (`--noisy` mode).

| Fuzzy threshold | SaaS vendor accuracy | False positives (noise rows) |
|---|---|---|
| 88 | 164/180 = 91.1% | 0/60 |
| 85 | 171/180 = 95.0% | 0/60 |
| 82 | 177/180 = 98.3% | 0/60 |
| 80 | 180/180 = 100% | 0/60 |
| 75 | 180/180 = 100% | 0/60 |

Clean mode (no typos): 180/180 = 100%, 0/60 false positives.

**Caveat:** These are results on synthetic data with only one typo type and
distinctive noise rows. They show the pipeline works, not how it would
perform on real bank statements. The threshold was tuned and evaluated on
the same generated data, so the best value is likely optimistic.
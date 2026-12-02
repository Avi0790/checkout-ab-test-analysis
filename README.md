# E-Commerce Checkout Funnel & A/B Experimentation Analysis

**Tools:** Python (scipy, statsmodels, pandas) · SQL (DuckDB) · Tableau

An online store tested a streamlined checkout (one form step removed) against the existing flow. This project
checks that the test ran cleanly, measures the conversion lift, makes sure order value didn't drop, and uses the
funnel to find what still loses buyers, especially on mobile.

> **Data note:** the dataset is synthetic. `src/generate_data.py` simulates 120,000 sessions (Sept 2026) with a
> 50/50 split. It is seeded, so every number below can be reproduced.

## Results

| Check | Result |
|---|---|
| Sample-ratio mismatch (chi-square) | p = 0.52, split is clean (59,889 vs 60,111) |
| Conversion, control → treatment | 10.62% → **11.71%** |
| Lift | **+1.09 pts (+10.2% relative)**, 95% CI [+0.73, +1.45] pts |
| Two-proportion z-test | z = 5.99, **p < 0.001** |
| Order value guardrail (Mann-Whitney U) | median $79.50 vs $77.63, p = 0.17, no significant change |
| Lift by device | desktop +10.7%, mobile +8.8%, tablet +18.7% (all p < 0.05) |

**Ship the streamlined checkout.** It lifts conversion on every device without hurting order value.

### Mobile payment latency

- Median payment-page load: **1.41s on mobile** vs 0.86s on desktop.
- 21.5% of mobile checkouts wait more than 2s for the payment page.
- Payment completion on mobile falls from 86.5% (<1s) to 77.0% (3s+).

Next step: roll out to desktop first, then fix mobile payment-page performance (lazy-load the payment SDK,
cache tokenisation) before the full mobile rollout to capture more of the lift.

![Funnel](outputs/figures/funnel_by_variant.png)
![Latency](outputs/figures/latency_vs_completion.png)
![AOV](outputs/figures/aov_distribution.png)

## Project structure

```
data/checkout_sessions.csv     one row per session
sql/
  01_funnel_by_variant.sql     funnel with FIRST_VALUE / LAG step conversion
  02_segment_conversion.sql    CVR by device, traffic source, region
  03_payment_latency.sql       latency bands vs completion (window share)
src/
  generate_data.py             synthetic data generator (seeded)
  run_analysis.py              SRM, z-test, CI, Mann-Whitney U, per-device tests, charts
outputs/                       results tables, summary.json, figures
tableau/                       session extract + dashboard build guide
```

## Run it

```bash
pip install -r requirements.txt
python src/run_analysis.py
```

## Tableau dashboard

`tableau/BUILD_GUIDE.md` has the calculated fields and the dashboard layout (funnel, segment lift by device /
traffic source / region, latency vs completion). Connect Tableau Public to `tableau/checkout_sessions_extract.csv`.

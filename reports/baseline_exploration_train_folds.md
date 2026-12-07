# Baseline exploration on train folds (P17): evidence for the algorithm order

Script: `scripts/explore_baselines_train_folds.py`. These are throwaway prototypes scored with the eval framework on the **three train folds only** (cutoffs 2026-01/02/03-01; all labels < 2026-04-01; D11). Not production code.

Mean over the three folds (relevance = any interaction unless noted):

| Prototype | Recall@5 | Recall@5 (order) | NDCG@5 | Repeat-positive recall | Discovery-positive recall | Coverage@5 |
|---|---|---|---|---|---|---|
| Repeat (user's own frequency) | **0.515** | **0.528** | **0.474** | **0.838** | 0.020 | 0.998 |
| CBF (category profile × popularity) | 0.225 | 0.237 | 0.204 | 0.329 | 0.054 | 0.083 |
| Popularity (30d = 90d = all-time) | 0.223 | 0.235 | 0.183 | 0.295 | 0.102 | 0.014 |
| CF (item-kNN, cosine) | 0.206 | 0.233 | 0.168 | 0.250 | **0.136** | 0.645 |

Paired vs popularity on the March fold (Recall@5): repeat +0.292 [0.273, 0.311]; CBF −0.000 [−0.016, 0.014]; item-kNN −0.010 [−0.024, 0.003].

**[VERIFIED] observations**
1. **Popularity is a stable reference.** The 30-day, 90-day and all-time windows give identical lists in the train period (the head never changes), so the window doesn't matter yet.
2. **Repeat behaviour dominates.** The user's own history more than doubles recall, but it almost never finds new merchants (discovery 0.02).
3. **Category-only CBF ≈ popularity.** Six categories carry little signal. CBF's real job is scoring **cold merchants**, which no history-based model can do.
4. **CF is roughly level with popularity overall** (the CI includes 0), but it is the **best at discovery** (0.136) and covers 65% of the catalog vs 1% for popularity.

**[ASSUMPTION]** The gains will come from combining sources: repeat for known merchants, CF/CBF for discovery and cold merchants. That's the hybrid stage, after the baselines.

## New users and repeats (P18; train folds only)

| Cutoff | Active users in month | New arrivals (no history) | Thin history (< 3 events) | Repeat share of positives (any / order) | Users with only repeat positives | Users with no repeat positive |
|---|---|---|---|---|---|---|
| 2026-01-01 | 1,870 | 7 (0.37%) | 3.3% | 0.568 / 0.594 | 33.7% | 19.9% |
| 2026-02-01 | 1,826 | 8 (0.44%) | 2.4% | 0.587 / 0.616 | 38.1% | 19.9% |
| 2026-03-01 | 1,889 | 5 (0.26%) | 1.9% | 0.594 / 0.626 | 37.3% | 18.4% |

**Discovery-only task** (known merchants excluded from lists; scored on positives new to the user), Recall@5: popularity 0.12 · category CBF 0.06 · item-kNN CF **0.16**.

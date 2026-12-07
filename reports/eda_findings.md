# EDA findings: what the data supports, and what it doesn't

Source: `notebooks/01_eda.ipynb` (executes top to bottom; every number below is produced there). Figures: `reports/figures/`.
Tags: **[V]** verified by a notebook cell · **[A]** assumption, needs confirming · **[R]** evaluation risk.
Driving prompt: P01 (`docs/prompts/PROMPTS.md`).

## 1. Data quality: clean, so trust is earned on the semantics, not the plumbing

| Check | Result |
|---|---|
| Primary keys | `event_id`, `merchant_id`, affinity `(user_id, merchant_id)` all unique **[V]** |
| Duplicates | 0 exact, 0 ignoring `event_id`, 0 same (user, SKU, type) within 60s **[V]** |
| Missing values | Only `order_amount`, and it is empty **iff** `event_type = click` **[V]** |
| Referential integrity | All merchant IDs resolve; all SKUs nest inside their merchant **[V]** |
| Timestamps | One ISO format, no timezone, 2025-06-01 → 2026-05-31, no parse failures **[V]**. Single timezone **[A]** |
| Merchant launches | No event precedes `launch_date` **[V]** |
| `event_id` | Sequenced **by user, not time** (corr with user ≈ 1.0) **[V]**. Never use it as a time order **[R]** |

## 2. Shape of the problem

- **Small and stable.** ~5.1k events/month, ~1.85k active users, ~1.15k ordering users, orders ≈ 35% of events, flat for 12 months **[V]**. Hour/day-of-week are perfectly flat, so the timestamps look synthetic **[A]**, and time-of-day features would learn noise.
- **Sparse but tiny.** 2,493 users × 384 merchants, 2.7% dense **[V]**. Scoring every pair is trivial, so no candidate-generation stage is needed.
- **Strong popularity head.** Top-10 merchants carry ~32% of events, and the same top-5 hold in every month **[V]**. Popularity is a real baseline.
- **Strong repeat behaviour.** An active user touches ~2.4 merchants/month, and **55–60% of monthly (user, merchant) pairs are repeats** **[V]**. Own-history is a strong baseline, so metrics must be split into **repeat vs. discovery** **[R]**.
- **Closed panel.** New users fall to ~0 by 2026 **[V]**. 7 users exist only in the affinity table and need a fallback **[V]**.
- **Clicks are not a funnel.** Only 1% of orders follow a same-merchant click within 24h **[V]**. Treat clicks and orders as related but independent preference signals, with orders weighted higher **[A]**.
- **Cashback rate** is uncorrelated with merchant popularity (r ≈ −0.02) **[V]**. It is a static column, so it may be a current value **[A]**.

## 3. The affinity table is a snapshot from after the end of the log (central finding)

| Evidence | Value |
|---|---|
| Rows per user | Exactly 25 (truncated top-K export) **[V]** |
| Rows with any interaction ever | 34% (the other 66% are "filler") **[V]** |
| Interaction pairs covered | 83%. Coverage rises with event count: 74% of 1-event pairs, 100% of 7+ **[V]** |
| Single-event pairs, P(in table) | ~65–70% for events before **2026-04-02**, **100%** from that day onward (a one-day step) **[V]** |
| Score per event (OLS on monthly counts) | ≈ 0.015 for Jun 2025 – Mar 2026 vs **≈ 0.16 for Apr–May 2026** **[V]** |
| Filler rows | No category-preference signal (corr 0.004), mild popularity bias **[V]**. Padding **[A]** |
| Naïve HitRate@5 of affinity top-5 | 0.76–0.85 Jun–Mar, **0.99 in Apr and May** (honest history baseline: 0.71–0.74) **[V]** |

**Reading:** the table was computed at ≈ 2026-05-31 as "long-term history + last-60-days activity" **[A]**. It contains the answers to any evaluation window inside the log.

**Decision proposed:**
1. **Exclude it from every backtest**, as a feature, a baseline, or a candidate generator. Report it only as a *labelled leaky upper bound* to show the trap **[R]**.
2. Its legitimate use is **production lists for June 2026**, where "today" = 2026-06-01 and the snapshot is available. However, its contribution **cannot be validated offline**, so including it is a reviewed judgement call, not a default.
3. Extract its value honestly by **re-implementing the inferred recipe** (frequency + 60-day recency boost) from interactions with a strict cutoff. This becomes a candidate model that *can* be backtested.
4. Ask the data owner for **point-in-time snapshots** (e.g. as of 2026-04-01 and 2026-05-01).

## 4. Catalog drift at the end of the data

- **24 merchants launched 2026-04-13 → 05-02** **[V]**. Within weeks they took **~20% of May events and orders**, and 39% of May's active users touched one **[V]**. That's why month-to-month popularity rank correlation drops from ~0.85 to ~0.7.
- 16 old merchants were silent in May, all low-volume (11–69 events/yr) **[V]**. No evidence of delisting **[A]**.
- We don't know whether `launch_date` is visible before launch **[A]**. That decides whether a list built on 04-01 may contain an 04-13 launch.
- **Implication:** an honest May evaluation will show every history-based model missing ~20% of the demand. That is a real, reportable failure mode (cold-start merchants), not a bug.

## 5. Leakage register (short)

| # | Risk | Mitigation |
|---|---|---|
| L1 | Affinity snapshot post-dates all cutoffs | Exclude from backtests; production use only after review |
| L2 | Random split | Strict time cutoff; features `< cutoff`, labels in `[cutoff, cutoff+1 month)` |
| L3 | Recommending not-yet-launched merchants | Candidate set filtered by `launch_date` vs cutoff |
| L4 | Global statistics computed on full log | Recompute popularity/priors per fold |
| L5 | `event_id` as time order | Never sort by it |
| L6 | Tuning on the test month | Select on early folds; final month touched once |

## 6. Proposed horizon & split (NOT implemented, awaiting review)

- **Horizon:** 1 calendar month. Lists are generated on the 1st from data strictly before it. This matches the brief ("next month's list computed today"), and monthly grain gives every user enough positives.
- **Primary target:** any interaction (click or order) with the merchant in that month. **Secondary:** order-only (the business outcome, ~40% sparser).
- **Rolling-origin folds:** cutoffs 2026-02-01, 03-01, 04-01 for model selection, then **2026-05-01 → May 2026 as the single held-out test**. Production trains through 05-31 and serves June.
- **Points of comparison:** global trailing popularity · own-history (frequency/recency) · category-aware popularity · (leaky affinity as an upper bound only).
- **Metrics:** HitRate@5, Recall@5, NDCG@5, MAP@5, split by **repeat vs. discovery**, user-activity bucket, and new-merchant demand. Plus catalog coverage.

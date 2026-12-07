# Evaluation framework spec (v0.5, implemented: roadmap step 0)

| Version | Driver | Change |
|---|---|---|
| v0.1 | P01 | 4 rolling folds (EDA). Superseded: C1 |
| v0.2 | P02, P03 | train/val/test by cutoff; metrics; PIT design; affinity analysis |
| v0.3 | P04, P05 | leakage plan per entity (§3); hit definitions with evidence (§4); PIT-defined customer segments (§6); evaluator **never pads**, models blend smoothly (§7); repeat policy recorded (§8); affinity recovery scheduled after hybrid (§10); val/test options (§2) |
| v0.4 | P06 | PIT plan approved. **Val/test data frozen out of analysis and modelling** (§3a, D11). Hit metrics narrowed to *any interaction* + *order* (§4, D8). Segments loosened to fewer, coarser groups to avoid overfitting (§6, D12). Val/test = Option 1 (§2, D10) |

Settled choices are in `docs/decisions.md` (D-numbers). Changes of direction are in `docs/corrections.md`.
| **v0.5** | **Codex review + P07–P10** | Codex fixes adopted (`docs/reviews/codex_review_eval_v0.4_triage.md`). Affinity used nowhere (D5). One time rule for rule-based and supervised models (D13). Expanding training origins from 2025-09-01 (D15). Refit on all eligible months up to April (D14). Live-at-cutoff sensitivity (D16). Roster = users with history before C; new arrivals reported separately (D17). Selection rule committed in advance (D18). **Step 0 built** (§12) |

**Status:** step 0 (eval framework) is implemented and tested. **No models are built.** The next step needs the owner's go-ahead.

> **v0.5 supersedes the following earlier text:**
> - §9.7 leak canary → a synthetic leak fixture (`tests/test_pit.py`)
> - §10 / §11 step 5 (affinity recovery) → FW2, not planned
> - §2 "train cutoffs Jan/Feb/Mar" for the supervised ranker → expanding origins (D15)
> - §7 "cold users served by the prior path" → the roster is known at C; new arrivals get one identical cold list, scored on a separate line (D17)

---

## 1. Task

- At **cutoff `C`** (00:00 on the 1st of a month), using only information available before `C`, emit **K distinct merchants per user**.
- Judge them against the user's events in **`[C, C + H)`**, where `H` = 1 calendar month (D1).
- Merchant launch dates are assumed known in advance (D2). A merchant launching inside the horizon is therefore a legitimate candidate.

## 2. Split (D6) and the val/test mismatch (D10)

| Set | Cutoff(s) | Label window | Used for |
|---|---|---|---|
| Train | 2026-01-01, 02-01, 03-01 | Jan, Feb, Mar | Fitting label-trained models (hybrid ranker); variance read |
| Val | 2026-04-01 | Apr | **All** tuning / model selection |
| Test | 2026-05-01 | May | **Run once**, after everything is frozen |
| Production | 2026-06-01 | (June) | Refit on all history, emit lists |

Rule: a model evaluated at `C` may only be trained on folds whose **label window ends ≤ `C`**.

**Val/test mismatch.** New merchants carry 0% of March events, 6.6% of April's and ~20% of May's. Two ways forward:

| | Option 1 (default) | Option 2 (alternative) |
|---|---|---|
| Val / Test | Apr / May | Mar / Apr + May pooled (per-month lists, user-month metrics) |
| Pro | Val is the only month with *some* new-merchant signal, so cold-start blend weights can be tuned at all | Bigger test (≈2× users, tighter CIs), and it covers both the onset and the peak of the launches |
| Con | Val understates May's cold-start share; one test month | Val (March) has **zero** new merchants, so there's nothing to tune cold-start handling on |

**Decision (D10, P06: "yes let's do the basics well for now"): Option 1.** Option 2 is kept as future work (FW8). The mismatch is reported as a finding, with the cold-merchant slice (§6) shown separately. A distribution-matched validation (upsampling/reweighting new merchants/users) is FW3.

## 3. Leakage prevention, entity by entity

Principle: **one gate** builds everything a model may see; models never receive labels; every statistic is recomputed inside the fold.

```python
@dataclass(frozen=True)
class Snapshot:                     # everything a model may see
    cutoff: pd.Timestamp
    horizon_end: pd.Timestamp
    history: pd.DataFrame           # PIT CRITICAL: event_timestamp < cutoff
    candidates: pd.DataFrame        # PIT CRITICAL: launch_date < horizon_end (D2); no activity-based filter
    users: pd.Index                 # users with history < cutoff  (+ cold users, who get the prior path)

@dataclass(frozen=True)
class Truth:                        # only evaluate() ever receives this
    labels: pd.DataFrame            # PIT CRITICAL: cutoff <= event_timestamp < horizon_end
                                    # per (user, merchant): n_clicks, n_orders, gmv

def build_snapshot(events, merchants, cutoff, horizon) -> tuple[Snapshot, Truth]: ...

class Recommender(Protocol):
    def fit(self, snap: Snapshot) -> None: ...                      # no labels in the signature
    def recommend(self, users, k: int) -> pd.DataFrame: ...          # exactly k distinct candidates per user

def evaluate(recs, truth, snap, relevance="any", ks=(1, 3, 5, 10)) -> Report: ...
```

| Entity | How it could leak | PIT rule | Enforced in | Test |
|---|---|---|---|---|
| **Interactions → features** | Using events at/after `C` | `history = events[ts < C]` (strict `<`) | `build_snapshot` | assert `history.ts.max() < C`; **future-perturbation test** (delete/shuffle all events `≥ C` → recs bit-identical) |
| **Interactions → labels** | Label window overlapping history; a model reading labels | `labels = events[C ≤ ts < C+H]`, kept in `Truth`, passed only to `evaluate` | `build_snapshot`, function signatures | assert `labels.ts.min() ≥ C`; `fit`/`recommend` have no labels argument |
| **Users: who gets a list** | Knowing a user exists *because* they show up in the horizon | Cold users (no history `< C`) get the model's **prior path**, a function of history only and identical for every cold user, so their existence carries no information | `recommend` | test: every cold user's list == prior list |
| **Users: who is evaluated** | Not a model leak, but it defines the population | Evaluable = ≥1 positive in the horizon (evaluator-side only). Never used to filter training data. Excluded counts are reported | `evaluate` | count reconciliation |
| **Users: segments/attributes** | e.g. "whale" defined on full-year spend includes the label month, so whales get more positives by construction | All user attributes and **thresholds** (p90 GMV, activity terciles) are computed from `history` at each `C` | `segments.py` takes `Snapshot` only | segments unchanged under the perturbation test |
| **Merchants: candidate set** | (i) merchants unknown at `C`; (ii) dropping merchants that go silent in the horizon (**survivorship leak**); (iii) restricting to merchants that appear in labels | `candidates = launch_date < C+H` (D2), **no other filter** | `build_snapshot` | assert; candidate set unchanged when horizon events are deleted |
| **Merchants: features** | Popularity/CF vectors from the full log; age measured from "today" | From `history` only; `age = C − launch_date` (negative for pre-announced launches) | `model.fit` | perturbation test |
| **Popularity & every aggregate** (category priors, conversion rates, normalisers, ID→index maps, CF matrices) | Computed once on the full log | Recomputed per fold: `pop_C(m) = Σ w(type)` over events with `C − W ≤ ts < C`; `W` tuned on val | `model.fit(snap)` | unit test: `pop_C` ignores an event injected at `ts = C`; perturbation test |
| **Static attributes** | `category` / `base_cashback_rate` might be post-period values | Assumed static (logged risk); `launch_date` used under D2 | — | documented |
| **External tables** (affinity) | Snapshot newer than `C` | `as_of` registry; the loader **refuses** any table with `as_of ≥ C`. Affinity has `as_of ≈ 2026-06-01` (D5) | `load_external` | unit test: refused at every backtest cutoff. *The perturbation test can't catch this class of leak, so this guard exists separately* |
| **Hybrid training rows** | Training labels overlapping the eval window | Only folds with label end `≤ C_eval` | training loop | assert |
| **Hyper-parameters** | Tuning on test | Tune on val; test run once and logged (timestamp + git hash) | `runs/` log | — |
| **Researcher knowledge** | EDA saw Apr/May (we *know* about the May launch surge, the 60-day window, the stable top-5) | No constants hard-coded from full-log EDA (no hand-picked merchant lists; "60 days" only if val picks it). Acknowledged in the write-up | review rule in `CLAUDE.md` | — |

Lines that enforce the rules above get `# PIT CRITICAL` comments when implemented.

### 3a. Data-access freeze for analysis and modelling (D11)

P06: *"from now on, when you do data analysis and modeling --> freeze out usage using val/test data"*. This protects against the *researcher* leaking val/test knowledge, which the per-fold rules above don't cover.

| Access level | Interactions visible | Who may use it |
|---|---|---|
| `train` (**default**) | `event_timestamp < 2026-04-01` | All exploratory analysis, feature design, model development, unit tests on real data |
| `val` | `< 2026-05-01` | **Only** the evaluation runner, for tuning/selection runs; each run is logged |
| `test` | full log | **Only** the single final run. Needs an explicit unlock (`SHOPBACK_UNLOCK_TEST=1`); the access is logged |

- Enforced in `data.load_all(access=...)`, so a forgotten argument falls back to train-only.
- The affinity export embeds Apr–May information and stays banned (D5).
- `merchants.csv` is static metadata: launch dates inside Apr–May are legitimate under D2, and they are only used through the candidate rule.
- The EDA (`01_eda.ipynb`) predates this rule and saw the full log. It is labelled as pre-freeze exploration. Its full-log findings (e.g. the May launch surge) are not used to set any parameter.

## 4. What counts as a "hit" (relevance definition, D8)

**Decision (P06):** only two hit definitions for now:
- **(a) any interaction**: the headline
- **(b1) order**: always reported next to it

GMV-capture, big-order and weighted gains are future expansion (FW4). The evidence table below is kept as the rationale.

The labels table keeps, per (user, merchant) in the horizon, `n_clicks`, `n_orders` and `gmv`. A relevance function maps that to a gain, so **every option below is computable with no code change**. The question is which one is the headline.

Evidence (train period only, label month = March 2026):

| Option | Evaluable users | Evidence | Proposed role |
|---|---|---|---|
| **a. Any interaction** | **1,889** | A click-only pair-month is followed by an **order** on the same merchant next month **10.8%** of the time, vs **13.5%** after an order month and **0.3%** for a pair with no interaction. Clicks are nearly as strong a preference signal as orders (~36× lift over base) | **Primary** (headline Recall@5, D4) |
| b1. Purchase (≥1 order) | 1,156 | The business outcome, but ~40% fewer evaluable users | **Secondary**, on every table |
| b2. Click only | — | Subset of (a) with weaker business meaning | Not used |
| b3. Big order (amount ≥ p75 of PIT history orders ≈ 46) | 416 | Too sparse to slice; the threshold is arbitrary | Appendix metric |
| c. Weighted click/order score | 1,889 | The weight has no ground truth. Evidence puts click ≈ 0.8× order, so this ≈ (a) | Sensitivity check only: graded NDCG with gains click-only = 1, order = 2 |
| e. Purchase amount | 1,156 | Business value. Top-10% users hold 29% of GMV, so **average per user, don't pool** | **Value metric: GMV-capture@K** = share of a user's horizon order value on recommended merchants |

**Adopted:** (a) headline + (b1). Roles marked "value metric", "appendix" or "sensitivity" in the table above are deferred to FW4.

## 5. Metrics

Per evaluable user `u`, list `L_u` (top-K) and relevant set `R_u` (binary relevance):

| Metric | Definition |
|---|---|
| Recall@K | \|L∩R\| / \|R\|. **Headline: K = 5, relevance (a)** |
| Precision@K | \|L∩R\| / K |
| MRR@K | 1 / rank of first hit, 0 if none |
| NDCG@K | DCG / IDCG, binary gains; IDCG uses min(\|R\|, K) ideal hits |

All five metrics are computed for both hit definitions (a) and (b1). For (b1), evaluable users are those with ≥1 order in the horizon.

- **K ∈ {1, 3, 5, 10}**, so a model must return its top 10. K = 5 is the product constraint.
- **Aggregation:** mean over evaluable users. Uncertainty from a user-level bootstrap (1,000 resamples, 95% CI). Model vs baseline compared with a **paired** bootstrap on per-user deltas.
- **Beyond accuracy:**
  - catalog coverage
  - mean popularity of recommended merchants
  - share of slots on cold merchants
  - share of slots / hits that are repeats (D3)
- **Ceiling:** when \|R\| > K, Recall@K < 1 even for a perfect list. The per-segment ceiling is reported.

**Worked example** (K = 5, list `[A, B, C, D, E]`; verified numerically). These become unit tests:

| User | R | Recall | Precision | Hit | MRR | NDCG |
|---|---|---|---|---|---|---|
| u1 | {B, F} | 0.5 | 0.2 | 1 | 0.5 | 0.3869 |
| u2 | {A, C, E} | 1.0 | 0.6 | 1 | 1.0 | 0.8855 |
| u3 | {G} | 0 | 0 | 0 | 0 | 0 |
| u4 | {} | *excluded* | | | | |
| u5 | {A, B, C, D, E, X, Y} | 0.7143 (ceiling) | 1.0 | 1 | 1.0 | 1.0 |
| **mean u1–u3** | | **0.5** | **0.2667** | **0.6667** | **0.5** | **0.4241** |

## 6. Stratification (where each model fails)

**Loosened in v0.4 (P06: "too many categories, easy to overfit"):** two coarse user dimensions and two positive-level slices. All are computed **at each cutoff from `history` only** (§3). Sizes are evaluable users in March 2026 (C = 2026-03-01, train period), 1,889 in total:

| Dimension | Segment (PIT definition) | n |
|---|---|---|
| User activity | light / medium / heavy (terciles of history events; cut points computed per fold, 10 / 22 at this C) | 436 · 693 · 755 |
| User value | **whale** (top 10% of trailing-90-day GMV, threshold per fold) · buyer (other spenders) · non-buyer (no order in 90 days) | 240 · 1,300 · 344 |
| Positive type | **repeat** (pair seen before C) vs **discovery** | 59% / 41% of positives |
| Merchant side | **cold merchant** (no history at C) vs established | per fold |
| Cold users | No history before C: **counts only**, no metric interpretation | 5 |

**Anti-overfitting rules:**
1. Segments are **diagnostic only**. No per-segment model selection or tuning; the same model is reported on every segment.
2. Definitions are fixed *before* any val results are seen. A segment added later is labelled exploratory.
3. Every segment metric carries a CI. Segments with n < 100 are flagged *not interpretable*.

Finer segments (recency, conversion style/"stringent", loyalist vs explorer, minnow split) are FW6. **Returning vs new users can't be compared on this closed panel** (5 new users of 1,889). That is a finding, and it motivates FW3.

## 7. Handling rules (each becomes a unit test)

| Case | Rule |
|---|---|
| No interactions in the horizon | Gets a list; **excluded** from averages; count reported |
| Cold user (incl. the 7 affinity-only users) | Evaluated. Served by the model's own prior path (the blend below with α = 0), not by evaluator padding |
| **Model returns < K** | **The evaluator does not pad; it raises.** Contract: exactly K distinct candidate merchants. Models must score **every** candidate, so the case can't arise (D7) |
| Positive on a merchant launched inside the horizon | A candidate under D2, so reachable in principle. Reported as the cold-merchant slice |
| Ties | Broken by `merchant_id` ascending |
| Repeat merchants | Allowed (D3); measured (§8) |

**Smooth blend instead of padding (design note for the model stage, D7).** Every model produces a full score over candidates:

`score(u, m) = α_u · personal(u, m) + (1 − α_u) · prior_C(m | u's category mix)`, with `α_u = n_u / (n_u + κ)`

- `n_u` is the user's history size; `κ` is tuned on val.
- Components are rank-normalised to [0, 1].
- The hybrid stage generalises this:
  - CF vs CBF weights shift with **merchant** history size, `β_m = n_m / (n_m + λ)`, so cold merchants lean on CBF.
  - Cold users lean on the prior.
- Thin users and cold merchants are handled **by construction**, not with an ad-hoc fallback.

## 8. Repeat policy (D3)

Repeats are **allowed**, and their effect is **measured** in every report:
- share of list slots that are repeat merchants
- share of hits that are repeats
- recall on discovery positives separately

In code, the flag is `ALLOW_REPEAT_MERCHANTS = True  # DECISION D3, revisit (docs/decisions.md)`. It is revisited in FW5.

## 9. Tests (the framework is "done" only when these pass)

1. Worked example (§5) → exact metric values.
2. Handling rules (§7): exclusion counts, raise on < K, tie-break, cold-user prior path.
3. Gate assertions: history `< C ≤` labels; candidates by `launch_date`; no activity-based candidate filter.
4. **Future-perturbation test** for every model.
5. **Oracle model** (reads `Truth`) hits the ceiling, which validates the metric code end to end.
6. **`as_of` guard** refuses the affinity table at every backtest cutoff.
7. **Leak canary:** the raw affinity table as a "model" scores implausibly high (expected ≈ 0.98 vs ≈ 0.81 on matched pairs). Proves the evaluator can surface leakage.

## 10. Affinity table (D5)

- The raw export is a snapshot as of ≈ 2026-06-01 with a 60-day window from 2026-04-02. It is **excluded from all model building and backtests**.
- A row-level PIT cut still leaks: AUC 0.937 vs 0.711 for the PIT event count; Recall@5 0.982 vs 0.808.
- **Recovering a PIT affinity table** is scheduled as **roadmap step 5, after the baselines and hybrid are in place** (P04):
  1. Fit the recipe at the known `as_of`.
  2. Validate on held-out users.
  3. Freeze it and re-materialise from history at each cutoff.
  4. Evaluate it as a candidate model / hybrid feature under the same PIT tests.
- What we recover is the recipe, not the true historical tables. That rests on the recipe being stable over time (FW1, FW2).

## 11. Roadmap

| Step | Deliverable | Gate to pass before the next step |
|---|---|---|
| **0** | Eval framework: `snapshot.py`, `metrics.py`, `segments.py`, `evaluate.py` + tests (§9) | All tests in §9 pass; you review |
| 1 | **Popularity** baseline (window `W` tuned on val) + **repeat** reference | Perturbation test; val report with CIs and segments |
| 2 | Content-based (category / cashback / merchant-age profile; scores cold merchants) | same |
| 3 | Collaborative filtering (time-decayed item-kNN and/or implicit ALS) | same |
| 4 | Hybrid: smooth blend (§7) → RRF → LightGBM LambdaRank | same + no train/val label overlap |
| 5 | **PIT affinity recipe recovery** (§10) | Held-out-user parity bar met; perturbation test |
| 6 | Single test run (Option 1: test = May, unlocked once per §3a), error analysis, June production lists, write-up | — |

Future work and talking points: `docs/future_work.md`.


## 12. Implementation (step 0): where each rule lives

| Spec item | Code | Test |
|---|---|---|
| Dates, split, flags (single source) | `src/shopback_rec/config.py` | — |
| Val/test freeze D11, `as_of` guard D5 | `data.load_all(access=...)`, `data.load_external` | `tests/test_data_access.py` |
| Gate: history `< C`, labels `[C, C+H)`, roster, candidates D2/D16 | `snapshot.build_snapshot` | `tests/test_snapshot.py` (exact-boundary events) |
| Training rows at their own origin D13/D15 | `snapshot.training_origins`, `build_training_folds` | `tests/test_snapshot.py` |
| Metrics §5 | `metrics.user_metrics` | `tests/test_metrics.py` (worked example, both aggregates) |
| Segments D12 | `segments.py` | `tests/test_segments.py` |
| List contract D7, exclusions D9, slices, diagnostics, paired bootstrap | `evaluate.evaluate`, `paired_compare` | `tests/test_evaluate.py` |
| Future-perturbation test + leak fixture | `pit.assert_future_invariant` | `tests/test_pit.py` |
| Logged runner (least-privilege access) | `runner.run` → `runs/run_log.jsonl` | `tests/test_data_access.py` |
| Sanity bounds (not models) | `sanity.OracleRecommender`, `RandomRecommender` | `tests/test_evaluate.py`, `scripts/eval_smoke.py` |

Lines enforcing time correctness are marked `# PIT CRITICAL`. Run `uv run pytest -q` (48 tests) and `uv run python scripts/eval_smoke.py` (train fold C = 2026-03-01).

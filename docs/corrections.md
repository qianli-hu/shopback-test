# Corrections: changes of direction after discussion

Each entry records: what was proposed (by the AI, or an earlier plan) → the prompt that challenged it (quoted as typed) → what changed and why. Newest last.

---

## C1 · Split jumped to a conclusion → explicit train / val / test (2026-12-06, P02)

- **Before (AI, EDA v0.1):** "Four rolling folds with cutoffs on Feb 1, Mar 1 and Apr 1 for choosing the model, then May 2026 as a single held-out test." Folds were described only as "model selection", with no separate tuning set and no rule for training learned models.
- **Challenge:**
  > you are jumping to conclusions i believe. should we set up trn/val/test? for trn we can have 2 or 3 cutoff and tune the hyper-params on val before going to the final holdout
- **After:**
  - **Train** cutoffs Jan 1 / Feb 1 / Mar 1 (fit + variance read), **Val** Apr 1 (all tuning), **Test** May 1 (touched once), then a production refit at Jun 1.
  - New PIT rule: a learned model evaluated at C may only train on folds whose label window ends ≤ C.
  - The val/test distribution shift (new merchants: 6.6% of Apr vs ~20% of May) is now an explicit discussion point.
  - See `docs/design/eval_framework_proposal.md` §2.
- **Why it matters:** without a separate val month, the test month gets used for tuning by stealth. One "model selection" bucket can't tell fitting apart from selection.

## C2 · Eval framework before any baseline (2026-12-06, P02)

- **Before (AI):** the next step was "build the baselines and the evaluation" together.
- **Challenge:**
  > **eval framework is the most crucial thing, and let's first discuss** — data split, what metrics, and how woudl you eval, and **how would you ensure PIT** before continuing to setting up any baseline
- **After:**
  - The framework is designed and discussed **first**: split, metrics with exact definitions, handling rules for edge users and candidates, and PIT design + tests.
  - It gets built and unit-tested with synthetic hand-checked cases (from `human-input/notes.md`) before any model.
  - No baseline code until the framework is reviewed.

## C3 · Baselines too narrow → popularity first, then a model ladder (2026-12-06, P02)

- **Before (AI):** points of comparison = popularity, own-history (repeat), category-aware popularity; no modelling families planned.
- **Challenge:**
  > baseline too narrow: repeat and popularity are good but let's first focus on one, popularity as it is a common baseline. but also eval on repeat, then let's aim for content-based filtering, collaborative filtering, and a hybrid (rrf or tree--based algo)
- **After:**
  - **Popularity** = the single primary baseline. **Repeat** is evaluated too, both as a reference model and as a slice (repeat vs discovery positives).
  - Model ladder: content-based → collaborative filtering → hybrid (RRF, and LightGBM LambdaRank).
  - Content-based is noted as the only family that can score new merchants.

## C4 · Affinity table: from "exclude" to "re-materialize point-in-time" (2026-12-06, P02 + notes.md)

- **Before (AI, EDA v0.1):** exclude from all backtests; maybe use the raw export in production; "re-implement the inferred recipe" mentioned only in passing.
- **Challenge:**
  > how would you suggest we use it? should we add it as part of soft validation, or should we cut the affinity table into PIT data (for example, if the store first appeared on apr 2026 01, during data separation, we can only include said store of the user cuting by march [...]

  and in `notes.md`: *"finding: 'The affinity table encodes the final 60 days, with a sharp jump on 2026-04-02' --> gimme exact evidence"*.
- **What the test showed** (cutoff 2026-04-01; only pairs seen before the cutoff, only merchants launched before it):
  - Affinity still predicts April at **AUC 0.937 / Recall@5 0.982**, vs **0.711 / 0.808** for the PIT event count.
  - So a row-level PIT cut **does not remove the leak**: the score's *magnitude* encodes April–May activity.
  - Soft labels are also out: filler rows are future negatives by construction.
- **Exact boundary evidence:** last missing single-event pair at 2026-04-01 23:31:39; from 2026-04-02 00:00 essentially all present (2 of 3,500 exceptions). That is a 60-day window ending 2026-05-31.
- **After:**
  - Use the raw table only for a one-off **parity check** (does our replica of its recipe match it as of 2026-06-01?).
  - Use the **replica recomputed at every cutoff from history only** as a feature/candidate source.
  - Add an `as_of` guard so that external snapshots newer than the cutoff are refused.
  - Raw export in production stays the owner's call (A2).

## C6 · Recovering a PIT affinity table becomes an explicit work item (2026-12-06, P03)

- **Before (AI):** "re-implement the inferred recipe" was a side remark (EDA v0.1) and one row of a table (C4).
- **Challenge:**
  > do u suggest that we can invent a recipe that can **backwards engineer the PIT affinity table**? if so, i think we should at least try to recover a affinity table (perhaps we will not use it but it demos our sensibility in understanding PIT and maybe used and expaned later)
- **Confirmed conclusion:** the raw export is a snapshot as of ≈2026-06-01 (60-day window from 2026-04-02), not PIT. It is **excluded from all model building and backtests**.
- **After:** a dedicated step to recover the recipe:
  1. Fit the recipe on the export at its known `as_of`.
  2. Validate it on held-out users.
  3. Freeze it and re-materialize `affinity_pit(C)` from `history < C` for every cutoff.
  4. Treat it as one candidate model / feature, subject to the same PIT tests.
- **Stated limit:** we recover the *recipe*, not the true historical tables. Validity rests on the recipe being stable over time, which can't be proven without real PIT snapshots. That is still the first ask for the data owner.

## C5 · Smaller items from P02 / notes.md

- "Two other things to watch" (`event_id` ordered by user, 7 affinity-only users) → **agreed**, carried into the handling rules.
- Notes asked "any dominating users?". Checked: no. Top-10 users = 1.8% of events and 1.9% of order value; the max is 124 events/user. Added to EDA.
- Metrics list from notes (MRR@K, Recall@K, Precision@K, NDCG@K) adopted, plus HitRate@5, with exact definitions and edge-case rules.

## C7 · Evaluator padding → smooth blend inside the models (2026-12-06, P04)

- **Before (AI, spec v0.2):** "Model returns < 5 candidates → Pad with the popularity list".
- **Challenge:**
  > edge cases: Fewer than 5 candidates   | Pad with popular merchants ==> i do not agree. perhaps we can use a smoother blend between CB/CF/popularity, so keep this in mind and in planning
- **After (D7):**
  - The evaluator never pads, and it raises if a list has < K items.
  - Every model scores **all** candidates through a shrinkage blend, `α_u·personal + (1−α_u)·PIT prior` with `α_u = n_u/(n_u+κ)`. The hybrid extends it with merchant-side shrinkage, so cold merchants lean on CBF.
  - Thin users and cold merchants are handled by construction (spec §7).

## C8 · PIT made explicit for every entity, not just events (2026-12-06, P04)

- **Before (AI, v0.2):** PIT was described mainly as an event-time cutoff plus a perturbation test.
- **Challenge:**
  > gimme how are you planning to ensure that no **leaky data** will be used. for example, how are we avoiding using PIT users, merchants, and their interactions? another example: popularity later also needs to be PIT
- **After:** a per-entity leakage table (spec §3) covering:
  - users (who gets a list, who is evaluated, segment thresholds)
  - merchants (candidate set with no survivorship filter, PIT features)
  - every aggregate, popularity included (recomputed per fold, trailing window ending at `C`)
  - external tables (`as_of` guard)
  - hybrid training rows, hyper-parameters
  - researcher knowledge from full-log EDA

  New explicit risks named:
  - **survivorship leak:** dropping merchants that go silent in the horizon
  - **segment leak:** defining "whale" on full-year spend

## C9 · "Hit" broadened from binary any/order to evidence-based options (2026-12-06, P04)

- **Before (AI, v0.2):** primary = any interaction, secondary = order; no value-aware option.
- **Challenge:**
  > how do you suggest we define a hit? a hit can be: a. any interaction b. any click, or hit is purely abobut purchases. or we can use cutoff threshold (>k amount counts as big hit) c. a weighted score between # click and hit e. or purchase amounts in total
- **After:**
  - All options are computable from one labels table.
  - Evidence (train period only): click-only months precede next-month orders at 10.8% vs 13.5% for order months vs 0.3% base, and the options leave very different numbers of evaluable users (1,889 / 1,156 / 416).
  - Proposal: (a) as headline, alongside (b1), with GMV-capture@K as the value metric; (b3) and (c) as sensitivity checks. D8 is pending the owner's sign-off.

## C10 · Stratification by customer type, defined point-in-time (2026-12-06, P04)

- **Before (AI, v0.2):** slices = repeat/discovery, activity tercile, cold users, new merchants, category.
- **Challenge:**
  > to facilitate identifying model weakness, need perhaps to distinguish between: a. returning users and new users  b. whales,  minions , stringent customers etcetc
- **After:**
  - Segments by lifecycle, recency, value (whale / mid / minnow / non-buyer), conversion style (converter / stringent / browser), breadth and activity. All are computed from history at each cutoff, with sizes checked on March 2026.
  - Finding: new users number **5 of 1,889**, so the returning-vs-new comparison is not interpretable on this closed panel. Segments with n < 100 are flagged.

## C11 · Affinity recovery scheduled after the baselines and hybrid (2026-12-06, P04)

- **Challenge:**
  > note this as a step that we can build after setting up proper baseline + hybrid models
- **After:** roadmap step 5 (spec §10–11), after popularity → CBF → CF → hybrid.

## C12 · Val/test mismatch: two options recorded, upsampling as future work (2026-12-06, P05)

- **Before (AI):** recommended keeping val = Apr / test = May and reporting the mismatch.
- **Challenge:**
  > 2 ways to go ahead: 1. like you suggest 2. or blend apr + may together keep a note for future work and include [...] data upsampling to inlcude more new merchants/users to match future distribution
- **After:**
  - D10: Option 1 by default; Option 2 (val Mar, test Apr+May pooled) recorded, and the choice is fixed before the first test run.
  - Distribution-matched validation via upsampling/reweighting is FW3 (`docs/future_work.md`).

## C13 · Segments loosened to avoid overfitting (2026-12-06, P06)

- **Before (AI, spec v0.3):** 6 user dimensions (lifecycle, recency, value with 4 levels, conversion style, breadth, activity) plus positive/merchant slices.
- **Challenge:**
  > Segments. --> perhaps need "loosing" somewhat as there are too many categories, easy to overfit
- **After (D12):**
  - 2 coarse user dimensions: activity terciles, and value (whale / buyer / non-buyer).
  - 2 positive-level slices: repeat vs discovery, cold vs established merchant.
  - Segments are diagnostic only (no per-segment tuning) and fixed before val results are seen. Finer segments go to FW6.

## C14 · Val/test data frozen out of analysis and modelling (2026-12-06, P06)

- **Before (AI):** the per-fold PIT rules protect *models*, but my own analyses kept reading the full log. Two examples:
  - the EDA
  - the PIT-cut affinity test in P02, which used April labels
- **Challenge:**
  > **from now on, when you do data analysis and modeling** --> freeze out usage using val/test data
- **After (D11):**
  - Data access defaults to **train only** (events < 2026-04-01).
  - Val is reachable only through the logged evaluation runner; test only through an explicit one-time unlock (spec §3a).
  - The EDA is labelled pre-freeze exploration, and its full-log findings set no parameters.

## C15 · Hit metrics narrowed to two (2026-12-06, P06)

- **Before (AI, v0.3):** headline (a) + (b1), plus GMV-capture@K, with big-order / weighted gains as sensitivity checks.
- **Challenge:**
  > for "counting as a hit" --> now focus and include only headline and order as hit metrics. note future expansion in docs
- **After (D8):** only (a) any interaction and (b1) order. The rest is FW4.

## C16 · External review (Codex) findings accepted into the plan (2026-12-06, review of spec v0.4)

- **Source:** `docs/reviews/codex_review_eval_v0.4.md`, triaged in `docs/reviews/codex_review_eval_v0.4_triage.md`.
- **Fixes adopted:**
  - **C-3:** the leak canary that ran the affinity table through the evaluator contradicted D5 and D11 → replaced by a synthetic leak fixture. Affinity recipe recovery needs Apr–May data, which breaks the freeze → removed from the roadmap.
  - **C-4:** hybrid training rows could carry their own labels → per-row origin features (D13).
- **Pushed back:** "catalog availability" as critical (it's owner decision D2); "March evidence used April" (the analysis only used data < 2026-04-01).

## C17 · Affinity table out of the current evaluation entirely (2026-12-06, P07)

- **Before (AI, spec v0.3–v0.4):** affinity excluded from models, but still used in (i) a leak-canary test and (ii) roadmap step 5 (recipe recovery).
- **Challenge:**
  > confirm if we have decided not using affinity table for current eval (later after PIT fix we can use them, but they are not planned)
- **After (D5 amended):** affinity is used nowhere in the current evaluation. Recovery is FW2, not planned.

## C18 · Rule-based vs supervised models under one time rule (2026-12-06, P07)

- **Before (AI, spec v0.4):** "a model evaluated at C may only train on folds whose label window ends ≤ C". This was stated once for all models, and it didn't say *when* each training row's features are computed.
- **Challenge:**
  > perhaps you also need to distinguish between rule-based models and later ML-based models. if the cutoff is at Jan 2026, we cannot use Jan's data at all either for rule or tree(or rrf) based algorithm because that would be unfair
- **After (D13):** one rule for every model: a list made at `C` uses no event ≥ `C`. Two concrete recipes:
  - **rule-based** (stats from history; hyper-parameters on val)
  - **supervised** (rows built at their own origin `C_i`, label windows ending ≤ `C`)

## C19 · Supervised training months: Jan–Apr → expanding origins (2026-12-06, P09/P10)

- **Before (AI):** "the May refit trains on January–April". That came from D6's train cutoffs and read like a rolling window.
- **Challenge:**
  > The May refit trains on January–April why dont we use the full history? are u sugesting usning rolling window?
- **After (D15, D14 amended):**
  - Features always use the full history before each origin.
  - Training origins expand from the first fully covered month (2025-09-01) up to the last origin whose labels end ≤ C.

## C20 · Scope check: framework only (2026-12-06, P11)

- **Challenge:**
  > DO NOT scope creep --> all you need to do is to setup eval framework. DO NOT go into implementation unless told.
- **After:** step 0 is limited to the evaluation framework. The oracle and random bounds exist only to test the evaluator. No baselines or models until the owner says so (AGENTS.md #1).

## C21 · HitRate dropped; half-open windows confirmed (2026-12-06, P13/P14)

- **Before (AI, spec v0.2–v0.5):** HitRate@K reported next to Recall, Precision, MRR and NDCG.
- **Challenge:**
  > HitRate -> why we need this hitrate? why precision/recall/NDCG/MRR not enough? [...] if we need top hit, MRR would be sufficient.
- **After (D4 amended):**
  - HitRate is removed: per user it equals `recall > 0` and `mrr > 0`.
  - The "share of evaluable users with zero hits" stays as a diagnostic (`zero_hit_share@5`), for the failure analysis.
  - Half-open `[start, end)` windows confirmed (P14).

## C22 · Codex implementation review: 8 framework fixes (2026-12-06, P15)

- **Source:** `docs/reviews/codex_review_impl_v0.5.md`, triage in `docs/reviews/codex_review_impl_v0.5_triage.md`.
- **Fixed:**
  1. Unlocks: val only via the runner; test via runner + env + one-shot lock; EDA has its own env unlock; raw readers are private; affinity banned unconditionally.
  2. **Arrival ids no longer reach the model:** one cold list for a placeholder user. Runner and perturbation test share `fit_and_recommend`.
  3. **The evaluator rejects a Truth from another fold;** paired comparison requires identical users.
  4. Ids coerced to plain str in the snapshot.
  5. Cutoffs must be naive month-start midnights.
  6. Integer ranks; `ks` must contain 5; a missing relevance reports zero support instead of crashing.
  7. Tests: runner least-privilege spy; per-origin fold perturbation; candidate rule passed to training folds.
  8. `n_not_evaluable` (renamed), `repeat_hit_share@5`, rank-6 slice test.
- **Result:** 66 tests pass.

## C23 · New users are a zero-shot test, not an afterthought (2026-12-06, P15)

- **Challenge:**
  > our model should allow **new users.** i.e., if a user doesnt show up in <= feb but in march, actually this is a really valuable user to test our zero-shot/few-shot capability. (agreed?)
- **After (D17 amended):**
  - New arrivals are scored as an explicit **zero-shot** line, using the model's cold list.
  - They stay outside the headline, because nothing about them was knowable at the cutoff, and there are only ~0–5 per month in this closed panel (flagged n < 100).
  - Few-shot (adapting after a user's first events) needs lists refreshed within the month → FW11.

## C24 · Third review round fixed in full; review loop closed to deliver (2026-12-06, P16)

- **Challenge:**
  > after this round of codex fix, fix all and halt. (reason for pevious halt: after 3 rounds of findings, need to deliver to save time)
- **After:**
  - All 7 v0.6 findings are fixed, including the ones I had pushed back on (triage: `docs/reviews/codex_review_impl_v0.6_triage.md`). 78 tests pass.
  - The review loop is closed deliberately. The findings had shifted to misuse-resistance; nothing new affected numbers under intended use.

## C25 · Repeats: single headline → two tracks (2026-12-06, P18/P19)

- **Before (D3):** repeat merchants allowed; one headline (Recall@5 on all positives).
- **Challenge:**
  > it is significant to me that **repeat** scores so high --> makes me reflect on our decision to **include** repeatable items during modeling/eval.
- **Evidence (train folds):**
  - 57–59% of positives (59–63% of orders) are repeats, and a repeat-only model scores 0.515.
  - With known merchants excluded, the ranking flips: item-kNN CF 0.16 > popularity 0.12 > CBF 0.06.
- **After (D19):** two tracks. Overall (bar = repeat) and discovery (bar = popularity).

## C26 · Built ahead of the decision; stopped (2026-12-06, P20)

- **What I did wrong:** after the two-track agreement, I treated the algorithm order and the ALS choice as settled. I drafted `models/als.py` (uncommitted) and started a hyper-parameter grid. The owner had only agreed to the two tracks.
- **Challenge:**
  > so I'm running a quick grid check ==> no need to expand, let's first nail down the baseline algorithm and implmentation order first.
- **After:** grid stopped; D20 set back to pending; the draft is parked, untested and uncommitted. No further model work until the order is agreed.

## C27 · Repeat dropped from the lineage by mistake → restored as a first-class baseline (2026-12-06, P21)

- **Before (AI, P20 reply):** the model lineage listed popularity → CF → CBF → hybrid. Repeat was mentioned only as "reported alongside as the reference".
- **Challenge:**
  > we should not drop the top-k interacted-with completely right? why does your above lineage fail to mention that?
- **After:**
  - **Repeat (the user's own top-k interacted merchants) is a baseline in its own right.** It is the bar on the overall track and the source of the known-merchant slots in the eventual hybrid.
  - The lineage now names it explicitly.

## C28 · Headline metric → blended gate; Recall@5 becomes a monitor (2026-12-06, P23/P24)

- **Before (D4):** Recall@5 (any) was the headline. The two tracks (D19) were reported side by side, with no rule for how to trade them off.
- **Challenge:**
  > can we create **another eval lane,** that blends the repeated item hits and the new discoveries [...]
  > i'd put this blended eval lane as priority gates, with other lanes as monitors.
- **After (D21):**
  - The gate is blended value@5 with w = 3; the other metrics are monitors.
  - The normalised variant was rejected: it cancels w for single-type users.

## C29 · Baseline: repeat-only (my proposal) → repeat-3 + item-kNN-new-2 (owner's choice) (2026-12-06, P25)

- **Before (AI, D22 proposed):** repeat-only as the gate baseline, because no blend beat it with a CI excluding 0.
- **Owner's decision:**
  > use  Repeat top-3 + item-kNN top-2 new as our baseline
- **After:**
  - Implemented as `RepeatKnnBaseline(n_repeat=3)`, with tests and a selection record.
  - The sweep run for the record shows 4 + 1 scoring higher on the gate at w = 3 on train folds. This is flagged in `docs/design/baseline_selection.md`, not silently changed.

## C30 · Two misreported numbers corrected after the Codex results review (2026-12-06, P26)

- **Source:** `docs/reviews/codex_review_eval_results_v1.md` (Q1/Q2 sound with caveats; Q3 flawed).
- **Wrong:**
  1. "+0.020 [−0.023, 0.064]" was labelled a 95% CI, but it was the mean of three per-fold interval endpoints.
  2. Repeat-window Recall@5 was reported as 0.521 / 0.482 / 0.431. Those were a normalised blended score at w = 1. The true Recall@5 is 0.515 / 0.477 / 0.426.
- **After:**
  - Per-fold intervals are shown and never pooled.
  - Figures corrected; ranking and conclusions unchanged.
  - "New recall" (mixed list) and "discovery track" (known merchants removed) are labelled separately; prototype vs shipped rows are marked.
  - Evaluated-user counts published; stale wording fixed ("untouched", "choose on val").

## C31 · New merchants: "leave as a documented limitation" (my recommendation) → exploration slot (owner's choice) (2026-12-06, P33)

- **Before (AI):** after three attempts that did not improve the gate (embedding neighbours, attribute neighbours, rules), I recommended leaving the cold-merchant gap as a documented limitation.
- **Owner's decision:**
  > Earliest-launching new merchant, active users only (3+ events in the last 30 days) ==> reason: i dont want the new merchants to go **completely dark.** the purpose for a real RecSys is to perform well, but **we need new data point to improve for later iterations.**
- **After (D25):**
  - The exploration slot is part of the baseline (`baseline_model()`).
  - It is gate-neutral on validation and lifts recall on no-history merchants from 0.000 to 0.076.
  - The rule was designed from April outcomes; this is flagged.

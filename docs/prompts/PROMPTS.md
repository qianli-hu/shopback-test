# Prompts — initial and critical (curated)

This is the **curated** view: each prompt that steered a decision, quoted **as typed (unpolished)**, followed by what it changed.
The **complete, unedited** record of every prompt is `docs/prompts/raw_prompt_log.md`. A `UserPromptSubmit` hook (`.claude/hooks/log_prompt.py`) appends to it automatically.

Tool: Claude Code (Claude Opus/Fable family), with project-level setup in `.claude/` and `CLAUDE.md`.

---

## P01 — Initial prompt (framing + EDA) · 2026-12-06

> **Stage:** framing, data exploration · **Full verbatim text:** `raw_prompt_log.md` → P01

Key lines (verbatim):
> design a recommendation algorithm with clear pipeline structure, validated eval, well-documented thought process.

> we dont need to build sth that is comprehensively fancy. defendable, verifiable, with plan to go foward would be key

> identify schemas, primary keys, missing values, duplicates, timestamp ranges, interaction types, user-item sparsity, merchant availability and potential leakage risks. [...] Distinguish verified observations from assumptions.

> Recommend a prediction horizon and temporal split, but do not implement them until I review the findings.

**What it steered**
- Exploration came before modelling. Every EDA claim is tagged **[VERIFIED] / [ASSUMPTION] / [RISK]** (`notebooks/01_eda.ipynb`).
- Leakage was named explicitly as something to look for. That is what surfaced the **central finding**: the affinity table is a snapshot taken at the end of the log, with a sharp recency window starting 2026-04-02. It "predicts" April/May 2026 at HitRate@5 ≈ 0.99, against ≈ 0.71–0.74 for an honest history baseline. It is unusable in any backtest (`reports/eda_findings.md` §3).
- The horizon/split is **proposed, not implemented** (monthly horizon, 4-fold rolling origin, May 2026 = held-out test), pending review.

**What the AI did / where it needed checking:** (fill in during review: e.g. anything in the EDA you disagree with)

---

## P02 — Challenging the split; eval framework first; affinity usage · 2026-12-06

> **Stage:** evaluation design · **Full verbatim text:** `raw_prompt_log.md` (19:21)

Key lines (verbatim):
> you are jumping to conclusions i believe. should we set up trn/val/test? for trn we can have 2 or 3 cutoff and tune the hyper-params on val before going to the final holdout

> **eval framework is the most crucial thing, and let's first discuss** - data split, what metrics, and how woudl you eval, and **how would you ensure PIT** before continuing to setting up any baseline

> baseline too narrow: repeat and popularity are good but let's first focus on one, popularity as it is a common baseline. but also eval on repeat, then let's aim for content-based filtering, collaborative filtering, and a hybrid (rrf or tree--based algo)

> should we add it as part of soft validation, or should we cut the affinity table into PIT data

**What it steered:** corrections C1–C4 (`docs/corrections.md`).
- A train/val/test split by cutoff.
- The eval framework designed before any baseline (`docs/design/eval_framework_proposal.md`).
- Popularity as the primary baseline, plus a CBF → CF → hybrid ladder.
- A test showing that a row-level PIT cut of the affinity table **still leaks** (AUC 0.937 vs 0.711).

## P03 — Can we reverse-engineer a PIT affinity table? · 2026-12-06

> do u suggest that we can invent a recipe that can **backwards engineer the PIT affinity table**? if so, i think we should at least try to recover a affinity table (perhaps we will not use it but it demos our sensibility in understanding PIT and maybe used and expaned later)

**What it steered:** C6. Recovering a PIT affinity table becomes an explicit work item, with a fit → validate → materialize-per-cutoff plan.

## P04 — PIT for every entity, hit definitions, segments, no padding · 2026-12-06

Key lines (verbatim):
> gimme how are you planning to ensure that no **leaky data** will be used. for example, how are we avoiding using PIT users, merchants, and their interactions? another example: popularity later also needs to be PIT

> how do you suggest we define a hit? a hit can be: a. any interaction b. any click, or hit is purely abobut purchases. or we can use cutoff threshold (>k amount counts as big hit) c. a weighted score between # click and hit e. or purchase amounts in total

> to facilitate identifying model weakness, need perhaps to distinguish between: a. returning users and new users b. whales,  minions , stringent customers etcetc

> Fewer than 5 candidates   | Pad with popular merchants ==> i do not agree. perhaps we can use a smoother blend between CB/CF/popularity

> 3. yes ==> however, let's first measure it and **keep a record for this decision in code and docs.** later when we have time need to revisit

**What it steered:** C7–C11; decisions D2, D3, D4, D7 (`docs/decisions.md`); spec v0.3 (`docs/design/eval_framework_proposal.md`).

## P05 — Val/test mismatch options + upsampling as future work · 2026-12-06

> Val/test mismatch: [...] ==> good question. 2 ways to go ahead: 1. like you suggest 2. or blend apr + may together keep a note for future work and include (also include the talking points we've mentioned above): data upsampling to inlcude more new merchants/users to match future distribution so we have a better gauge how our model performs under real-world scenarios.

**What it steered:** C12, D10, `docs/future_work.md` (FW3, FW8).

## P06 — Approve PIT; freeze val/test from analysis; narrow hits; loosen segments; external review gate · 2026-12-06

Key lines (verbatim):
> 0. on PIT --> approved. (with drawbacks as shown later)

> 1. Segments. --> perhaps need "loosing" somewhat as there are too many categories, easy to overfit

> 2. **from now on, when you do data analysis and modeling** --> freeze out usage using val/test data

> 3. for "counting as a hit" --> now focus and include only headline and order as hit metrics. note future expansion in docs

> call codex 6.2 sol (medium thinkking) fast for a quick round of review of your eval plan. if nothin critical found, begin; if not, halt and let's discuss

**What it steered:** C13–C15; D8, D10, D11, D12; spec v0.4.
- A data-access lock (train-only by default) to stop researcher leakage.
- A **cross-model review gate** (Codex) before any implementation.

## P07 — Affinity fully out of current eval; rule-based vs ML training rows · 2026-12-06

> One planned test feeds the banned affinity table through the evaluator ==> confirm if we have decided not using affinity table for current eval (later after PIT fix we can use them, but they are not planned)

> to understand the leaky traiing rows better: - perhaps you also need to distinguish between rule-based models and later ML-based models. if the cutoff is at Jan 2026, we cannot use Jan's data at all either for rule or tree(or rrf) based algorithm because that would be unfair

**What it steered:** C17, C18; D5 amended, D13; FW2 de-scoped. Context: the Codex review gate (C16).

## P08 — May refit trains on January–April · 2026-12-06

> State plainly that the May refit trains on January–April --> yes agreed. that would give the model the most predictable power.

**What it steered:** D14 (refit rule, pre-committed before any val run, as Codex M-1 asked).

## P09 — Why not full history for training? · 2026-12-06

> one more question:  The May refit trains on January–April why dont we use the full history? are u sugesting usning rolling window?

**What it steered:** C19, D15 (expanding training origins), D14 amended.

## P10 — AGENTS.md/CLAUDE.md, update docs, build the eval framework · 2026-12-06

> 0. before antyhing, now you have sufficient knowledge on the code base and our decisions, create both agents.md and claude.md. DO NOT have to be long, but list the most crucial principles: a. no scope creep, b. always keep PIT concern c. try principle d. keep a good structure of code base, and so on.
> 1. update spec and docs, (no time for codex update)
> 2. start the eval framework build.

**What it steered:** `AGENTS.md` and `CLAUDE.md` (imports AGENTS.md), D15–D18, spec v0.5, step 0 code + 48 tests.

## P11 — Scope guard · 2026-12-06

> DO NOT scope creep --> all you need to do is to setup eval framework. DO NOT go into implementation unless told.

**What it steered:** C20. Work stops at the framework.

## P12 — Check every boundary comparison and the PIT harness · 2026-12-06

> confirm some details in code: - [interactions["event_timestamp"] < visible_until] ==> you sure this is < not <=? also check other equalities - what are the important asserts/tests/harness to guarantee PIT in eval?

**What it steered:** `tests/test_boundaries.py`: exact-instant tests for every comparison. A mutation check confirmed that flipping `<` to `<=` in the access lock is caught.

## P13 — Is HitRate redundant? · 2026-12-06

> HitRate -> why we need this hitrate? why precision/recall/NDCG/MRR not enough? for me hitrate is about single object but there might as well be many; if we need top hit, MRR would be sufficient.

**What it steered:** pending the owner's call on dropping HitRate from reported metrics (D4).

## P14 — Drop HitRate; confirm [start, end); Codex review after · 2026-12-06

> My recommendation: - Drop HitRate [...] - Keep a "share of users with zero hits" diagnostic [...] ==> agreed
> [start, end) ==> agreed.
> after you are done this time, ask for codex review.

**What it steered:** C21, D4 amended, Codex review of the implementation (`docs/reviews/codex_review_impl_v0.5.md`).

## P15 — Apply review fixes; new users as zero-shot test; commit & push · 2026-12-06

> agreed on the above.
> more on The evaluator doesn't check that the outcomes match the fold: our model should allow **new users.** i.e., if a user doesnt show up in <= feb but in march, actually this is a really valuable user to test our zero-shot/few-shot capability. (agreed?)
> commit and push code to https://github.com/qianli-hu/shopback-test (main is fine, make a note that during real world env would create dev/feature before commiting).

**What it steered:** C22, C23; D11 and D17 amended; FW11; Codex re-review; first commit to `main`.

## P16 — Fix everything from the third review, then stop and deliver · 2026-12-06

> after this round of codex fix, fix all and halt.
> (reason for pevious halt: after 3 rounds of findings, need to deliver to save time)

**What it steered:** C24. All v0.6 review items fixed; no further review rounds; commit and push.

## P17 — Baselines: choose the first algorithm and the order; then the CF retrieval component · 2026-12-06

> **when modeling, do not touch val/holdout data.** And write sufficient test so that you and I know for sure we are not data leaking when modeling
> 1. let's implement only baselines at this stage. Some candidates a. popularity based b. content-based filtering c. collaboratie filtering
> 2. do some data exploration and initial modeling first let's decide on which algo to use. which one would you use as the 1st baseline? in what order would you implement and see if there are improvements?
> after we've decided on algorithms Implement (content-based filtering/ implicit ALS collaborative filtering) as an independent retrieval component using the existing snapshot framework and agreed training split. Return a dataframe with snapshot_date, user_id, merchant_id, cf_score and cf_rank. **Do not modify the evaluation framework or other retrieval components**.

**What it steered:** train-fold prototypes (`reports/baseline_exploration_train_folds.md`); proposed order pending the owner's decision.

## P18 — New-user share; rethinking repeats in modelling/eval · 2026-12-06

> 1. how are we handling user which are missing from history? what pct of users are new?
> 2. and it is significant to me that **repeat** scores so high --> makes me reflect on our decision to **include** repeatable items during modeling/eval.

**What it steered:** train-fold measurement of new-user share and repeat share. Proposed two-track evaluation (overall vs discovery), pending the owner's decision on D3.

## P19 — Two-track evaluation agreed · 2026-12-06

> C. Two tracks [...] (recommended) ==> yes i'd agree, this is what the data is pointing at.

**What it steered:** C25, D19, D20; ALS retrieval component with an `exclude_known` switch for the discovery track.

## P20 — Stop: agree on the baseline algorithm and order first · 2026-12-06

> so I'm running a quick grid check ==> no need to expand, let's first nail down the baseline algorithm and implmentation order first.

**What it steered:** C26. Grid stopped, ALS draft parked, decision requested.

## P21 — Repeat must stay in the lineage; precise definitions; two-track, stratified train-fold comparison · 2026-12-06

> 1. we should not drop the top-k interacted-with completely right? why does your above lineage fail to mention that?
> 2. are we tracking 2 eval tracks? one involving previous merchants one doesn't?
> and now, based on this initial discovery: 1. gimme the precise definition on what each method is 2. and how they perform in training (DO NOT include holdout); make sure to report both seen and unseen metrics and different stratified behaviors 3. then analyze each one's strong and weakness points.

**What it steered:** C27 (repeat restored as a first-class baseline/component); `reports/baseline_comparison_train_folds.md`.

## P22 — Reminder to record redirections · 2026-12-06

> just a reminder: are you recording my redirections to the designated .md?

**What it steered:** confirmed the three logs (raw hook log, curated PROMPTS.md, corrections.md) and caught up the entries.

## P23 — Repeat window; ALS matrix entries; a blended eval lane weighting discoveries · 2026-12-06

> 1. Repeat │ u's event count on m ==》 would it help if we also use sliding window of 90 days?
> 2. CF ALS --> gimme details. what are the entries for this matrix (is that what you mean by tuning?) there can be many rules, and implicit/explicit or score based.
> 3. [...] can we create **another eval lane,** that blends the repeated item hits and the new discoveries for the eval? for example, we give the new discoveries higher score?

**What it steered:** repeat window test (all-time history wins); a proposed value-weighted lane; the normalised variant rejected; break-even w ≈ 3 (`scripts/blended_lane_train_folds.py`, report §P23). Pending: owner's decision on adding the lane to the evaluator.

## P24 — Add the blended lane; w = 3; blended lane as the gate, others as monitors; which baseline? · 2026-12-06

> - yes add it.
> then now let's re-eval using all this comprehensive eval framework. Let's record this decision:  once a new-merchant engagement is worth about 3× a repeat.
> - i'd put this blended eval lane as priority gates, with other lanes as monitors. what do you think?
> - then let's also think about under this eval, what should be our baseline be?

**What it steered:** D21 (w = 3, gate + monitors), C28, the evaluator's blended lane (`metrics.blended_value`, `Report.gate()`), the full re-evaluation on train folds, and the D22 proposal (repeat as the gate baseline).

## P25 — Implement the baseline (repeat-3 + item-kNN-new-2), record why, tests, notebook · 2026-12-06

> okay now let's implement this into code. 1. use  Repeat top-3 + item-kNN top-2 new as our baseline 2. and record the comparisons so later we know why we have chosen such a model 3. write test cases to cover edge cases,  PIT checks are a must. 4. then gimme an interactive notebok so i can run this model and test myself. **refer to the release standard** in [...] INSTRUCTIONS.md. 5. gimme the test run insutructions and gimme the core functions to check.

**What it steered:** C29, D22; `models/components.py`, `models/baseline.py`, `tests/test_baseline.py` (24 tests), `docs/design/baseline_selection.md`, `notebooks/02_baseline_model.ipynb`.

## P26 — Keep 3; Codex review of the eval setup, criteria and reported results; eval run in the notebook · 2026-12-06

> let's keep 3. no need to overtune.
> now let's consolidate and **ask for codex review** in this round of review focus on this question: - is the eval framework properly setup? do our criteria make sense? - are the eval results correctly represented? - also add the eval run into the notebook so i can inspect myself

**What it steered:** D23; notebook §6b (full evaluation run); Codex review `docs/reviews/codex_review_eval_results_v1.md`.

## P27 — Would embeddings (BGE) + vector similarity help content-based filtering? · 2026-12-06

> one question on content-based filtering. have you considered embedding and do vector similarity search for top-K? for example, use some BGE based model for category and then based on click/purchase (as weights), find the most similar / or unseen similar categories?
> check if this helps with content-based filtering.

**What it steered:** a train-fold test of hard vs BGE vs data-learned category similarity (`scripts/cbf_embedding_check_train_folds.py`). Result: small lift, still far below popularity on discovery, because category does not predict which new merchant a user tries. FW12.

## P28 — Normalised monitor: yes; confirm the baseline is correct; take it to validation (April) · 2026-12-06

> it as a monitor? ==> yes
> and on your pass rule questions, before that let's confirm: 1. we have setup the baseline model correct? 2. if so, let's take this baseline model into validation (april, correct?) to see if the metrics hold.

**What it steered:**
- D24 (normalised monitor).
- An independent plain-Python re-derivation of the lists (`tests/test_baseline_reference.py`, 200/200 users match).
- **First validation exposure**: `scripts/validate_baseline.py` → `reports/validation_baseline.md`, logged in `runs/run_log.jsonl`. Nothing was tuned on it.

## P29 — Validation-month comparison: baseline vs popularity, content-based, ALS (raw); comprehensive + discovery-only · 2026-12-06

> now gimme comprehensive results for this model compare against popularity only, Content-based, collaborative (ALS driven) with raw no tune in the vaidation month. for metrics, i need the comprehensive metrics (consider both appearing + new discoveries) and discoveries only metrics.

**What it steered:** `scripts/validate_model_comparison.py` → `reports/validation_model_comparison.md` (logged validation runs; no tuning).

## P30 — Cold merchants need a backfill method · 2026-12-06

> [...] The baseline's recall on those is 0.000 [...] ==> i think it means that **we need to backfill those merchants using other method right?**

**What it steered:** agreed. Every model scores 0.000 on merchants with no history, so backfill options were proposed (FW7 updated). Nothing built yet.

## P31 — Try embeddings (BGE) + attribute neighbours to backfill no-history merchants · 2026-12-06

> why dont we use embedding (bge for example) for all merchants, and use content-based filtering or neighbors by attributes or cashback to capture which merchants are relevant? yes this will be out of fold but let us try it.

**What it steered:** `scripts/embed_merchants_bge.py`, `scripts/cold_merchant_backfill_validation.py` → `reports/cold_merchant_backfill_validation.md`. Result: no variant improved the gate; exploratory (designed and judged on validation).

## P32 — Rule-based surfacing of new merchants: what do they have in common? design a rule · 2026-12-06

> another idea we can try: - use a rule-based model to surface those new merchants. what do they have in common (in the validation month showing up in a user's real GT top-5?) do they have higher cash backs? do they names/descriptions? design a rule to make this work.

**What it steered:**
- Owner-authorised direct read of April outcomes (`scripts/new_merchant_analysis_validation.py`, logged).
- Launch-date and activity rules tested through the runner (`scripts/new_merchant_rules_validation.py` → `reports/new_merchant_rules_validation.md`).
- Best rule: gate −0.002 [−0.024, +0.019] vs baseline. Not adopted.

## P33 — Adopt the exploration slot so new merchants don't go dark · 2026-12-06

> Earliest-launching new merchant, active users only (3+ events in the last 30 days) ==> reason: i dont want the new merchants to go **completely dark.** the purpose for a real RecSys is to perform well, but **we need new data point to improve for later iterations.** - document this change. - make necessary code adjustments. - adjust notebook so i can run the new baseline model again.

**What it steered:** C31, D25; `models/baseline.py` (exploration slot, `baseline_model()`), `tests/test_exploration_slot.py` (12 tests), notebook §4b, `reports/validation_baseline.md` re-run.

## P34 — Prepare the final submission · 2026-12-06

> then let's prepare for the final submission (10 minutes left) 1. i've written down: a. [...]/human-input/questionnaire.md b. also the correction md and the future md are important, make sure you mention them. 2. confirm that all requirements of the instructions.md are met. i think you should write your read.md to address specifically the questions asked in the instructions.

**What it steered:** README rewritten around the brief's requirements; `scripts/make_recommendations.py`; final commit and push.

## P35 — Run the holdout month · 2026-12-06

> okay now as the final check: - **run holdout month in may**

**What it steered:** `runner.run_models` (one data load for several models, needed for the one-shot test set), a rehearsal on validation, then the single test run: `scripts/final_test_run.py` → `reports/test_results.md`; `runs/test_run.lock`.

## P36 — Conversation exported; final docs and zip · 2026-12-06

> done. now finally, update docs and gimme a zip. make sure size <=50mb

**What it steered:** conversation export moved to `docs/conversation/`; README and submission checklist updated; submission zip built from the committed files.

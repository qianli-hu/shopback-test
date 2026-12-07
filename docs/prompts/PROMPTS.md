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

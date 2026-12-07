# Triage of the Codex review of the implemented framework (v0.5)

Review: `docs/reviews/codex_review_impl_v0.5.md` (gpt-6.2-sol, medium effort, fast tier). Verdict: CRITICAL-FOUND → **halted, no fixes applied** (gate rule in CLAUDE.md).
Each finding was checked against the code. All proposed fixes stay inside the eval framework (no models).

| # | Codex finding | Check against code | My verdict | Proposed fix (all small) |
|---|---|---|---|---|
| 1 | **Freeze bypasses**: `eda_pre_freeze` needs no unlock; `val` callable by anyone; `load_interactions` public; test unlock reusable; affinity allowed after its `as_of` | All true. These are **guardrail gaps against accidents**, not leaks in any number produced so far (nothing has touched val/test). Python can't stop a determined author, but it can stop an accidental call | **Valid**; MAJOR rather than critical, but cheap | `eda_pre_freeze` and `val` require explicit unlocks (val unlocked only inside `runner.run`); make the raw readers private; a **one-shot test lock** (`runs/test_run.lock`, second run refused); affinity refused **unconditionally** (D5) |
| 2 | **Cold list can depend on who arrives**: the runner passes `truth.new_arrivals` ids to the model; a model can return one identical list *chosen by the arrival set* and pass the identical-list check | True (`runner.py:49`). The ids of future users reach the model | **Valid, critical** | Ask the model for **one identity-free cold list before Truth is consulted**; the evaluator applies it to new arrivals. `runner` and `pit` share **one** fit/recommend function (DRY), so the perturbation test exercises the real runner path |
| 3 | **Evaluator accepts a Truth from another fold**; `paired_compare` inner-joins users silently | True: `evaluate()` never checks `truth.cutoff == snap.cutoff`; paired compare drops non-shared users | **Valid, critical** (a caller bug would produce wrongly labelled numbers silently) | Assert matching cutoff, horizon end and candidate rule; `paired_compare` requires identical user sets and the same fold, otherwise raise |
| 4 | **Categorical dtype keeps future ids** in `.cat.categories` after filtering | Not reachable today: the loader reads ids as `str`. But nothing in `build_snapshot` enforces that | **Pushback on severity**; cheap hardening | Coerce id columns to plain `str` inside `build_snapshot`; test with categorical input |
| 5 | Cutoff validation allows off-calendar folds (Mar 2) and tz-aware timestamps | True: only midnight is checked | **Valid** | Require month-start midnight, naive timestamps; `access_for` validates the same way |
| 6 | Fractional ranks pass; custom `ks` without 5 mislabels `@5` diagnostics; a fold with no orders crashes logging | All three true (`between(1, k)` accepts 4.5; `headline()` does `.iloc[0]` on empty) | **Valid** | Integer ranks exactly 1..K; assert `HEADLINE_K in ks`, runner K = `max(ks)`; empty relevance → NaN with n = 0 instead of a crash |
| 7 | PIT tests miss production-path regressions: runner access, per-origin features, candidate rule not passed to training folds | True: `build_training_folds` ignores `candidate_rule`; no test spies on runner access | **Valid** | Test that `run()` loads the least-privilege access; per-origin perturbation test (events ≥ origin removed → that fold's Snapshot unchanged); pass `candidate_rule` through |
| 8 | Denominators: "inactive" for order includes click-only users; no repeat-hit share; no test of a slice hit at rank 6 | True | **Valid, minor** | Rename to `n_not_evaluable`; add `repeat_hit_share@5`; add a rank-6 slice test |

## Bottom line
- Two findings are **genuinely critical**: #2 (future arrival ids reach the model) and #3 (mismatched folds not detected).
- #1 is valid and cheap, but it is accident-proofing, not an observed leak. #4 is not reachable, but is cheap hardening.
- Everything is a framework-level fix; I estimate ~1 hour including tests. No model work involved.

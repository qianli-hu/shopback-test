# Triage of the Codex review of eval spec v0.4

Review: `docs/reviews/codex_review_eval_v0.4.md` (gpt-6.2-sol, medium effort, fast tier). Verdict: **CRITICAL-FOUND** → implementation halted per P06.
Each finding was checked against the spec, the code and the data. Verdicts: **valid**, **partly valid**, or **pushback**. Status: *proposed*, awaiting the owner's call.

## Codex "CRITICAL" findings

| # | Finding | Check against reality | My verdict | Proposed fix |
|---|---|---|---|---|
| C-1 | Future-defined user roster: cold users come from horizon events | Spec §3 says users = "history < C (+ cold users)" but never says where cold users come from. Their list is identical, so **no ranking information leaks**. Only the *evaluated population* is future-defined. That's ~0–5 users per month here | **Partly valid**; real but low impact → MAJOR, not critical | Roster `U_C` = users with ≥1 event before C. Horizon-only users (first event in `[C, C+H)`) are reported in a separate "new arrivals" line served by the cold policy, and kept out of the headline. Affinity is never used for the roster in backtests |
| C-2 | Catalog availability unverified (`launch_date < C+H`) | This is **D2, an explicit owner decision** ("assume it known"), already logged as an assumption (FW10). Category/cashback edits are logged as a static-attribute risk | **Pushback** on severity: it's a documented assumption, not a flaw. The sensitivity idea is cheap and useful | Keep D2 as primary. Add a **live-at-cutoff sensitivity** (`launch_date < C`), reporting the unreachable positives and the resulting ceiling. One flag in `build_snapshot` |
| C-3a | Freeze not enforced: `data.py` loads everything by default | True: `load_all()` returns the full log and affinity. The spec planned the lock for step 0 but hadn't built it | **Valid** (implementation gap) | The access lock is the **first** item of step 0, with a unit test that the default excludes events ≥ 2026-04-01 and refuses affinity |
| C-3b | Leak canary (§9.7) uses the banned affinity table on val/test labels | True: it contradicts D5 and D11 | **Valid** | Replace it with a **synthetic leak fixture**: a toy dataset plus a "model" that reads post-cutoff events. The perturbation test and evaluator must flag it |
| C-3c | Recovering the affinity recipe needs Apr–May interactions (the export is June-dated), so it **breaks the freeze** | True: fitting the 60-day component requires reading Apr–May events | **Valid**: a real conflict between roadmap step 5 and D11 | Move recovery to a **post-test demo**: run it only after the single test run, and never feed reported backtest numbers. Or defer until historical exports exist (FW1) |
| C-4 | Training-row leakage in the hybrid: base-model scores computed at `C_eval` include each Jan/Feb/Mar row's own label events | True. "Label end ≤ C" stops label-window overlap but **not** features built later than the row's origin. The `fit(snap)` interface also has no label path for supervised models | **Valid, important** | Each training row's features (incl. base-model scores) are built from **its own snapshot at `C_row`**. A separate `SupervisedTrainer.fit([(Snapshot_i, Truth_i)], C_eval)` asserts `label_end_i ≤ C_eval`. State explicitly: the test refit uses Jan–Apr folds. Add boundary tests at exactly `C` and `C+H` |

## Codex "MAJOR" findings

| # | Finding | Verdict | Proposed fix |
|---|---|---|---|
| M-1 | Test-informed design (EDA saw May) | Valid, already partly disclosed (§3 researcher knowledge, §3a) | **Pre-commit** the selection rule (best val Recall@5-any; ties → simpler model) and the refit rule before any val run. Disclose that the May test isn't pristine; no "confirmatory" claims |
| M-2 | Fixture ambiguity; conditional metrics | Valid on the fixture: u5 is evaluable, so the means over u1–u3–u5 (Codex: 0.5536 / 0.45 / 0.75 / 0.625 / 0.5681) must also be asserted. **Pushback** on "March evidence used April": the hit analysis only used Jun→Feb / Feb→Mar transitions (data < 2026-04-01) | Fixture asserts both aggregates; DCG discount `1/log2(rank+1)` with 1-based rank; positives are merchant sets (deduplicated); report evaluable counts for each hit definition plus an **unconditional** HitRate over the whole roster |
| M-3 | Slice denominators and thresholds | Valid: spec didn't say which population thresholds use | Thresholds are computed over the **cutoff roster** (not over evaluable users); ties go to the higher group; zero spend → non-buyer. Slice metrics use the **original list ranks**, with denominators = that slice's positives; support counts are reported |
| M-4 | Scoring all candidates doesn't guarantee valid lists | Valid (cheap) | The evaluator validates roster coverage, K unique IDs, IDs in the candidate set, and finite scores. Catalog < K → hard error (can't happen here: ≥ 340 candidates) |
| M-5 | Persistent leakage via caches; bootstrap ignores temporal variance | Valid | No cross-fold caching (artifacts keyed by cutoff, rebuilt cold in tests). Report train-fold (Jan–Mar) spread as temporal uncertainty, alongside the bootstrap. Paired deltas vs popularity **and** repeat. Wording: "predictive accuracy", no causal-lift claims |

## Bottom line

- **Genuinely critical:** C-3 (freeze/affinity inconsistencies) and C-4 (hybrid training-row leakage). Both are design fixes; neither needs new data.
- C-1 and C-2 are real but not critical. C-2 conflicts with owner decision D2, so the owner decides.
- All MAJOR items are cheap, and I recommend adopting them.

# Codex review: impl_v0.5

_Model: `gpt-6.2-sol` · reasoning effort: `medium` · tier: `priority` · 2026-12-07T01:20Z · prompt: `docs/reviews/codex_impl_review_prompt.md`_

- **[CRITICAL] Freeze bypasses** → [data.py](/Users/qianlihu/Documents/projects/shopback/src/shopback_rec/data.py:97), [runner.py](/Users/qianlihu/Documents/projects/shopback/src/shopback_rec/runner.py:38) → `eda_pre_freeze` exposes frozen interactions and affinity without an unlock. `val` is directly callable, `load_interactions` is unrestricted, and the test unlock is reusable. `load_external` permits affinity after its `as_of` date despite D5. Remove the legacy access path, deny affinity unconditionally, restrict held-out access to the runner, and atomically record and enforce a single test run.

- **[CRITICAL] Cold lists can depend on future arrivals** → [runner.py](/Users/qianlihu/Documents/projects/shopback/src/shopback_rec/runner.py:49), [pit.py](/Users/qianlihu/Documents/projects/shopback/src/shopback_rec/pit.py:33) → [VERIFIED] A shared list keyed to the presence of a specific future user passes both checks. Generate one identity-free cold list before consulting `Truth`, then apply it evaluator-side. Exercise the actual runner in the perturbation test.

- **[CRITICAL] Evaluator accepts labels from the wrong month** → [evaluate.py](/Users/qianlihu/Documents/projects/shopback/src/shopback_rec/evaluate.py:99) → [VERIFIED] February truth produced a report labeled March. Check both fold boundaries and validate shared fold provenance. In `paired_compare`, require matching label provenance and identical unique user sets. The current inner join silently drops users.

- **[CRITICAL] Snapshot dtype can retain future IDs** → [snapshot.py](/Users/qianlihu/Documents/projects/shopback/src/shopback_rec/snapshot.py:70) → [VERIFIED] With categorical IDs, history rows exclude future users but `.cat.categories` still exposes them. Normalize to an explicit schema or prune unused categories after filtering. Add a snapshot-level perturbation assertion.

- **[MAJOR] Cutoff validation permits off-calendar folds** → [snapshot.py](/Users/qianlihu/Documents/projects/shopback/src/shopback_rec/snapshot.py:55), [runner.py](/Users/qianlihu/Documents/projects/shopback/src/shopback_rec/runner.py:21) → March 2 midnight requests validation access. Aware timestamps fail against naive bounds. Validate month-start midnight and the documented clock before choosing access or parsing comparisons.

- **[MAJOR] Ranking and reporting contracts disagree** → [evaluate.py](/Users/qianlihu/Documents/projects/shopback/src/shopback_rec/evaluate.py:50), [runner.py](/Users/qianlihu/Documents/projects/shopback/src/shopback_rec/runner.py:49) → [VERIFIED] Fractional ranks pass, custom `ks` can yield mislabeled `@5` diagnostics, and an all-click fold crashes logging. Require integer ranks exactly `1..K`, harmonize runner and evaluator K, and emit an explicit unavailable metric with zero support.

- **[MAJOR] PIT tests miss production-path regressions** → [test_data_access.py](/Users/qianlihu/Documents/projects/shopback/tests/test_data_access.py:39), [test_snapshot.py](/Users/qianlihu/Documents/projects/shopback/tests/test_snapshot.py:64), [pit.py](/Users/qianlihu/Documents/projects/shopback/src/shopback_rec/pit.py:37) → Tests can pass with wrong runner access, stale caches, or supervised features built at the evaluation cutoff. Spy on runner access, isolate caches per variant, and perturb each training origin’s horizon while asserting unchanged features. Propagate the runner’s candidate rule to training folds.

- **[MINOR] Diagnostics obscure denominators** → [evaluate.py](/Users/qianlihu/Documents/projects/shopback/src/shopback_rec/evaluate.py:131) → Order exclusions include click-only users under `inactive`. Repeat-hit share and segment ceilings are missing. Rename the exclusion, report those diagnostics with support, and test a slice hit at rank six so filtering before truncation fails.

43 synthetic tests passed. The full suite and log-writing smoke were omitted to preserve the read-only review and avoid real interaction data. Fix the runner and reporting blockers before trusting baseline results.

VERDICT: CRITICAL-FOUND
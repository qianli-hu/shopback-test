# Triage of the Codex re-review (impl v0.6) — all items fixed, review loop closed

Review: `docs/reviews/codex_review_impl_v0.6.md`. The owner's instruction was *"after this round of codex fix, fix all and halt"* (reason: after 3 review rounds, deliver to save time). Every item below is fixed and tested. No further Codex round was run.

| # | Finding | Fix | Test |
|---|---|---|---|
| 1 | Access bypass: public `"runner"` string; EDA path bypasses the test lock and loads affinity; dtype inference before filtering | Held-out access needs a private capability object (`data._HELD_OUT_KEY`) that only `runner.run` imports. Pre-freeze EDA moved out of `load_all` into `load_pre_freeze_eda()` (env unlock, logged, legacy only). Explicit dtypes for every column, strict ISO timestamp parse | `test_runner.py` (a guessed string is refused; EDA needs unlock) |
| 2 | Future metadata (categorical vocabularies) in the snapshot | History and candidates are projected onto explicit schemas (`EVENT_SCHEMA`, `MERCHANT_SCHEMA`) | `test_hardening.py::test_future_only_sku_not_in_snapshot_metadata` |
| 3 | Paired CI can compare different outcomes | `Truth.fingerprint` (content hash) is stored in each report; `paired_compare` requires equal fingerprints and unique pairing keys | `test_paired_compare_rejects_different_outcomes` |
| 4 | Model mutation changes evaluator inputs | Models get a deep copy of the Snapshot; the evaluator keeps the original | `test_model_mutation_cannot_change_evaluator_inputs` |
| 5 | PIT harness: factory mismatch, warm caches, supervised path, `as_of` equality | Default harness path builds models exactly like the runner (zero-arg); the raw-taking factory is explicit opt-in for the leak fixture. An "original-rerun" variant catches cross-run state. Supervised spy through `fit_and_recommend`. `as_of` equality test on a synthetic table | `test_state_kept_across_runs_is_caught`, `test_supervised_models_receive_own_origin_folds`, `test_external_as_of_guard_at_equality` |
| 6 | Empty truth crash; duplicate `ks`; lock consumed by a failed run | Summary keeps its schema when empty; `validate_ks` (unique positive ints incl. 5) and the candidate rule are checked **before** any data is opened. The one-shot lock is taken at load **by design**: loading is the exposure | `test_empty_truth_reports_zero_support`, `test_invalid_ks_rejected` |
| 7 | Scored lists may violate the tie policy | If scores are supplied: descending score, ties broken by `merchant_id` ascending, else ContractError | `test_scores_must_respect_tie_policy` |

Result: **78 tests pass**; smoke run on the March train fold unchanged.

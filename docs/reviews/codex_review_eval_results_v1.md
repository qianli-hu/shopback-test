# Codex review: eval_results_v1

_Model: `gpt-6.2-sol` · reasoning effort: `medium` · tier: `priority` · 2026-12-07T02:18Z · prompt: `docs/reviews/codex_eval_results_review_prompt.md`_

### Q1. Is the eval framework properly set up? — SOUND WITH CAVEATS

- **[MAJOR] Conditional audience** → `snapshot.py:77–119`, `evaluate.py:145–156`, `scripts/baseline_comparison_train_folds.py:74–77` → [VERIFIED] Jan–Mar lists use history `< C` and labels `[C, C+H)`. Any-interaction and order averages condition on roster users with the corresponding outcome. The report omits exclusions and never supplies the zero-shot arrival list. → Publish roster, evaluable and excluded counts, plus separate arrival results with sample sizes.
- **[MAJOR] Candidate availability is assumed** → D2/D16, `snapshot.py:91–99` → [VERIFIED] No outcome-based candidate filter. All train candidates already had history and no roster positives were unreachable, so these folds provide no cold-catalog evidence. → Report reachability and the live-at-cutoff sensitivity when launch timing matters.
- **[MAJOR] Per-fold uncertainty only** → `evaluate.py:84–90,240–261` → [VERIFIED] Bootstrap deltas pair identical users and outcomes within each cutoff. The intervals condition on one month and its fitted lists. → Show fold-specific intervals and treat the swept configurations as exploratory. The read-only test run yielded 100 passes and five temporary-directory setup errors.

### Q2. Do the criteria make sense? — SOUND WITH CAVEATS

- **[MAJOR] Value is an assumed utility** → D21, `metrics.py:31–35` → [ASSUMPTION] Raw gain preserves the 3× trade-off, but users with more distinct positives have more scoring opportunities. Active users can drive gains despite equal user averaging. Any click or order earns the same gain, ranks within five are interchangeable, and extra slots can only help if K changes. → Keep exactly five slots, report activity slices and weight sensitivity, and use ideal-normalized gain as a monitor for opportunity capture. It cancels `w` for users with only one positive type.
- **[MAJOR] Reference and pass rule need explicit roles** → D18/D21–D23, `baseline_selection.md:48–61` → [VERIFIED] Repeat with popularity fill benchmarks personal history. Popularity benchmarks a nonpersonalized policy and should exclude known merchants for D19. At `w=3`, 4 + 1 leads 3 + 2 in all folds, but all direct paired intervals include zero. 3 + 2 also fails to establish superiority over repeat and loses 0.042 order recall. Its mean trails repeat at `w=2` and leads at `w=5`. → Document 3 + 2 as the owner’s fixed reference. Predeclare the comparator, minimum worthwhile gain and enforceable order guardrail before applying a positive paired lower bound.

### Q3. Are the eval results correctly represented? — FLAWED

- **[CRITICAL] Averaged bounds labeled 95% CI** → `baseline_selection.md:24–30`, comparison script line 107 → [VERIFIED] `+0.020 [−0.023, 0.064]` averages per-fold endpoints. → Show dated intervals or bootstrap the fold mean jointly by user.
- **[CRITICAL] Repeat-window scores fail reproduction** → `baseline_selection.md:19`, `blended_lane_train_folds.py:10–16` → [VERIFIED] Rerunning the P23 functions through the current evaluator gives **0.515 / 0.477 / 0.426**, versus **0.521 / 0.482 / 0.431**. → Correct the figures or document the original protocol.
- **[MAJOR] Discovery and model provenance are uneven** → comparison script lines 41–61, 80–89, notebook §§6b–7 → [VERIFIED] Shipped 3 + 2’s 0.089 is unseen recall on mixed lists. Its D19 track is missing. Prototype kNN’s 0.159 uses masked lists and an additive popularity adjustment. → Label implementations, report the missing track, and remove selective best-score bolding.
- **[MINOR] Baseline narrative is stale** → `baseline_selection.md:4,48,55`, notebook §10, spec §3a → [VERIFIED] Main figures reconcile and are labeled train-only. “Untouched” overlooks pre-freeze EDA, and “choose on val” conflicts with D23. → Acknowledge prior EDA and describe the fixed owner choice.

VERDICT: CRITICAL-FOUND
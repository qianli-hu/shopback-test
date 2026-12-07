# Codex review: eval_v0.4

_Model: `gpt-6.2-sol` · reasoning effort: `medium` · tier: `priority` · 2026-12-07T00:53Z · prompt: `docs/reviews/codex_eval_review_prompt.md`_

- **[CRITICAL] Future-defined user roster** → §3, lines 53 and 73, §7, D9 → Giving cold users identical lists still leaks who needs a list if IDs come from horizon events or the affinity export. → Use a cutoff-known account roster or pre-cutoff interaction IDs. Report horizon-only users separately as unserved and disclose roster coverage.

- **[CRITICAL] Catalog availability is unverified** → §3, lines 76–80, D2 → `launch_date < C+H` is valid only if merchant identity and schedule were known at `C` and the product can serve lists containing upcoming merchants. Final category and cashback values can carry later edits. → Require cutoff-available catalog records and field versions. Drop unverified attributes and report a live-at-cutoff sensitivity with unreachable positives and the resulting ceiling.

- **[CRITICAL] Freeze bypass and contradictory affinity requirements** → §3a, §9.7, §10–11, `data.py:30–45,81–86` → The current default loads all interactions and affinity. The required canary violates D5, and fitting a recipe to the June export transfers frozen-period information even with a held-out user split. → Isolate authorized inputs by runner, replace the canary with a synthetic fixture, and defer recovery until eligible historical exports exist.

- **[CRITICAL] Label-end rule leaves training-row leakage open** → §2, §3, lines 44–66 and 81 → `end ≤ C_eval` correctly prevents label-window overlap, but features fitted at `C_eval` can encode earlier rows’ own targets. The interface also gives supervised fitting no label path. → Build each row and its base scores at its own origin using only earlier completed folds where applicable. Pass admissible labels through a separate trainer and require label ingestion by fit time. Specify whether April labels enter the frozen May refit. Use one documented clock and test exact `C` and `C+H` boundaries.

- **[MAJOR] Test-informed design** → §2, §3a → Full-log EDA already influenced the split rationale and cold-start agenda. One logged May run cannot restore an untouched holdout. → Disclose prior exposure, precommit selection and refit rules, limit April feedback to predefined aggregates, and reserve confirmatory claims for a fresh period.

- **[MAJOR] Conditional metrics and ambiguous fixture** → §4–5, D9 → Binary formulas and the displayed u1–u3 means are correct. Across all four eligible users, the means are 0.5536 / 0.4500 / 0.7500 / 0.6250 / 0.5681 in table order. Any-event and order scores condition on different populations. March-to-next-month evidence would use April. → Assert both fixture aggregates, define DCG’s `1/log2(rank+1)` discount, deduplicate merchant positives, report both denominators and unconditional hit rates, and document train-only transition months.

- **[MAJOR] Slice definitions leave denominator choices open** → §6, §8 → Computing thresholds on horizon-active users leaks cohort membership. Compressing ranks after filtering inflates slice metrics. → Fit thresholds on the cutoff roster, specify ties and zero spend, retain original ranks, and define slice-positive denominators and support counts before validation.

- **[MAJOR] Scoring every candidate cannot guarantee valid lists** → §7, §9 → Small catalogs, nonfinite scores, missing users, and invalid IDs can defeat the contract. → Validate the full roster and finite scores, reject malformed rankings, and define failure for catalogs below K. Keep top-5 evaluable if only the top-10 diagnostic is infeasible.

- **[MAJOR] Tests miss persistent leakage and intervals miss temporal uncertainty** → §5, §9 → Event perturbation leaves stale caches and revised metadata intact. User bootstrap covers sampling within May. → Test cold-cache rebuilds, provenance failures, and both timestamp boundaries. Report paired popularity and repeat-baseline deltas, pre-freeze rolling variability, and frame logged hits as predictive accuracy without causal lift claims.

VERDICT: CRITICAL-FOUND
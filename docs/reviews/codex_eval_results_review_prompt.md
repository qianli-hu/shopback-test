You are an independent, adversarial reviewer. A take-home (`docs/INSTRUCTIONS.md`) asks for a top-5 merchant recommender with an honest evaluation. Review the **evaluation setup, its criteria, and how the results are reported**. Do not praise. Do not suggest building new models.

## Read
- Decisions: `docs/decisions.md` (esp. D3, D4, D8, D9, D11, D17, D19, D21, D22, D23). Spec: `docs/design/eval_framework_proposal.md`.
- Selection record: `docs/design/baseline_selection.md`. Generated tables: `reports/baseline_comparison_train_folds.md` (script: `scripts/baseline_comparison_train_folds.py`).
- Code: `src/shopback_rec/metrics.py`, `evaluate.py`, `snapshot.py`, `segments.py`, `runner.py`, `models/baseline.py`, `models/components.py`. Tests: `tests/`. Notebook: `notebooks/02_baseline_model.ipynb` (executed; outputs embedded).

## Hard constraints
- Read-only; do not modify files.
- **Do not analyse interactions dated on/after 2026-04-01** and do not open `data/raw/user_merchant_affinity.csv` (val/test frozen). `load_all()` with default access is train-only and is allowed. You may run `uv run pytest -q` and train-fold scripts if the sandbox allows.

## Answer exactly these three questions
**Q1. Is the eval framework properly set up?** Split by cutoff, PIT gate, evaluable-user rule, new arrivals, candidate rule, bootstrap CIs, paired comparison. Any setup flaw that would bias the reported train-fold numbers?

**Q2. Do the criteria make sense?** In particular:
- the gate `value@5 = 1 × seen hits + 3 × new-to-user hits`, un-normalised, mean over evaluable users (D21): is it a sound decision criterion? What are its biases (users with more positives, activity level, list-length incentives, sensitivity to w)? Is "un-normalised" defensible vs alternatives?
- gate vs monitors structure; the proposed pass rule (paired delta CI above 0) and guardrails;
- using repeat-only and popularity as references; choosing the 3 + 2 baseline when 4 + 1 scores higher and 3 + 2 is not significantly above repeat-only.

**Q3. Are the eval results correctly represented?** Check the numbers in `docs/design/baseline_selection.md` against `reports/baseline_comparison_train_folds.md` and the notebook outputs. Flag any claim that is wrong, overstated, cherry-picked, missing a caveat, or computed differently in different places (e.g. "discovery track" vs "unseen recall", prototype vs shipped model, CI aggregation across folds = mean of per-fold CI bounds). Check that train-fold numbers are never presented as validation/test results.

## Output (max ~600 words)
For each question: a one-line verdict (SOUND / SOUND WITH CAVEATS / FLAWED), then findings as
`[CRITICAL|MAJOR|MINOR] title` → file:line or doc section → why → concrete fix.
CRITICAL = a reported number or conclusion is wrong or invalid. End with `VERDICT: NO-CRITICAL` or `VERDICT: CRITICAL-FOUND`.

# AGENTS.md: rules for any AI agent working in this repo

Take-home: a **top-5 merchant list per user**, judged by a **point-in-time (PIT) honest** offline evaluation.
Read before acting: `docs/INSTRUCTIONS.md` (brief) · `docs/decisions.md` (settled choices, `Dn`) · `docs/design/eval_framework_proposal.md` (eval spec).
Owner's bar: *"defendable, verifiable, with plan to go forward"*. Simple and explained beats sophisticated.

## Principles (non-negotiable)

1. **No scope creep.** Do only what the current roadmap step asks (spec §11). New ideas go to `docs/future_work.md`, not into code. No new models, features, dependencies or files "while you're at it". Propose first and build after the owner signs off.
2. **PIT, always.** A list generated at cutoff `C` uses **no event dated ≥ `C`**, as a feature *or* a label, in any model (D13).
   - Models see only a `Snapshot` (`build_snapshot`). They never load data, never read `Truth`, never cache across folds.
   - Every aggregate is recomputed per fold: popularity, priors, thresholds, encoders.
   - Supervised training rows are built at **their own** origin, with label end ≤ `C`.
   - The affinity table is **never used** (D5).
   - Never sort by `event_id`: it is ordered by user, not time.
   - No constants hard-coded from full-log EDA.
   - Mark every line that enforces time correctness with `# PIT CRITICAL`.
3. **Val/test freeze (D11).** Analysis and modelling use train-period data only: `load_all()` returns events < 2026-04-01 by default. Val is reached only through `runner.run`. Test is used once, after `SHOPBACK_UNLOCK_TEST=1`.
4. **DRY: one source of truth.**
   - Dates, split and decision flags: `config.py`
   - Data: `data.load_all`
   - Fold construction: `snapshot.build_snapshot`
   - Metrics: `metrics.py`
   - Evaluation: `evaluate.evaluate`

   Never re-implement these in notebooks or scripts. Import them.
5. **Keep the structure.**
   - Library code: `src/shopback_rec/`
   - Models: `src/shopback_rec/models/`
   - Tests: `tests/`
   - One-off runners: `scripts/`
   - Notebooks: numbered, must run top-to-bottom, and hold no logic that isn't in `src/`
   - Docs: `docs/`
   - Results: `reports/`
   - Run logs: `runs/`
   - `data/raw/` is immutable. `human-input/` is the owner's and must not be edited.
6. **Verify before claiming.** `uv run pytest` must pass. State only numbers that executed code produced. Tag analytical claims **[VERIFIED] / [ASSUMPTION] / [RISK]**.
7. **Decisions leave a trail.**
   - Code that depends on a decision cites it as `# DECISION Dn`.
   - Changes of direction go in `docs/corrections.md`.
   - Stop at the owner's review gates; don't decide for the owner.

## Commands
```bash
uv sync                      # environment
uv run pytest -q             # all tests (must pass before any claim of "done")
uv run python scripts/eval_smoke.py   # framework smoke run on a train fold (sanity models only)
```

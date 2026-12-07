# ShopBack take-home: merchant recommendation (top-5 per user)

Brief: [`docs/INSTRUCTIONS.md`](docs/INSTRUCTIONS.md). This README is organised around what the brief asks for.

## 1. Code: how to run it
```bash
uv sync                                                    # Python >=3.11 environment from uv.lock
uv run python scripts/make_recommendations.py              # top-5 list per user -> reports/recommendations_2026-03-01.csv
uv run pytest -q                                           # 119 tests, ~5 s
uv run jupyter lab notebooks/02_baseline_model.ipynb       # run the model, inspect users, evaluate (or: nbconvert --execute)
uv run python scripts/validate_baseline.py                 # train folds + validation month -> reports/validation_baseline.md
# scripts/final_test_run.py was run once (held-out May); it refuses to run again by design (runs/test_run.lock)
```

**The model** (`src/shopback_rec/models/baseline.py`, `baseline_model()`): for each user, from events before the cutoff only:
1. Up to 3 **repeat** slots: the merchants the user used most.
2. The remaining slots: **new** merchants ranked by item-kNN ("users who used your merchants also used…").
3. An **exploration slot**: active users get one brand-new merchant at rank 5, so new merchants don't go dark.
4. Users with no history get the popularity list.

**The minimum bar, and where to find it**

| Brief asks for | Where |
|---|---|
| Working recommender producing top-5 lists | `scripts/make_recommendations.py`, `notebooks/02_baseline_model.ipynb` §2–§4b |
| Honest evaluation: metric, validation setup, point of comparison | Notebook §5–§6b; [`reports/validation_baseline.md`](reports/validation_baseline.md); [`reports/validation_model_comparison.md`](reports/validation_model_comparison.md) |
| What drives the recommendations and where they fail | Notebook §7; [`docs/design/baseline_selection.md`](docs/design/baseline_selection.md) ("Honest caveats") |
| Validate the data before trusting it | [`notebooks/01_eda.ipynb`](notebooks/01_eda.ipynb), [`reports/eda_findings.md`](reports/eda_findings.md) |

**Evaluation in one paragraph.** Lists are built at a cutoff (the 1st of a month) from earlier events only and judged on the following month. Train cutoffs are Jan/Feb/Mar 2026; validation is April; the test month (May) was run **once**, at the end (`scripts/final_test_run.py`; a lock file prevents a second run). The gate metric is `value@5`: 1 point per listed merchant the user engaged with and already knew, 3 points if it was new to them. Recall, Precision, MRR and NDCG (any interaction and orders) are monitors, along with segment and discovery-only views. The points of comparison are popularity and repeat-only. Leakage is guarded by a single data gate, a val/test access lock, and tests that delete the future and require identical lists.

**Headline results: held-out test month (May 2026; 1,850 scored users; run once, settings fixed beforehand)**

| Model | Gate value@5 | Recall@5 | Recall@5 (orders) | Recall on no-history merchants |
|---|---|---|---|---|
| **Baseline** | 0.974 [0.928, 1.020] | 0.406 | 0.413 | 0.205 |
| Baseline without exploration slot | 0.954 | 0.405 | 0.412 | 0.000 |
| Repeat only | 1.001 [0.962, 1.039] | 0.453 | 0.464 | 0.000 |
| ALS (raw, untuned) | 0.777 | 0.327 | 0.332 | 0.000 |
| Popularity | 0.505 | 0.180 | 0.189 | 0.000 |

Full tables: [`reports/test_results.md`](reports/test_results.md). Validation month (April): [`reports/validation_baseline.md`](reports/validation_baseline.md), [`reports/validation_model_comparison.md`](reports/validation_model_comparison.md).

Honest reading:
- The baseline clearly beats popularity (gate +0.468 [+0.428, +0.516]) and untuned ALS (+0.196 [+0.150, +0.244]).
- It does **not** beat repeat-only: gate −0.027 [−0.061, +0.011] (not significant), Recall@5 −0.046 [−0.056, −0.035]. It trades recall for discovery and new-merchant exposure.
- The exploration slot held up on the independent month: gate +0.019 [+0.000, +0.039] over the same model without it, and recall on no-history merchants 0.000 → 0.205.
- Every model scores lower in May than on train folds or validation (baseline gate 1.08–1.20 → 1.08 → 0.97). May has more new-to-user demand (1,988 of 4,487 positives), much of it on merchants launched in the previous two weeks.

## 2. The affinity file: validated, then excluded
The "feature store" affinity export is a snapshot from **after** the end of the log: pairs active since 2026-04-02 are in it ~100% of the time, and its top-5 "predicts" April/May at 0.99. It is used nowhere (evidence: `reports/eda_findings.md` §3, `notebooks/01_eda.ipynb` §8).

## 3. Prompts
- [`docs/prompts/PROMPTS.md`](docs/prompts/PROMPTS.md): the initial prompt (P01) and every critical prompt (P02–P34), quoted as typed, each with what it steered.
- [`docs/prompts/raw_prompt_log.md`](docs/prompts/raw_prompt_log.md): every prompt verbatim, logged automatically by a hook.
- Code is annotated with the prompt and decision that drove it (`# P25`, `# DECISION D21`, `# PIT CRITICAL`).

## 4. Write-up
- **[`human-input/questionnaire.md`](human-input/questionnaire.md): the author's answers to the brief's questions.**
  - *Revised after submission (2026-12-07).* The author ran out of time in the session and tidied this write-up afterwards. Only this file and this note changed; code, model and results are untouched. The as-submitted version is commit `b75e67b`.
- **[`docs/corrections.md`](docs/corrections.md): what the AI got wrong and the prompt that caught it** (C1–C31). Examples: the leaky affinity table could not be fixed by a row-level cut (C4); a mislabelled confidence interval and wrong figures (C30); building ahead of a decision (C26).
- **[`docs/future_work.md`](docs/future_work.md): what to do next with more time** (FW1–FW12): distribution-matched validation, cold-start merchants, point-in-time affinity, a learned hybrid/reranker.
- [`docs/decisions.md`](docs/decisions.md): the decisions the author kept (D1–D25), each with the quote that set it.

## 5. AI setup (committed)
| File | Role |
|---|---|
| [`AGENTS.md`](AGENTS.md), [`CLAUDE.md`](CLAUDE.md) | Project rules: no scope creep, point-in-time always, val/test freeze, DRY, verify before claiming |
| `.claude/settings.json`, `.claude/hooks/log_prompt.py` | Hook that logs every prompt verbatim |
| `scripts/review_with_codex.sh`, [`docs/reviews/`](docs/reviews/) | Cross-model review gate: OpenAI Codex reviewed the eval plan, the implementation and the reported results; each review is saved with a triage |

Tools: Claude Code (Claude Fable/Opus) for building; Codex (`gpt-6.2-sol`) as an independent reviewer. User-level skills used but not in the repo: `recsys-architect`, `dataviz`.

## 6. Conversation history
Full Claude Code conversation export: [`docs/conversation/2026-12-06-215225-conversation-history.txt`](docs/conversation/2026-12-06-215225-conversation-history.txt).

## 7. Known limitations
- **Production lists for June 2026 are not generated.** The lists in `reports/` are built as of 2026-03-01 from train-period data. Refitting on all history and emitting June lists is the remaining step.
- The exploration rule and the new-merchant analyses were designed on validation (April), because the train period has no merchant launches. April is not an independent check of them.
- The baseline is not significantly better than repeat-only on the gate; `n_repeat = 3` was kept deliberately rather than tuned (4 + 1 scored higher on train folds).
- `scripts/embed_merchants_bge.py` and the scripts that read its output need `fastembed` outside the project environment.

## Repo map
| Path | What |
|---|---|
| `src/shopback_rec/` | `config`, `data` (access lock), `snapshot` (point-in-time gate), `metrics`, `segments`, `evaluate`, `pit`, `runner`, `models/` |
| `tests/` | 119 tests: hand-computed cases, boundary instants, leak fixtures, an independent re-implementation of the model |
| `notebooks/` | `01_eda.ipynb`, `02_baseline_model.ipynb` |
| `reports/` | EDA findings, model comparisons, validation results, experiments |
| `docs/` | Brief, eval spec, decisions, corrections, future work, prompts, reviews, checklists |
| `scripts/` | Runnable entry points and exploratory experiments |
| `runs/` | Log of every evaluation run and every access to held-out data |

## Git workflow note
This take-home is committed straight to `main` for speed. In a real team setting, work would go on a `dev` / `feature/<name>` branch with a reviewed pull request (CI running `uv run pytest`) before merging to `main`.

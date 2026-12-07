# ShopBack take-home: merchant recommendation (top-5 per user)

Brief: [`docs/INSTRUCTIONS.md`](docs/INSTRUCTIONS.md). This README is organised around what the brief asks for.

## 1. Code: how to run it
```bash
uv sync                                                    # Python >=3.11 environment from uv.lock
uv run python scripts/make_recommendations.py              # top-5 list per user -> reports/recommendations_2026-03-01.csv
uv run pytest -q                                           # 119 tests, ~5 s
uv run jupyter lab notebooks/02_baseline_model.ipynb       # run the model, inspect users, evaluate (or: nbconvert --execute)
uv run python scripts/validate_baseline.py                 # train folds + validation month -> reports/validation_baseline.md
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

**Evaluation in one paragraph.** Lists are built at a cutoff (the 1st of a month) from earlier events only and judged on the following month. Train cutoffs are Jan/Feb/Mar 2026; validation is April; **test (May) is still locked and has not been run**. The gate metric is `value@5`: 1 point per listed merchant the user engaged with and already knew, 3 points if it was new to them. Recall, Precision, MRR and NDCG (any interaction and orders) are monitors, along with segment and discovery-only views. The points of comparison are popularity and repeat-only. Leakage is guarded by a single data gate, a val/test access lock, and tests that delete the future and require identical lists.

**Headline results (validation month, April 2026; 1,852 scored users)**

| Model | Gate value@5 | Recall@5 | Recall@5 (orders) | Discovery-only Recall@5 |
|---|---|---|---|---|
| **Baseline** | 1.082 [1.037, 1.128] | 0.441 | 0.450 | 0.130 (kNN new slots) |
| Repeat only | 1.080 | 0.490 | 0.499 | — |
| ALS (raw, untuned) | 0.867 | 0.368 | 0.378 | 0.098 |
| Popularity | 0.593 | 0.209 | 0.216 | 0.091 |
| Content-based (category) | 0.518 | 0.214 | 0.229 | 0.041 |

Honest reading: the baseline clearly beats popularity, content-based and untuned ALS. It does **not** beat repeat-only on the gate with confidence, and it gives up ~0.05 recall to it in exchange for discovery and new-merchant exposure. No model reached merchants with no history until the exploration slot (recall on those: 0.000 → 0.076).

## 2. The affinity file: validated, then excluded
The "feature store" affinity export is a snapshot from **after** the end of the log: pairs active since 2026-04-02 are in it ~100% of the time, and its top-5 "predicts" April/May at 0.99. It is used nowhere (evidence: `reports/eda_findings.md` §3, `notebooks/01_eda.ipynb` §8).

## 3. Prompts
- [`docs/prompts/PROMPTS.md`](docs/prompts/PROMPTS.md): the initial prompt (P01) and every critical prompt (P02–P34), quoted as typed, each with what it steered.
- [`docs/prompts/raw_prompt_log.md`](docs/prompts/raw_prompt_log.md): every prompt verbatim, logged automatically by a hook.
- Code is annotated with the prompt and decision that drove it (`# P25`, `# DECISION D21`, `# PIT CRITICAL`).

## 4. Write-up
- **[`human-input/questionnaire.md`](human-input/questionnaire.md): the author's answers to the brief's questions.**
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
The full Claude Code conversation export is to be added under `docs/conversation/` (`/export`).

## 7. Known limitations
- **Test month (May) not run.** The single held-out run and the production lists for June are the remaining step.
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

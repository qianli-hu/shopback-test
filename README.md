# ShopBack take-home: merchant recommendation (top-5 per user)

**Status:** EDA done · evaluation framework (spec v0.5) implemented and tested · **no models yet** (awaiting go-ahead).

## Quick start
```bash
uv sync                                                                          # Python ≥3.11 env from uv.lock
uv run pytest -q                                                                 # 78 framework tests
uv run python scripts/eval_smoke.py                                              # smoke run on train fold (sanity bounds only)
```

## Where things are
| Path | What |
|---|---|
| `docs/INSTRUCTIONS.md` | The assessment brief |
| `notebooks/01_eda.ipynb` | EDA. Every claim tagged [VERIFIED] / [ASSUMPTION] / [RISK] |
| `reports/eda_findings.md` | One-page summary of findings + proposed horizon/split |
| `reports/figures/` | Figures saved by the notebooks |
| `src/shopback_rec/` | Eval framework: `config`, `data` (access freeze), `snapshot` (PIT gate), `metrics`, `segments`, `evaluate`, `pit`, `runner`, `sanity` |
| `tests/` | Synthetic hand-verified cases + real-data access checks |
| `docs/design/eval_framework_proposal.md` | Evaluation framework spec (split, PIT, metrics, segments) |
| `docs/decisions.md` · `docs/corrections.md` · `docs/future_work.md` | Decision register · changes of direction · future work |
| `docs/prompts/PROMPTS.md` | Curated initial + critical prompts and what each steered |
| `docs/prompts/raw_prompt_log.md` | Every prompt, verbatim (auto-logged by hook) |
| `docs/checklists/` | (1) submission checklist · (2) open decisions & write-up questions |
| `AGENTS.md`, `CLAUDE.md`, `.claude/`, `scripts/review_with_codex.sh` | AI setup: principles, prompt-logging hook, cross-model review gate |
| `docs/reviews/` | Codex review of the eval plan + triage |

## Headline finding so far
The "production feature store" affinity table is a snapshot taken **after** the end of the interaction log. Pairs active since **2026-04-02** are in it ~100% of the time (vs ~65–70% before), and it "predicts" April/May 2026 at HitRate@5 ≈ 0.99, against ≈ 0.71–0.74 for an honest history baseline. It is excluded from all backtests (see `reports/eda_findings.md` §3).

## AI setup
- **Claude Code** with project `CLAUDE.md` (rules: prompt logging, claim tagging, time discipline, affinity leak).
- **Hook** `.claude/hooks/log_prompt.py` (`UserPromptSubmit`) appends each prompt verbatim to `docs/prompts/raw_prompt_log.md`.
- User-level skills used (outside the repo): `recsys-architect` (RecSys pipeline/eval persona) and `dataviz` (chart conventions).

## Git workflow note
This take-home is committed straight to `main` for speed (owner's call, P15). In a real team setting, work would go on a `dev` / `feature/<name>` branch with a pull request and review (CI running `uv run pytest`) before merging to `main`.

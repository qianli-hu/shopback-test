# Checklist 1 — What to submit

Derived from `docs/INSTRUCTIONS.md` ("What to Submit" + "Minimum bar"). Tick as completed.

## A. Minimum bar ("done" submission)
- [ ] Working, runnable recommender producing a **top-5 merchant list per user** (all 2,500 users, including the 7 with no interactions)
- [ ] Output file of the final lists (e.g. `reports/recommendations_2026-06.csv`: `user_id, rank, merchant_id`)
- [ ] **Honest evaluation**:
  - [ ] a metric (and why it fits top-5 lists)
  - [ ] a validation setup that respects time (lists built only from data before the cutoff, judged on what happens after)
  - [ ] a **justified point of comparison** (baseline/s)
- [ ] **What drives the recommendations** (short explanation of the signals)
- [ ] **Where it fails**: which users / merchants get poor lists, and why (e.g. low-activity users, new merchants, discovery vs repeat)

## B. Code
- [ ] Git repo link **or** zip
- [ ] It runs: **one-line command** or a notebook that executes top-to-bottom (state it in `README.md`)
- [ ] Pinned environment (`pyproject.toml` + `uv.lock`)
- [ ] Code annotated with the **prompt that drove each major step** (inline comments / module docstrings)
- [ ] Raw data validation runs on every load (`src/shopback_rec/data.py`)

## C. Project-level AI setup (assessed!)
- [ ] `CLAUDE.md` committed
- [ ] `.claude/settings.json` + `.claude/hooks/log_prompt.py` committed (auto prompt logging)
- [ ] Any other skills / subagents / slash commands used are committed or described in `README.md`
- [ ] Note that the generic `recsys-architect` and `dataviz` skills live outside the repo (user-level), with a brief description

## D. Prompts
- [ ] **Initial prompt, exactly as typed** → `docs/prompts/PROMPTS.md` P01 (+ verbatim in `raw_prompt_log.md`)
- [ ] **Critical prompts** at each decision point, quoted as-is (a handful):
  - [ ] exploring / sanity-checking the data
  - [ ] deciding what to do with each file (esp. the affinity table)
  - [ ] choosing metric + validation setup
  - [ ] catching / correcting something the AI got wrong
- [ ] Full raw log kept: `docs/prompts/raw_prompt_log.md`

## E. Write-up (≤ ~600 words, quote prompts where relevant): `WRITEUP.md`
- [ ] How did you frame the problem before prompting? (approach, each data file, success measure)
- [ ] How did you evaluate quality, against what comparison, and why? What did you do to trust the numbers?
- [ ] What did the AI get wrong, and which prompt caught/corrected it?
- [ ] What did you deliberately **not** delegate, and why?
- [ ] What would you do differently / next with more time?
- [ ] Word count checked (≤ ~600)

## F. Conversation history
- [ ] Export the full Claude Code conversation(s) (e.g. `/export`) → `docs/conversation/`
- [ ] Link/file referenced from `README.md`

## G. Final pre-submit checks
- [ ] Fresh clone → `uv sync` → run command works end-to-end
- [ ] Notebooks re-executed so outputs match code
- [ ] No secrets / personal data in repo
- [ ] Submitted within 48h

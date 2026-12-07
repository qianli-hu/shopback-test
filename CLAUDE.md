# CLAUDE.md

@AGENTS.md

## Claude-specific
- **Prompt log.** The `UserPromptSubmit` hook (`.claude/hooks/log_prompt.py`) appends every prompt verbatim to `docs/prompts/raw_prompt_log.md`. After any prompt that changes a decision, add a curated entry `Pnn` to `docs/prompts/PROMPTS.md`: quote it as typed (never polish it), then say what it steered. Reference `Pnn` in code comments for major steps.
- **Cross-model review gate.** Before implementing a new design, run `CODEX_MODEL=gpt-6.2-sol scripts/review_with_codex.sh <tag>`, then triage the findings in `docs/reviews/`. If anything CRITICAL survives triage, halt and discuss with the owner.
- **Ask, don't assume,** when a choice is the owner's (metric, scope, data usage). Record the answer in `docs/decisions.md`.

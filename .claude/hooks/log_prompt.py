#!/usr/bin/env python3
"""UserPromptSubmit hook: append every user prompt, verbatim, to docs/prompts/raw_prompt_log.md.

Why: the assessment requires the initial + critical prompts. Logging by hook means no prompt is
lost or paraphrased; docs/prompts/PROMPTS.md is the curated, annotated view built from this log.
Never blocks the prompt: any error is swallowed and the hook exits 0.
"""
import json
import os
import sys
from datetime import datetime
from pathlib import Path

try:
    payload = json.load(sys.stdin)
    prompt = payload.get("prompt", "")
    root = Path(os.environ.get("CLAUDE_PROJECT_DIR") or payload.get("cwd") or ".")
    log = root / "docs" / "prompts" / "raw_prompt_log.md"
    log.parent.mkdir(parents=True, exist_ok=True)
    new = not log.exists()
    with log.open("a", encoding="utf-8") as f:
        if new:
            f.write("# Raw prompt log (auto-appended by .claude/hooks/log_prompt.py — do not edit)\n\n")
        ts = datetime.now().astimezone().isoformat(timespec="seconds")
        sid = str(payload.get("session_id", ""))[:8]
        f.write(f"---\n\n### {ts} · session `{sid}`\n\n````text\n{prompt}\n````\n\n")
except Exception:
    pass
sys.exit(0)

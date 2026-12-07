#!/usr/bin/env bash
# Cross-model review gate (P06): ask OpenAI Codex to adversarially review the eval plan
# before any implementation. Read-only sandbox; result saved next to the prompt.
# Usage: [CODEX_PROMPT=<file>] CODEX_MODEL=<slug> [CODEX_EFFORT=medium] [CODEX_TIER=priority] scripts/review_with_codex.sh [tag]
#   CODEX_TIER=priority is Codex "Fast" mode (2x speed).
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
MODEL="${CODEX_MODEL:?set CODEX_MODEL to the Codex model slug}"
EFFORT="${CODEX_EFFORT:-medium}"
TIER="${CODEX_TIER:-priority}"
TAG="${1:-eval_v0.4}"
PROMPT_FILE="${CODEX_PROMPT:-$ROOT/docs/reviews/codex_eval_review_prompt.md}"
OUT="$ROOT/docs/reviews/codex_review_${TAG}.md"

codex exec \
  --cd "$ROOT" \
  --sandbox read-only \
  --model "$MODEL" \
  -c model_reasoning_effort="$EFFORT" \
  -c service_tier="$TIER" \
  --output-last-message "$OUT.tmp" \
  "$(cat "$PROMPT_FILE")" </dev/null

{
  echo "# Codex review: ${TAG}"
  echo
  echo "_Model: \`${MODEL}\` · reasoning effort: \`${EFFORT}\` · tier: \`${TIER}\` · $(date -u +%Y-%m-%dT%H:%MZ) · prompt: \`${PROMPT_FILE#$ROOT/}\`_"
  echo
  cat "$OUT.tmp"
} > "$OUT"
rm -f "$OUT.tmp"
echo "saved: $OUT"

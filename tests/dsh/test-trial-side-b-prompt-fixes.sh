#!/usr/bin/env bash
# Remediation of the trial side b prompts (review round 1: C-F1, C-F2, C-F4). The Red prompt script stays
# as it is. Every check reads one named line and looks for fixed text. The script reads repository files only.
#
# Usage: bash tests/dsh/test-trial-side-b-prompt-fixes.sh
set -uo pipefail

HERE="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
REPO_ROOT="$(cd -- "$HERE/../.." && pwd)"

PASS_COUNT=0
FAIL_COUNT=0
pass() { PASS_COUNT=$((PASS_COUNT + 1)); printf 'PASS: %s\n' "$1"; }
fail() { FAIL_COUNT=$((FAIL_COUNT + 1)); printf 'FAIL: %s\n' "$1"; }
check() { local label="$1"; shift; if "$@"; then pass "$label"; else fail "$label"; fi; }

first_line() { # file pattern
  [[ -f "$1" ]] || return 0
  grep -m1 -E -e "$2" -- "$1" 2>/dev/null || true
}
has_text() { grep -qF -e "$2" <<<"$1"; }

CODER="$REPO_ROOT/agents/coder-orchestrator.md"
ORCH="$REPO_ROOT/agents/measure-orchestrator.md"
LITERAL='Duel: d-<id> side b'

REVIEW="$(first_line "$ORCH" '^Review duel')"
STEP4B="$(first_line "$CODER" '^[[:space:]]+b\.[[:space:]]')"
STEP4C="$(first_line "$CODER" '^[[:space:]]+c\.[[:space:]]')"

check "C-F1a the review duel line names the literal marker line" has_text "$REVIEW" "$LITERAL"
check "C-F1b the review duel line keeps the marker_b key" has_text "$REVIEW" 'marker_b'
check "C-F1c step 4 b of the coder prompt names the literal marker line" has_text "$STEP4B" "$LITERAL"
check "C-F1d step 4 b of the coder prompt keeps the marker_b key" has_text "$STEP4B" 'marker_b'
check "C-F1e the review duel line says once, alone on its own line" has_text "$REVIEW" 'once, alone on its own line'
check "C-F1f step 4 b says once, alone on its own line" has_text "$STEP4B" 'once, alone on its own line'

check "C-F2a the review duel line says an open or offered duel" has_text "$REVIEW" 'an open or offered duel'
check "C-F2b step 4 c says an open or offered duel" has_text "$STEP4C" 'an open or offered duel'
check "C-F2c the review duel line has no bare open duel wording" \
  bash -c '! grep -qF -e "side b of an open duel" <<<"$1"' _ "$REVIEW"

check "C-F4a the review duel line says the rule covers measure-* spawns only" has_text "$REVIEW" 'covers `measure-*` spawns only'
check "C-F4b the review duel line names the small duel and coder" has_text "$REVIEW" 'a `small` maker duel side b spawns `coder`, which the guard does not check'
check "C-F4c step 4 c says the small role spawns coder, which the guard does not check" \
  has_text "$STEP4C" 'The `small` role spawns `coder`, which the guard does not check.'

printf '=== Total: %d checks (PASS=%d, FAIL=%d) ===\n' "$((PASS_COUNT + FAIL_COUNT))" "$PASS_COUNT" "$FAIL_COUNT"
((FAIL_COUNT == 0))

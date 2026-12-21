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

DUELS="$(first_line "$ORCH" '^Duels are live')"
TASK='--task "<the first 300 characters of the brief>"'

# F1 of the phase acceptance: a maker pick names its check, so the duel tool keeps the trial candidates.
check "F1a the duels line gives the checked pick of red" has_text "$DUELS" "duel pick red --json --checked-by test $TASK"
check "F1b the duels line gives the checked pick of green" has_text "$DUELS" "duel pick green --json --checked-by test $TASK"
check "F1c the duels line gives the checked pick of small" has_text "$DUELS" "duel pick small --json --checked-by test $TASK"
check "F1d the duels line gives the checked pick of record" has_text "$DUELS" "duel pick record --json --checked-by test $TASK"
check "F1g the duels line names no maker pick with --checked-by gate" \
  bash -c '! grep -qF -e "--checked-by gate" <<<"$1"' _ "$DUELS"
check "F1h the duels line says test means the same verification commands on both worktrees" \
  has_text "$DUELS" 'test` means the same verification commands run on both worktrees.'
check "F1e the duels line says a plain pick passes none for red, small, and record, and drops trial candidates" \
  has_text "$DUELS" 'A plain pick passes `--checked-by none` for `red`, `small`, and `record`, and the duel tool then leaves out the trial candidates; always pass the explicit check.'
check "F1f the duels line says to use the route, the run_id, and the duel object of that pick" \
  has_text "$DUELS" 'Use the `route`, the `run_id`, and the `duel` object of that pick.'

# F2 of the phase acceptance: a trial duel sends only side a findings to remediation.
check "F2a the review duel line keeps the ordinary rule" \
  has_text "$REVIEW" 'For an ordinary duel, `apply: fail` sends the blocking findings of either reviewer to remediation.'
check "F2b the review duel line limits a trial duel to the findings of side a" \
  has_text "$REVIEW" 'For a trial duel (`duel.class` is `trial`), `apply: fail` sends only the findings of side a to remediation'
check "F2c the review duel line records side b for ranking only" has_text "$REVIEW" 'records side b for ranking only'
check "F2d the review duel line has no unqualified either reviewer rule" \
  bash -c '! grep -qF -e "apply: fail\` sends the blocking findings of either reviewer to remediation. \`apply: repeat" <<<"$1"' _ "$REVIEW"

# A-R9-1 of review A (narrowed FR-1): the side b requirement covers only a trial route that is not on the role's
# approved routes. A trial route on them is an ordinary pick and needs no marker.
check "A-R9-1a the review duel line limits the side b requirement to a trial route off the approved routes of the role" \
  has_text "$REVIEW" 'requires side b only for a trial route that is not on the approved routes of the role'
check "A-R9-1b step 4 c limits the side b requirement to a trial route off the approved routes of the role" \
  has_text "$STEP4C" 'requires side b only for a trial route that is not on the approved routes of the role'
check "A-R9-1c the review duel line says a trial route on the approved routes is an ordinary pick" \
  has_text "$REVIEW" 'A trial route on the approved routes of the role is an ordinary pick'
check "A-R9-1d step 4 c says a trial route on the approved routes is an ordinary pick" \
  has_text "$STEP4C" 'A trial route on the approved routes of the role is an ordinary pick'
check "A-R9-1e the review duel line says a route that ra-quota pick hands out needs no marker" \
  has_text "$REVIEW" 'a route that `ra-quota pick` hands out, such as an exempt trial route, needs no marker'
check "A-R9-1f step 4 c says a route that ra-quota pick hands out needs no marker" \
  has_text "$STEP4C" 'a route that `ra-quota pick` hands out, such as an exempt trial route, needs no marker'
check "A-R9-1g the review duel line has no unqualified approves a trial route only" \
  bash -c '! grep -qF -e "measure-guard approves a trial route only" <<<"$1"' _ "$REVIEW"
check "A-R9-1h step 4 c has no unqualified approves a trial route only" \
  bash -c '! grep -qF -e "measure-guard approves a trial route only" <<<"$1"' _ "$STEP4C"

printf '=== Total: %d checks (PASS=%d, FAIL=%d) ===\n' "$((PASS_COUNT + FAIL_COUNT))" "$PASS_COUNT" "$FAIL_COUNT"
((FAIL_COUNT == 0))

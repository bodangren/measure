#!/usr/bin/env bash
# FR-3, FR-4, FR-5 fold-in, A11: the prompt text and the docs of the trial side b.
#
# Every check reads one named line, not the whole file, and looks for whole-word
# tokens (A7). The script reads repository files only and writes nothing: the
# home folder of the temporary world is never used, and the real home folder is
# never touched.
#
# Usage: bash tests/dsh/test-trial-side-b-prompts.sh
set -uo pipefail

HERE="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
REPO_ROOT="$(cd -- "$HERE/../.." && pwd)"

PASS_COUNT=0
FAIL_COUNT=0
RESULTS=()

pass() { RESULTS+=("PASS: $1"); PASS_COUNT=$((PASS_COUNT + 1)); printf 'PASS: %s\n' "$1"; }
fail() { RESULTS+=("FAIL: $1"); FAIL_COUNT=$((FAIL_COUNT + 1)); printf 'FAIL: %s\n' "$1"; }

# Runs one check. The command must exit 0.
check() { # label command...
  local label="$1"; shift
  printf '=== %s ===\n' "$label"
  if "$@"; then pass "$label"; else fail "$label"; fi
}

# The first line of the file that matches the pattern; empty when none matches.
first_line() { # file pattern
  [[ -f "$1" ]] || return 0
  grep -m1 -E -e "$2" -- "$1" 2>/dev/null || true
}

# True when the text holds the token as a whole word.
has_word() { # text token
  grep -qwF -e "$2" <<<"$1"
}

# True when the text holds every token of the list as a whole word.
has_words() { # text token...
  local text="$1" token
  shift
  for token in "$@"; do
    if ! has_word "$text" "$token"; then
      printf 'missing token: %s\n' "$token" >&2
      return 1
    fi
  done
  return 0
}

# --- The temporary world ------------------------------------------------------

if [[ -d /tmp/opencode ]]; then export TMPDIR=/tmp/opencode; fi
W="$(mktemp -d -t measure-trial-prompts.XXXXXX)"
trap 'rm -rf -- "$W"' EXIT
export HOME="$W/home"
export XDG_CONFIG_HOME="$HOME/.config" XDG_STATE_HOME="$HOME/.local/state"
export GIT_CONFIG_NOSYSTEM=1
case "$HOME" in
  "$W"/*) ;;
  *)
    printf 'unsafe HOME outside the temporary world: %s\n' "$HOME" >&2
    exit 1
    ;;
esac
mkdir -p "$HOME"

CODER_PROMPT="$REPO_ROOT/agents/coder-orchestrator.md"
ORCH_PROMPT="$REPO_ROOT/agents/measure-orchestrator.md"
README="$REPO_ROOT/README.md"
TECH_STACK="$REPO_ROOT/measure/tech-stack.md"
PLUGIN_README="$REPO_ROOT/plugins/opencode-measure-guard/README.md"

# --- P1: the coder prompt -----------------------------------------------------

check "P1a the coder prompt exists and is not empty" test -s "$CODER_PROMPT"

STEP4C="$(first_line "$CODER_PROMPT" '^[[:space:]]+c\.[[:space:]]')"
printf 'step 4 c line: %s\n' "$STEP4C"

check "P1b the step 4 c line names a trial route" has_word "$STEP4C" 'trial'
check "P1c the step 4 c line holds the never skip rule" has_word "$STEP4C" 'Never skip a trial side b'
check "P1d the step 4 c line names red, green, small, and record" \
  has_words "$STEP4C" 'red' 'green' 'small' 'record'

GUARDRAIL="$(first_line "$CODER_PROMPT" 'Metered pay-per-token routes')"
printf 'cost guardrail line: %s\n' "$GUARDRAIL"

check "P1e the cost guardrail line names the stage trial" has_word "$GUARDRAIL" 'stage `trial`'
check "P1f the cost guardrail line holds the never refuse rule" has_word "$GUARDRAIL" 'never refuse'

# --- P2 and P3: the orchestrator prompt ---------------------------------------

DUELS_LINE="$(first_line "$ORCH_PROMPT" '^Duels are live')"
printf 'duels line: %s\n' "$DUELS_LINE"

check "P2a the duels line names red, green, small, and record" \
  has_words "$DUELS_LINE" 'red' 'green' 'small' 'record'

check "P2b the duels line names the coder prompt" has_word "$DUELS_LINE" 'coder-orchestrator.md'

check "P2c the duels line names the coder duel steps" has_word "$DUELS_LINE" 'step 4 a to f'

check "P2d the duels line names the red, green, and closeout agents" \
  has_words "$DUELS_LINE" 'measure-mid-red' 'measure-jr-green' 'measure-closeout'

REVIEW_LINE="$(first_line "$ORCH_PROMPT" '^Review duel')"
printf 'review duel line: %s\n' "$REVIEW_LINE"

check "P3a the review duel line names the trial class" has_word "$REVIEW_LINE" 'trial'

check "P3b the review duel line names the non deciding side b" has_word "$REVIEW_LINE" 'non-deciding'

check "P3c the review duel line holds the never skip rule" has_word "$REVIEW_LINE" 'never skip'

check "P3d the review duel line holds the not approved rule" has_word "$REVIEW_LINE" 'not approved'

check "P3e the review duel line names the stage file" has_word "$REVIEW_LINE" 'stages.json'

check "P3f the review duel line names the marker" has_word "$REVIEW_LINE" 'marker_b'

# --- P4: rule 4 ---------------------------------------------------------------

RULE4="$(first_line "$ORCH_PROMPT" 'Metered pay-per-token models need Daniel')"
printf 'rule 4 line: %s\n' "$RULE4"

check "P4a rule 4 holds the approval sentence" \
  has_word "$RULE4" "Metered pay-per-token models need Daniel's approval."

check "P4b rule 4 names the stage trial on the same line" has_word "$RULE4" 'stage `trial`'

# --- P5: the fold-in sentinels ------------------------------------------------

check "P5a the orchestrator prompt names the duel pick script" \
  has_word "$(cat -- "$ORCH_PROMPT")" 'scripts/jobs/duel pick'

check "P5b the orchestrator prompt names the duel result script" \
  has_word "$(cat -- "$ORCH_PROMPT")" 'scripts/jobs/duel result'

check "P5c the orchestrator prompt names the duel settle script" \
  has_word "$(cat -- "$ORCH_PROMPT")" 'scripts/jobs/duel settle'

check "P5d the orchestrator prompt names the ra-quota record script" \
  has_word "$(cat -- "$ORCH_PROMPT")" 'scripts/jobs/ra-quota record'

check "P5e the orchestrator prompt names the exclusions script" \
  has_word "$(cat -- "$ORCH_PROMPT")" 'measure_exclusions.py'

check "P5f the orchestrator prompt names the tag form" \
  has_word "$(cat -- "$ORCH_PROMPT")" '--tag "<track_id> P<n>"'

check "P5g the orchestrator prompt holds no plan tiers heading" \
  bash -c '! grep -qF -e "### Plan tiers" -- "$1"' _ "$ORCH_PROMPT"

# --- P6: the docs -------------------------------------------------------------

README_ROWS="$(grep -E '^\|.*agents/' -- "$README" 2>/dev/null || true)"
printf 'readme rows: %s\n' "$README_ROWS"

check "P6a the readme install table names coder-orchestrator.md or the trial side b rule" \
  bash -c 'grep -qF -e "coder-orchestrator.md" <<<"$1" || grep -qiF -e "trial side b" <<<"$1"' _ "$README_ROWS"

TECH_ROW="$(first_line "$TECH_STACK" '^\| OpenCode plugin')"
printf 'tech stack row: %s\n' "$TECH_ROW"

check "P6b the tech stack opencode row names coder-orchestrator.md or the trial side b rule" \
  bash -c 'grep -qF -e "coder-orchestrator.md" <<<"$1" || grep -qF -e "trial side b" <<<"$1"' _ "$TECH_ROW"

SPAWN_PARAGRAPH="$(first_line "$PLUGIN_README" 'Role spawn routes')"
printf 'role spawn paragraph: %s\n' "$SPAWN_PARAGRAPH"

check "P6c the plugin readme role spawn paragraph names coder-orchestrator.md or the trial side b rule" \
  bash -c 'grep -qF -e "coder-orchestrator.md" <<<"$1" || grep -qF -e "trial side b" <<<"$1"' _ "$SPAWN_PARAGRAPH"

# --- Summary ------------------------------------------------------------------

printf '=== Total: %d checks (PASS=%d, FAIL=%d) ===\n' "$((PASS_COUNT + FAIL_COUNT))" "$PASS_COUNT" "$FAIL_COUNT"
if ((FAIL_COUNT > 0)); then
  exit 1
fi
exit 0

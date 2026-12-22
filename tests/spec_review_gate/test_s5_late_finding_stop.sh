#!/usr/bin/env bash
# S5 contract test: one round limit, counted for the phase (track
# measure_gate_run_cuts_20261222, step 2). It replaces the late-finding stop rule.
#
# Defenses: A4 (every extract is asserted non-empty before a search), A3 (no count
# assertions), A7 (exact fixed strings, no exclusion filter; each removed phrase
# is searched only after its file is asserted non-empty).
set -uo pipefail

ROOT="$(cd "$(dirname "$0")/../.." && pwd)"
CONTRACTS="$ROOT/skills/measure-orchestrator/references/contracts.md"
SKILL="$ROOT/skills/measure-orchestrator/SKILL.md"
REVIEW_A="$ROOT/agents/measure-review-a-correctness.md"
REVIEW_B="$ROOT/agents/measure-review-b-security.md"
REVIEW_C="$ROOT/agents/measure-review-c-ux-api.md"
ADVERSARIAL="$ROOT/agents/measure-adversarial-testing.md"
PHASE_ACC="$ROOT/agents/measure-phase-acceptance.md"
FINAL_ACC="$ROOT/agents/measure-final-acceptance.md"

FAILED=0
PASS_COUNT=0
FAIL_COUNT=0
RESULTS=()
pass() { RESULTS+=("PASS: $1"); PASS_COUNT=$((PASS_COUNT + 1)); echo "PASS: $1"; }
fail() { RESULTS+=("FAIL: $1"); FAIL_COUNT=$((FAIL_COUNT + 1)); FAILED=1; echo "FAIL: $1"; }

TMP="$(mktemp -d)"
if [ -z "$TMP" ] || [ ! -d "$TMP" ]; then
  echo "FAIL: mktemp -d failed; no fixture can be built"
  echo "=== Total: 1 checks (PASS=0, FAIL=1) ==="
  exit 1
fi
trap 'rm -rf "$TMP"' EXIT

blank() { [ -z "${1//[[:space:]]/}" ]; }

# flat TEXT: collapse newlines and runs of spaces to single spaces
flat() { printf '%s\n' "$1" | tr '\n' ' ' | sed -E 's/[[:space:]]+/ /g'; }

# holds LABEL FILE STRING: pass when the non-empty FILE holds STRING
holds() {
  echo "=== $1 ==="
  if [ ! -s "$2" ]; then fail "$1: file is missing or empty ($2)"
  elif grep -qF -- "$3" "$2"; then pass "$1"
  else fail "$1: missing [$3]"; fi
}

# lacks LABEL FILE STRING: pass when the non-empty FILE does not hold STRING
lacks() {
  echo "=== $1 ==="
  if [ ! -s "$2" ]; then fail "$1: file is missing or empty ($2)"
  elif grep -qiF -- "$3" "$2"; then fail "$1: still holds [$3]"
  else pass "$1"; fi
}

RULE="$(awk '/^\*\*Round limit\.\*\*/ { p = 1 } /^## / { p = 0 } p { print }' "$CONTRACTS" 2>/dev/null)"
rule() {
  echo "=== $1 ==="
  if blank "$RULE"; then fail "$1: contracts.md has no '**Round limit.**' rule"
  elif [[ "$(flat "$RULE")" == *"$2"* ]]; then pass "$1"
  else fail "$1: missing [$2]"; fi
}
rule 'the count is per phase' 'The count is per phase.'
rule 'a failed fix round is defined' 'A failed fix round is a fix commit, also of tests only, whose re-review or phase acceptance has a blocking finding.'
rule 'round 2 reads the fixes' 'Round 2 is the re-review of the fixes.'
rule 'open findings become cards after round 2' 'After round 2, each open point that does not lose data, open access, or break a user'\''s step becomes a follow-up card'
rule 'an unmet criterion becomes a card too' 'also an unmet acceptance criterion.'
rule 'the carried line' '`- Carried <role> at <head>: <card> (no access, data, or user-step fault)`'
rule 'an access, data, or user-step fault holds the phase' 'An open access fault, data fault, or user-step fault holds the phase until it is fixed.'
rule 'other wrong output is no fault' 'Other wrong output is none of these.'
rule 'disputes still go to the user' 'A kept CONTEST item and an ESCALATE item still go to the user.'

holds 'SKILL.md points to the round limit' "$SKILL" 'Apply the Round limit in `references/contracts.md`.'
for f in "$CONTRACTS" "$SKILL" "$REVIEW_A" "$REVIEW_B" "$REVIEW_C" "$ADVERSARIAL"; do
  lacks "no late-finding stop rule: ${f#"$ROOT"/}" "$f" 'late-finding'
  lacks "no count per component: ${f#"$ROOT"/}" "$f" 'for one component'
done
for f in "$PHASE_ACC" "$FINAL_ACC"; do
  holds "carried findings do not fail: ${f#"$ROOT"/}" "$f" 'moves to a card does not fail acceptance, also an unmet criterion, unless it is an access, data, or user-step fault.'
done

echo ""
echo "=== Results ==="
for r in "${RESULTS[@]}"; do echo "$r"; done
TOTAL=$((PASS_COUNT + FAIL_COUNT))
echo "=== Total: $TOTAL checks (PASS=$PASS_COUNT, FAIL=$FAIL_COUNT) ==="
exit "$FAILED"

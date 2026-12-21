#!/usr/bin/env bash
# S6 contract test: the fast check order and the two-patch round limit of the
# measure-orchestrator skill (PM order, 2026-12-22).
#
# Point 1: Reviews A, B, C, the adversarial pass, and the UX review (each one
#   that applies) start together on the Green HEAD. The orchestrator waits for
#   all of them. Green gets one brief with all blocking findings. No finding
#   goes to Green while another check still runs. The adversarial role commits
#   its tests only after the reviews of that HEAD end, or it works in its own
#   worktree. The adversarial pass needs no prerequisite result.
# Point 4: a re-review reads the changed lines and the routed findings only.
# Point 5: a phase with security, authorization, data loss, or payment work
#   keeps every check; no rule removes a check for it.
# Point 6: a large Green task (more than about 8 files, or one app) is split by
#   folder before the route pick, one commit for each part.
#
# Defenses: A4 (every extract is asserted non-empty before a compare or a
# search; a missing heading or block fails the check), A3 (no count assertions
# at all), A7 (exact fixed strings, each searched inside its own section or
# file, no exclusion filter).
set -uo pipefail

ROOT="$(cd "$(dirname "$0")/../.." && pwd)"
SKILL="$ROOT/skills/measure-orchestrator/SKILL.md"
CONTRACTS="$ROOT/skills/measure-orchestrator/references/contracts.md"
ORCH="$ROOT/agents/measure-orchestrator.md"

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

# section FILE HEADING STOP_REGEX: lines after the exact HEADING line up to the
# next line that matches STOP_REGEX (fence-aware; prints nothing when absent)
section() {
  awk -v h="$2" -v stop="$3" '
    /^[[:space:]]*```/ { fence = !fence }
    found == 0 { if (!fence && $0 == h) { found = 1 } ; next }
    !fence && $0 ~ stop { exit }
    { print }
  ' "$1" 2>/dev/null
}

# flat TEXT: collapse newlines and runs of spaces to single spaces
flat() { printf '%s\n' "$1" | tr '\n' ' ' | sed -E 's/[[:space:]]+/ /g'; }

# in_text LABEL TEXT STRING: pass when TEXT holds STRING (TEXT must be non-empty)
in_text() {
  echo "=== $1 ==="
  if blank "$2"; then fail "$1: the searched text is missing or empty"
  elif grep -qF -- "$3" <<< "$2"; then pass "$1"
  else fail "$1: missing [$3]"; fi
}

# in_flat LABEL TEXT STRING: like in_text, after whitespace collapse (for wrapped sentences)
in_flat() {
  echo "=== $1 ==="
  if blank "$2"; then fail "$1: the searched text is missing or empty"
  elif [[ "$(flat "$2")" == *"$3"* ]]; then pass "$1"
  else fail "$1: missing [$3]"; fi
}

# not_in_flat LABEL TEXT STRING: pass when TEXT does not hold STRING
not_in_flat() {
  echo "=== $1 ==="
  if blank "$2"; then fail "$1: the searched text is missing or empty"
  elif [[ "$(flat "$2")" == *"$3"* ]]; then fail "$1: still holds [$3]"
  else pass "$1"; fi
}

# ---------------------------------------------------------------------------
# Point 1: SKILL.md Role Order starts the checks together on the Green HEAD
ROLE_ORDER="$(section "$SKILL" '## Role Order' '^## ')"
echo "=== SKILL.md: the Role Order section is non-empty ==="
if blank "$ROLE_ORDER"; then fail "SKILL.md has no non-empty '## Role Order' section"; else pass "the Role Order section is non-empty"; fi

in_flat 'role order: the checks start together on the Green HEAD' "$ROLE_ORDER" 'start together on the Green HEAD.'
in_flat 'role order: the orchestrator waits for all checks' "$ROLE_ORDER" 'waits for all of them before it routes any finding.'
in_flat 'role order: Green gets one brief with all blocking findings' "$ROLE_ORDER" 'one brief with all blocking findings.'
in_flat 'role order: no finding routes while a check still runs' "$ROLE_ORDER" 'No finding goes to Green while another check of that HEAD still runs.'
in_flat 'role order: the adversarial commits after the reviews end or uses its own worktree' "$ROLE_ORDER" 'commits its tests only after the reviews of that HEAD end, or it works in its own worktree.'
not_in_flat 'role order: no old can-run-in-parallel sentence' "$ROLE_ORDER" 'can run in parallel'
not_in_flat 'role order: no old reviewed-HEAD sentence' "$ROLE_ORDER" 'run on the reviewed HEAD'

# ---------------------------------------------------------------------------
# Point 1: SKILL.md Prerequisite Check drops the adversarial pass
PREREQ="$(section "$SKILL" '## Prerequisite Check' '^## ')"
echo "=== SKILL.md: the Prerequisite Check section is non-empty ==="
if blank "$PREREQ"; then fail "SKILL.md has no non-empty '## Prerequisite Check' section"; else pass "the Prerequisite Check section is non-empty"; fi

in_flat 'prerequisite: the adversarial pass starts with the reviews' "$PREREQ" 'The adversarial pass starts with the reviews and needs no prerequisite result.'
in_flat 'prerequisite: only phase and final acceptance wait for PREREQ PASS' "$PREREQ" 'only after `PREREQ PASS`.'
echo "=== SKILL.md: the PREREQ PASS sentence no longer names the adversarial pass ==="
if blank "$PREREQ"; then fail "the Prerequisite Check section is missing or empty"
elif awk 'index($0, "PREREQ PASS") > 0 && index($0, "adversarial") > 0 { found = 1 } END { exit !found }' <<< "$PREREQ"; then
  fail "a Prerequisite Check line still holds both 'PREREQ PASS' and 'adversarial'"
else
  pass "no Prerequisite Check line holds both 'PREREQ PASS' and 'adversarial'"
fi

# ---------------------------------------------------------------------------
# Point 1: agents/measure-orchestrator.md carries the same order
CANON="$(sed -n '/^## Canonical Instructions/,/^## /p' "$ORCH" 2>/dev/null)"
echo "=== agents/measure-orchestrator.md: the Canonical Instructions section is non-empty ==="
if blank "$CANON"; then fail "agents/measure-orchestrator.md has no '## Canonical Instructions' section"; else pass "the Canonical Instructions section is non-empty"; fi

in_flat 'agents: the adversarial pass starts with the reviews' "$CANON" 'The adversarial pass starts with the reviews and needs no prerequisite result.'
echo "=== agents/measure-orchestrator.md: the prereq sentence no longer names the adversarial pass ==="
if blank "$CANON"; then fail "the Canonical Instructions section is missing or empty"
elif awk 'index($0, "measure_prereq.py") > 0 && index($0, "adversarial") > 0 { found = 1 } END { exit !found }' <<< "$CANON"; then
  fail "a Canonical Instructions line still holds both 'measure_prereq.py' and 'adversarial'"
else
  pass "no Canonical Instructions line holds both 'measure_prereq.py' and 'adversarial'"
fi

HANDOFF="$(sed -n '/^## Role Handoff Rules/,/^## /p' "$ORCH" 2>/dev/null)"
in_flat 'agents: the handoff rules start the checks together on the Green HEAD' "$HANDOFF" 'started together on the Green HEAD'
not_in_flat 'agents: no old parallel-then-adversarial order' "$HANDOFF" 'adversarial testing, UX browser review when applicable, and phase acceptance'

STEP9="$(awk '/^9\. / { f = 1 } f { print } f && /^10\. / { exit }' "$ORCH" 2>/dev/null)"
echo "=== agents/measure-orchestrator.md: procedure step 9 names the together order ==="
if blank "$STEP9"; then fail "procedure step 9 is missing or empty"
elif [[ "$(flat "$STEP9")" == *'together on the Green HEAD'* ]]; then pass "step 9 starts the checks together on the Green HEAD"
else fail "step 9 is missing [together on the Green HEAD]"; fi

# ---------------------------------------------------------------------------
# Point 4: the re-review scope in contracts.md
CONTRACTS_ALL="$(cat "$CONTRACTS" 2>/dev/null)"
REREVIEW="$(awk '/^\*\*Re-review scope\.\*\*/ { p = 1 } p { print } p && NF == 0 { exit }' "$CONTRACTS" 2>/dev/null)"
echo "=== contracts.md: the Re-review scope paragraph is non-empty ==="
if blank "$REREVIEW"; then fail "contracts.md has no '**Re-review scope.**' paragraph"; else pass "the Re-review scope paragraph is non-empty"; fi

in_flat 're-review: reads the changed lines and the routed findings only' "$REREVIEW" 'A re-review reads the changed lines and the routed findings only.'

# ---------------------------------------------------------------------------
# Point 5: a security, authorization, data loss, or payment phase keeps every check
in_flat 'role order: a security phase keeps every check' "$ROLE_ORDER" 'keeps every check.'
in_flat 'role order: no rule removes a check for it' "$ROLE_ORDER" 'No rule here removes a check for it.'

# ---------------------------------------------------------------------------
# Point 6: a large Green task splits by folder before the route pick
DELEGATION="$(section "$SKILL" '## Delegation' '^## ')"
in_flat 'delegation: a large Green task splits by folder' "$DELEGATION" 'Split a large Green task (more than about 8 files, or one app) by folder before the route pick, one commit for each part.'

MODEL_SEL_ORCH="$(sed -n '/^## Model selection/,/^## /p' "$ORCH" 2>/dev/null)"
in_flat 'agents: a large Green task splits by folder' "$MODEL_SEL_ORCH" 'Split a large Green task (more than about 8 files, or one app) by folder before the route pick, one commit for each part.'

# ---------------------------------------------------------------------------
# Closeout cleanup: a card or duel closes only when its garbage is gone
CLOSEOUT="$(section "$SKILL" '## Closeout Standard' '^## ')"
echo "=== SKILL.md: the Closeout Standard section is non-empty ==="
if blank "$CLOSEOUT"; then fail "SKILL.md has no non-empty '## Closeout Standard' section"; else pass "the Closeout Standard section is non-empty"; fi

in_flat 'closeout: garbage is gone before a card or duel closes' "$CLOSEOUT" 'A card or a duel closes only after the worktrees, the merged or replaced branches, and the scratch files that you or your roles made are gone.'

# ---------------------------------------------------------------------------
echo ""
echo "=== Results ==="
for r in "${RESULTS[@]}"; do echo "$r"; done
TOTAL=$((PASS_COUNT + FAIL_COUNT))
echo "=== Total: $TOTAL checks (PASS=$PASS_COUNT, FAIL=$FAIL_COUNT) ==="
exit "$FAILED"

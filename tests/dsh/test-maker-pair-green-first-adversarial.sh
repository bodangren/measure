#!/usr/bin/env bash
# FR-3 adversarial: semantic contract checks for the Green-first maker pair.
#
# The base test (tests/dsh/test-maker-pair-green-first.sh) matches command
# tokens and single phrases. This file attacks prompt mutations that reverse
# the green-first meaning while every base check still passes. Each check
# below fails on such a mutation and passes on the shipped prompt.
#
# The script reads repository files only, calls no ra-quota or duel command,
# and writes nothing.
#
# Usage: bash tests/dsh/test-maker-pair-green-first-adversarial.sh
set -uo pipefail

HERE="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
REPO_ROOT="$(cd -- "$HERE/../.." && pwd)"

PASS_COUNT=0
FAIL_COUNT=0

pass() { PASS_COUNT=$((PASS_COUNT + 1)); printf 'PASS: %s\n' "$1"; }
fail() { FAIL_COUNT=$((FAIL_COUNT + 1)); printf 'FAIL: %s\n' "$1"; }

check() { # label command...
  local label="$1"; shift
  printf '=== %s ===\n' "$label"
  if "$@"; then pass "$label"; else fail "$label"; fi
}

# Lines joined with one space, runs of whitespace collapsed to one space.
flatten() {
  tr '\n' ' ' | tr -s '[:space:]' ' '
}

# The block of a file from a start line to the line before the next stop line.
section_block() { # file start_regex stop_regex
  [[ -f "$1" ]] || return 0
  awk -v start="$2" -v stop="$3" '
    $0 ~ start && !on { on = 1; print; next }
    on && $0 ~ stop { exit }
    on { print }
  ' "$1"
}

# True when the text holds at least one non-whitespace character.
not_empty() { # text
  [[ -n "$(printf '%s' "$1" | tr -d '[:space:]')" ]]
}

lower() { tr '[:upper:]' '[:lower:]'; }

# True when the text holds the fixed substring, case-insensitive.
has_text_ci() { # text needle
  local text lower_text lower_needle
  lower_text="$(printf '%s' "$1" | lower)"
  lower_needle="$(printf '%s' "$2" | lower)"
  grep -qF -e "$lower_needle" <<<"$lower_text"
}

not_has_text_ci() { # text needle
  ! has_text_ci "$1" "$2"
}

# --- Anchors ------------------------------------------------------------------

ORCH="$REPO_ROOT/agents/measure-orchestrator.md"
SKILL="$REPO_ROOT/skills/measure-orchestrator/SKILL.md"

MODEL_SEL="$(section_block "$ORCH" '^## Model selection[[:space:]]*$' '^## ')"
RULE2="$(awk '
  /^2\. Independence:/ && !on { on = 1; print; next }
  on && /^3\. / { exit }
  on { print }
' <<<"$MODEL_SEL")"
DUELS="$(awk '/^Duels are live/ { print; exit }' <<<"$MODEL_SEL")"

SKILL_SEL="$(section_block "$SKILL" '^## Model Selection[[:space:]]*$' '^## ')"
SKILL_BULLET="$(awk '
  function flush() {
    if (buf != "" && buf ~ /measure_exclusions\.py/) found = buf
    buf = ""
  }
  /^- / { flush(); buf = $0; next }
  /^[[:space:]]*$/ { flush(); next }
  { if (buf != "") buf = buf "\n" $0 }
  END { flush(); if (found != "") print found }
' <<<"$SKILL_SEL")"

MODEL_SEL_FLAT="$(printf '%s' "$MODEL_SEL" | flatten)"
RULE2_FLAT="$(printf '%s' "$RULE2" | flatten)"
DUELS_FLAT="$(printf '%s' "$DUELS" | flatten)"
SKILL_BULLET_FLAT="$(printf '%s' "$SKILL_BULLET" | flatten)"

# --- Sanity checks (pass at base and on a mutation; defend against A4) --------

check "sanity MODEL_SEL is found and is not empty" not_empty "$MODEL_SEL"
check "sanity RULE2 is found and is not empty" not_empty "$RULE2"
check "sanity DUELS is found and is not empty" not_empty "$DUELS"
check "sanity SKILL_BULLET is found and is not empty" not_empty "$SKILL_BULLET"

# --- Controls: the matchers can return false ----------------------------------

adv_ctl1() {
  ! has_text_ci 'Maker pair order. After the Red pick, run one Green dry run:' 'Before the Red pick'
}
adv_ctl2() {
  has_text_ci 'For red and green, rule 2 applies: run the Red pick before the Green dry run.' 'Red pick before the Green dry run'
}

# --- The four semantic checks -------------------------------------------------

# ADV-1: rule 2 says the dry run comes BEFORE the Red pick, not after it.
# The base (b) check only compares command token positions; it cannot see a
# "Before" -> "After" swap that leaves the command order intact.
adv1_a() { has_text_ci "$RULE2_FLAT" 'Before the Red pick'; }
adv1_b() { not_has_text_ci "$RULE2_FLAT" 'After the Red pick'; }
check_adv1() { adv1_a && adv1_b; }

# ADV-2: the Duels line keeps the Green dry run before the Red pick.
# The base (b2) check only needs "rule 2" and "dry run" in the Duels line, so
# a reversed order phrase there passes the base test.
adv2_a() { has_text_ci "$DUELS_FLAT" 'Green dry run before the Red pick'; }
adv2_b() { not_has_text_ci "$DUELS_FLAT" 'Red pick before the Green dry run'; }
check_adv2() { adv2_a && adv2_b; }

# ADV-3: the SKILL bullet excludes the dry-run route on the Red pick.
# The base (f) check only needs "--dry-run", "green" and "--not-family" in the
# bullet, so swapping the excluded route to the Red route passes the base test.
check_adv3() { has_text_ci "$SKILL_BULLET_FLAT" '--not-family <the dry-run route>'; }

# ADV-4: Green spawns only from the real checked pick, not the dry run.
# The base (d) check matches the Green pick command and "the real pick decides";
# it does not see "Spawn only from that pick" changed to a dry-run spawn.
adv4_a() { has_text_ci "$MODEL_SEL_FLAT" 'Spawn only from that pick'; }
adv4_b() { not_has_text_ci "$MODEL_SEL_FLAT" 'Spawn from the dry run'; }
check_adv4() { adv4_a && adv4_b; }

check "(ADV-1) rule 2 says the Green dry run comes Before the Red pick" check_adv1
check "(ADV-2) the Duels line keeps the Green dry run before the Red pick" check_adv2
check "(ADV-3) the SKILL bullet excludes the dry-run route on the Red pick" check_adv3
check "(ADV-4) Green spawns only from the real checked pick, not the dry run" check_adv4
check "(ADV-1-ctl) the Before matcher rejects an After-the-Red-pick string" adv_ctl1
check "(ADV-2-ctl) the order matcher accepts a reversed Red-pick-before-dry-run string" adv_ctl2

# --- Summary ------------------------------------------------------------------

printf '=== Total: %d checks (PASS=%d, FAIL=%d) ===\n' "$((PASS_COUNT + FAIL_COUNT))" "$PASS_COUNT" "$FAIL_COUNT"
if ((FAIL_COUNT > 0)); then
  exit 1
fi
exit 0

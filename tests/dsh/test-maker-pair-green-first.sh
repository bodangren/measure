#!/usr/bin/env bash
# FR-3: prompt contract checks for the Green-first maker pair.
#
# Every check reads one named anchor of the two prompt files. Matches run on a
# flattened block and on single code spans where the strategy names a command.
# The script reads repository files only, calls no ra-quota or duel command,
# and writes nothing.
#
# Usage: bash tests/dsh/test-maker-pair-green-first.sh
set -uo pipefail

HERE="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
REPO_ROOT="$(cd -- "$HERE/../.." && pwd)"

PASS_COUNT=0
FAIL_COUNT=0
RESULTS=()

pass() { RESULTS+=("PASS: $1"); PASS_COUNT=$((PASS_COUNT + 1)); printf 'PASS: %s\n' "$1"; }
fail() { RESULTS+=("FAIL: $1"); FAIL_COUNT=$((FAIL_COUNT + 1)); printf 'FAIL: %s\n' "$1"; }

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

# True when the text starts with the prefix.
starts_with() { # text prefix
  [[ "$1" == "$2"* ]]
}

# True when the text holds the fixed substring.
has_text() { # text needle
  grep -qF -e "$2" <<<"$1"
}

# Prints the content of every code span of the flattened text, one per line.
span_contents() { # flat text
  grep -o '`[^`]*`' <<<"$1" 2>/dev/null | sed 's/^`//; s/`$//' || true
}

# True when one code span of the text holds every token.
span_with_all() { # flat text token...
  local text="$1"; shift
  local span tok ok
  while IFS= read -r span; do
    ok=1
    for tok in "$@"; do
      [[ "$span" == *"$tok"* ]] || { ok=0; break; }
    done
    ((ok)) && return 0
  done < <(span_contents "$text")
  return 1
}

# Python-backed matchers. Modes:
#   sentence-prefix: a sentence starts with prefix and holds the needle.
#   sentence-has-both: one sentence holds both phrases.
#   order: the Green dry run token is in the text and before the Red pick token.
#   red-matcher: one code span holds the Red pick then --not-family and a value
#                that holds "dry run" or "dry-run" (case-insensitive).
#   green-matcher: one code span holds the Green pick then --not-family and a
#                  value that holds "red" and no "dry" (case-insensitive).
python_match() { # mode text [extra]
  python3 - "$@" <<'PY'
import re
import sys

mode = sys.argv[1]
args = sys.argv[2:]


def sentences(text):
    return [part.strip() for part in re.split(r"(?<=[.!?])\s+", text)]


if mode == "sentence-prefix":
    text, prefix, needle = args
    sys.exit(0 if any(s.startswith(prefix) and needle in s for s in sentences(text)) else 1)

if mode == "sentence-has-both":
    text, first, second = args
    sys.exit(0 if any(first in s and second in s for s in sentences(text)) else 1)

if mode == "order":
    text = args[0]
    green = "ra-quota pick green --json --dry-run"
    red = "duel pick red --json --checked-by test"
    gi = text.find(green)
    ri = text.find(red)
    sys.exit(0 if gi >= 0 and ri >= 0 and gi < ri else 1)

if mode == "red-matcher":
    span = args[0]
    match = re.search(r"duel pick red --json --checked-by test.*?--not-family(.*)", span)
    if not match:
        sys.exit(1)
    value = match.group(1).lower()
    sys.exit(0 if ("dry run" in value or "dry-run" in value) else 1)

if mode == "green-matcher":
    span = args[0]
    match = re.search(r"duel pick green --json --checked-by test.*?--not-family(.*)", span)
    if not match:
        sys.exit(1)
    value = match.group(1).lower()
    sys.exit(0 if ("red" in value and "dry" not in value) else 1)

sys.exit(2)
PY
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

# --- Sanity checks (pass at base and after Green; defend against A4) ----------

check "sanity MODEL_SEL is found and is not empty" not_empty "$MODEL_SEL"
check "sanity RULE2 is found and is not empty" not_empty "$RULE2"
check "sanity DUELS is found and is not empty" not_empty "$DUELS"
check "sanity SKILL_BULLET is found and is not empty" not_empty "$SKILL_BULLET"
check "sanity RULE2 starts with 2. Independence:" starts_with "$RULE2" '2. Independence:'
check "sanity SKILL_BULLET holds measure_exclusions.py" has_text "$SKILL_BULLET" 'measure_exclusions.py'

# --- The seven checks ---------------------------------------------------------

# (a) dry-run command and sentence, anchor RULE2.
a1() { span_with_all "$RULE2_FLAT" 'ra-quota pick green --json --dry-run' '--tag' '--task'; }
a2() { has_text "$RULE2_FLAT" 'A dry run is a plan, not a pick.'; }
a3() { python_match sentence-prefix "$RULE2_FLAT" 'Do not use' 'duel pick --dry-run'; }
check_a() { a1 && a2 && a3; }

# (b) order, anchors RULE2 and DUELS.
order_ok() { python_match order "$1"; }
b1() { order_ok "$RULE2_FLAT"; }
b2() {
  has_text "$DUELS_FLAT" 'rule 2' &&
    { has_text "$DUELS_FLAT" 'dry run' || has_text "$DUELS_FLAT" 'dry-run'; }
}
check_b() { b1 && b2; }

# (c) Red pick tokens, anchor RULE2.
red_matcher_ok() { python_match red-matcher "$1"; }
red_pick_span() { # flat text
  local span
  while IFS= read -r span; do
    red_matcher_ok "$span" && return 0
  done < <(span_contents "$1")
  return 1
}
c1() { red_pick_span "$RULE2_FLAT"; }
c2() {
  has_text "$RULE2_FLAT" 'second list' &&
    has_text "$RULE2_FLAT" 'trial list'
}
check_c() { c1 && c2; }

# (d) real Green pick, anchor MODEL_SEL.
green_matcher_ok() { python_match green-matcher "$1"; }
green_pick_span() { # flat text
  local span
  while IFS= read -r span; do
    green_matcher_ok "$span" && return 0
  done < <(span_contents "$1")
  return 1
}
d1() { green_pick_span "$MODEL_SEL_FLAT"; }
d2() { has_text "$MODEL_SEL_FLAT" 'the real pick decides'; }
check_d() { d1 && d2; }

# (e) never a duel, anchor RULE2.
check_e() {
  has_text "$RULE2_FLAT" 'never opens a duel' &&
    has_text "$RULE2_FLAT" 'never spawns a side'
}

# (f) SKILL.md bullet, anchor SKILL_BULLET.
check_f() {
  has_text "$SKILL_BULLET_FLAT" '--dry-run' &&
    has_text "$SKILL_BULLET_FLAT" 'green' &&
    has_text "$SKILL_BULLET_FLAT" '--not-family'
}

# (g) shipped Red side only, anchor RULE2.
check_g() {
  python_match sentence-has-both "$RULE2_FLAT" 'shipped Red side' 'only'
}

# --- Controls (pass at base and after Green) ---------------------------------

b_ctl() { ! order_ok 'X duel pick red --json --checked-by test Y ra-quota pick green --json --dry-run Z'; }
c_ctl() { ! red_matcher_ok 'duel pick red --json --checked-by test --not-family <the Red route>'; }
d_ctl() {
  ! green_matcher_ok '~/Desktop/advantage-pr/scripts/jobs/duel pick green --json --checked-by test --task "<the first 300 characters of the brief>"' &&
    ! green_matcher_ok 'For Green, add --not-family <the Red route>'
}

# --- Checks and controls ------------------------------------------------------

check "(a) rule 2 runs the Green dry run command with tag and task, the dry-run sentence, and the duel dry-run ban" check_a
check "(b) rule 2 runs the Green dry run before the Red pick and the duels line refers to rule 2" check_b
check "(c) the Red pick has checked-by test and --not-family with the Green dry-run route, and names the second list and trial list" check_c
check "(d) the real Green pick has --not-family with the Red route and the real pick decides" check_d
check "(e) rule 2 says a dry run never opens a duel and never spawns a side" check_e
check "(f) the SKILL.md bullet names --dry-run, green, and --not-family" check_f
check "(g) rule 2 excludes the shipped Red side only" check_g
check "(b-ctl) the order function rejects the Red pick before the Green dry run" b_ctl
check "(c-ctl) the Red matcher rejects a --not-family value that names the Red route" c_ctl
check "(d-ctl) the Green matcher rejects the current DUELS Green command and the rule 2 sentence" d_ctl

# --- Summary ------------------------------------------------------------------

printf '=== Total: %d checks (PASS=%d, FAIL=%d) ===\n' "$((PASS_COUNT + FAIL_COUNT))" "$PASS_COUNT" "$FAIL_COUNT"
if ((FAIL_COUNT > 0)); then
  exit 1
fi
exit 0

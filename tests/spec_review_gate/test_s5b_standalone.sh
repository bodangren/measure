#!/usr/bin/env bash
# S5b contract test: the round limit rule reads standalone. The rule text must not
# use a track-local FR id, which a skill reader cannot resolve.
# Defenses: A4 (the rule extract is asserted non-empty before each search),
# A3 (no count assertions), A7 (exact fixed strings, no exclusion filter).
set -uo pipefail

ROOT="$(cd "$(dirname "$0")/../.." && pwd)"
CONTRACTS="$ROOT/skills/measure-orchestrator/references/contracts.md"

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

echo "=== contracts.md exists ==="
if [ -s "$CONTRACTS" ]; then pass "contracts.md exists"; else fail "contracts.md is missing or empty"; fi

# The Round limit rule, from its bold heading up to the next level-2 heading.
# The text of the heading is no rule text.
rule_of() { awk '/^\*\*Round limit\.\*\*/ { p = 1; sub(/^\*\*Round limit\.\*\*/, "") } /^## / { p = 0 } p { print }' "$1" 2>/dev/null; }
printf '**Round limit.**\n\n## Next\n' > "$TMP/heading-only.md"
echo "=== a heading alone is no rule ==="
if blank "$(rule_of "$TMP/heading-only.md")"; then pass "a heading alone is no rule"; else fail "a heading alone counts as rule text"; fi
RULE="$(rule_of "$CONTRACTS")"
echo "=== the round-limit rule is non-empty ==="
if blank "$RULE"; then fail "the round-limit rule is missing or empty"; else pass "the round-limit rule is non-empty"; fi

echo "=== the round-limit rule holds no track-local FR id ==="
if blank "$RULE"; then fail "the round-limit rule is missing or empty"
elif grep -qF -- 'FR-' <<< "$RULE"; then fail "the round-limit rule holds a track-local FR id"
else pass "the round-limit rule holds no track-local FR id"; fi

echo ""
echo "=== Results ==="
for r in "${RESULTS[@]}"; do echo "$r"; done
TOTAL=$((PASS_COUNT + FAIL_COUNT))
echo "=== Total: $TOTAL checks (PASS=$PASS_COUNT, FAIL=$FAIL_COUNT) ==="
exit "$FAILED"

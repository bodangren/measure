#!/usr/bin/env bash
# S2 contract test: the role file agents/measure-spec-review.md, the orchestrator skill,
# contracts.md, the repository orchestrator agent file, the command description, the README
# row, and the role counts.
# Defenses: A4 (every extract is asserted non-empty before a compare or a search),
# A3 (labeled integers, no bare-digit match), A7 (exact fixed strings, no exclusion filter).
set -uo pipefail

ROOT="$(cd "$(dirname "$0")/../.." && pwd)"
ROLE="$ROOT/agents/measure-spec-review.md"
REVIEW_A="$ROOT/agents/measure-review-a-correctness.md"
SKILL="$ROOT/skills/measure-orchestrator/SKILL.md"
CONTRACTS="$ROOT/skills/measure-orchestrator/references/contracts.md"
ORCH_AGENT="$ROOT/agents/measure-orchestrator.md"
COMMAND="$ROOT/plugins/opencode-measure-guard/commands/measure-orchestrate.md"
README="$ROOT/README.md"
PRODUCT="$ROOT/measure/product.md"
TECH="$ROOT/measure/tech-stack.md"
STANDARD="$ROOT/skills/measure/references/spec-review.md"
CHECKER="$ROOT/skills/measure-orchestrator/scripts/measure_interphase_checks.py"
PHASE_BASE=ccdaae22a965f06c64ecde9f735a1ed49db3ce5e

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

# section FILE HEADING STOP_REGEX: lines after HEADING up to the next line that matches
# STOP_REGEX (fence-aware; prints nothing when the heading is absent)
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

# has_line LABEL FILE LINE: pass when FILE has a line equal to LINE
has_line() {
  echo "=== $1 ==="
  if [ ! -s "$2" ]; then fail "$1: file is missing or empty ($2)"
  elif grep -qxF -- "$3" "$2"; then pass "$1"
  else fail "$1: missing line [$3]"; fi
}

# ---------------------------------------------------------------------------
# Role file
echo "=== role file exists ==="
FM="" BODY=""
if [ -s "$ROLE" ]; then
  pass "agents/measure-spec-review.md exists"
  FM="$(awk 'NR == 1 && $0 != "---" { exit } NR > 1 && $0 == "---" { exit } NR > 1 { print }' "$ROLE")"
  BODY="$(awk 'c >= 2 { print } $0 == "---" && c < 2 { c++ }' "$ROLE")"
else
  fail "agents/measure-spec-review.md is missing or empty"
fi

echo "=== role frontmatter exists ==="
if blank "$FM"; then fail "role frontmatter is missing or empty"; else pass "role frontmatter has content"; fi

echo "=== frontmatter: description is one non-empty line ==="
if blank "$FM"; then fail "frontmatter is missing"
else
  n=$(printf '%s\n' "$FM" | grep -cE '^description: ?[^[:space:]].*$')
  if [ "$n" -eq 1 ]; then pass "one description: line"; else fail "description: lines with text: $n, expected 1"; fi
fi

fm_line() {
  echo "=== frontmatter: $1 ==="
  if blank "$FM"; then fail "frontmatter is missing"
  elif grep -qxF -- "$1" <<< "$FM"; then pass "frontmatter line [$1]"
  else fail "frontmatter lacks the line [$1]"; fi
}
fm_line 'mode: subagent'
fm_line 'steps: 64'
fm_line 'permissions:'

echo "=== frontmatter: OpenCode 2 fields only, no pinned model ==="
if blank "$FM"; then fail "frontmatter is missing"
else
  v1=$(grep -cE '^(model|options|temperature|top_p|permission|tools|prompt|disable|maxSteps):' <<< "$FM")
  if [ "$v1" -eq 0 ]; then pass "no V1 field and no model: line"; else fail "frontmatter has $v1 V1 field or model: lines"; fi
fi

# rules FILE: one 'action|resource|effect' line for each permissions rule in the frontmatter of FILE
rules() {
  awk 'NR > 1 && $0 == "---" { exit }
       /^  - action: / { a = $3 }
       /^    resource: / { r = substr($0, index($0, ":") + 2) }
       /^    effect: / { print a "|" r "|" $2 }' "$1" 2>/dev/null
}
RULES_ROLE="$(rules "$ROLE")"
RULES_A="$(rules "$REVIEW_A")"

echo "=== frontmatter: rule actions are edit, shell, skill, subagent, question in order ==="
if blank "$RULES_ROLE"; then fail "permissions has no rules"
else
  acts=$(cut -d'|' -f1 <<< "$RULES_ROLE" | awk 'NF && $0 != prev { printf "%s ", $0; prev = $0 }')
  if [ "$acts" = 'edit shell skill subagent question ' ]; then pass "rule actions: $acts"; else fail "rule actions are [$acts], expected [edit shell skill subagent question ]"; fi
fi

echo "=== edit rules are exactly the three contract rules ==="
EDIT="$(grep '^edit|' <<< "$RULES_ROLE")"
EXPECT_EDIT=$'edit|"*"|deny\nedit|"measure/runs/**"|allow\nedit|"**/measure/runs/**"|allow\nedit|"measure/tracks/*/spec-review.md"|allow\nedit|"**/measure/tracks/*/spec-review.md"|allow'
if blank "$EDIT"; then fail "edit rules are missing"
elif [ "$EDIT" = "$EXPECT_EDIT" ]; then pass "edit rules equal the three contract rules"
else fail "edit rules differ from the contract: [$(flat "$EDIT")]"; fi

echo "=== shell rules equal the shell rules of review A ==="
SHELL_ROLE="$(grep '^shell|' <<< "$RULES_ROLE")"
SHELL_A="$(grep '^shell|' <<< "$RULES_A")"
if blank "$SHELL_A"; then fail "shell rules of review A are missing"
elif [ "$(wc -l <<< "$SHELL_A")" -lt 10 ]; then fail "review A has too few shell rules to be real"
elif blank "$SHELL_ROLE"; then fail "shell rules of the role file are missing"
elif [ "$SHELL_ROLE" = "$SHELL_A" ]; then pass "shell rules are equal ($(wc -l <<< "$SHELL_A") rules)"
else fail "shell rules differ from review A: $(diff <(printf '%s\n' "$SHELL_A") <(printf '%s\n' "$SHELL_ROLE") | head -n 4 | tr '\n' ' ')"; fi

echo "=== frontmatter tail is skill allow, then subagent and question deny-all ==="
TAIL="$(awk -F'|' '$1 == "skill" { f = 1 } f { print }' <<< "$RULES_ROLE")"
EXPECT_TAIL=$'skill|"*"|allow\nsubagent|"*"|deny\nquestion|"*"|deny'
if blank "$TAIL"; then fail "permissions has no skill rule"
elif [ "$TAIL" = "$EXPECT_TAIL" ]; then pass "tail equals skill allow, subagent deny, question deny"
else fail "permissions tail differs: [$(flat "$TAIL")]"; fi

echo "=== body starts with the role sentence ==="
first=$(printf '%s\n' "$BODY" | awk 'NF { print; exit }')
if [ -z "$first" ]; then fail "role body is missing or empty"
elif [[ "$first" == 'You are the Measure Spec Review subagent.'* ]]; then pass "body starts with 'You are the Measure Spec Review subagent.'"
else fail "body starts with [$first]"; fi

in_text 'body: installed standard path' "$BODY" '~/.agents/skills/measure/references/spec-review.md'
in_text 'body: repository standard path' "$BODY" 'skills/measure/references/spec-review.md'
in_text 'body: JSON artifact name' "$BODY" 'spec-review-<short-head>.json'
in_text 'body: log artifact name' "$BODY" 'spec-review-<short-head>.log'
in_text 'body: escalate_human' "$BODY" 'escalate_human'
in_text 'body: infrastructure_retry' "$BODY" 'infrastructure_retry'
in_text 'body: inconclusive status' "$BODY" 'status: inconclusive'
in_text 'body: paraphrase' "$BODY" 'paraphrase'
in_text 'body: role_base_sha' "$BODY" 'role_base_sha'
in_text 'body: audited_head_sha' "$BODY" 'audited_head_sha'
in_text 'body: track setup' "$BODY" 'track setup'
in_text 'body: MEASURE_AGENT_RESULT' "$BODY" 'MEASURE_AGENT_RESULT'
in_text 'body: result role' "$BODY" 'role: spec-review'

# ---------------------------------------------------------------------------
# Orchestrator skill
SK_FIRST="$(awk '/^# Measure Orchestrator$/ { f = 1; next } f && NF { p = 1 } f && p && !NF { exit } f && p { print }' "$SKILL")"
in_flat 'SKILL.md: first paragraph role list starts with measure-spec-review' "$SK_FIRST" '(`measure-spec-review`, `measure-strategy`, `measure-mid-red`'

ROLE_ORDER="$(section "$SKILL" '## Role Order' '^## ')"
echo "=== SKILL.md: Role Order item 0 comes before item 1 ==="
ITEM0='0. `measure-spec-review` (once per track, phase "track setup", before the first `measure-strategy`)'
l0=$(printf '%s\n' "$ROLE_ORDER" | grep -nxF -- "$ITEM0" | head -n 1 | cut -d: -f1)
l1=$(printf '%s\n' "$ROLE_ORDER" | grep -nE -- '^1\. ' | head -n 1 | cut -d: -f1)
if blank "$ROLE_ORDER"; then fail "SKILL.md has no non-empty '## Role Order' section"
elif [ -z "$l0" ] || [ -z "$l1" ]; then fail "item lines missing (0='$l0' 1='$l1')"
elif [ "$l0" -lt "$l1" ]; then pass "item 0 at line $l0 before item 1 at line $l1"
else fail "item 0 (line $l0) is not before item 1 (line $l1)"; fi

echo "=== SKILL.md: 'Spec review gate:' paragraph directly follows item 12 ==="
after12=$(printf '%s\n' "$ROLE_ORDER" | awk '/^12\. / { f = 1; next } f && NF { print; exit }')
if blank "$ROLE_ORDER"; then fail "Role Order section is missing"
elif [ -z "$after12" ]; then fail "no line follows item 12"
elif [[ "$after12" == 'Spec review gate:'* ]]; then pass "the first line after item 12 starts with 'Spec review gate:'"
else fail "the first line after item 12 is [$after12]"; fi

GATE_PARA="$(printf '%s\n' "$ROLE_ORDER" | awk '/^Spec review gate:/ { p = 1 } p && !NF { exit } p { print }')"
in_flat 'SKILL.md: gate paragraph names escalate_human' "$GATE_PARA" 'escalate_human'

MODEL_SEL="$(section "$SKILL" '## Model Selection' '^## ')"
in_flat 'SKILL.md: spec reviewer family rule' "$MODEL_SEL" 'The spec reviewer uses a family other than the family that wrote spec.md and plan.md.'
in_flat 'SKILL.md: Author model line source' "$MODEL_SEL" 'Author model:'
in_flat 'SKILL.md: spec-review.md path in the model rule' "$MODEL_SEL" 'measure/tracks/<track>/spec-review.md'
in_flat 'SKILL.md: unknown author model fallback' "$MODEL_SEL" 'family of the host build agent'
in_flat 'SKILL.md: deviation record in the model rule' "$MODEL_SEL" 'record the assumption as a deviation'

CHECKS_SEC="$(section "$SKILL" '## Inter-Phase Checks' '^## ')"
in_text 'SKILL.md: Inter-Phase Checks example line' "$CHECKS_SEC" \
  'python3 ~/.agents/skills/measure-orchestrator/scripts/measure_interphase_checks.py role-gate --repo . --role spec-review --track TRACK --phase "track setup" --baseline BASE_SHA --result-file RESULT.json --log-file LOG'

# ---------------------------------------------------------------------------
# contracts.md
echo "=== contracts.md: ## Spec Review JSON comes after the UX block ==="
lux=$(grep -nF -- 'UX audits add:' "$CONTRACTS" 2>/dev/null | head -n 1 | cut -d: -f1)
lsr=$(grep -nxF -- '## Spec Review JSON' "$CONTRACTS" 2>/dev/null | head -n 1 | cut -d: -f1)
if [ -z "$lux" ]; then fail "contracts.md has no 'UX audits add:' line"
elif [ -z "$lsr" ]; then fail "contracts.md has no '## Spec Review JSON' heading"
elif [ "$lux" -lt "$lsr" ]; then pass "heading at line $lsr after the UX block at line $lux"
else fail "heading (line $lsr) is not after the UX block (line $lux)"; fi
SR_JSON="$(section "$CONTRACTS" '## Spec Review JSON' '^## ')"
in_text 'contracts.md: Spec Review JSON has "paraphrase"' "$SR_JSON" '"paraphrase"'
in_text 'contracts.md: Spec Review JSON has "proposes"' "$SR_JSON" '"proposes"'
in_text 'contracts.md: Spec Review JSON has "current_system"' "$SR_JSON" '"current_system"'
in_text 'contracts.md: Spec Review JSON gives the finding format' "$SR_JSON" '[Blocker|Major|Nit]'
in_text 'contracts.md: Spec Review JSON gives the fail route' "$SR_JSON" 'escalate_human'

# ---------------------------------------------------------------------------
# Repository orchestrator agent file
HANDOFF="$(section "$ORCH_AGENT" '## Role Handoff Rules' '^## ')"
echo "=== agents/measure-orchestrator.md: first Role Handoff Rules bullet ==="
first_bullet="$(printf '%s\n' "$HANDOFF" | awk '/^- / { if (f) exit; f = 1 } f { print }')"
if blank "$first_bullet"; then fail "Role Handoff Rules has no first bullet"
elif [[ "$(flat "$first_bullet")" == "- Run roles in the skill's order: spec review once per track before the first strategy, then strategy,"* ]]; then pass "first bullet starts with the contract text"
else fail "first bullet starts with [$(flat "$first_bullet" | cut -c1-120)]"; fi

# --- the orchestrator process review (2026-11-10), improvement 1 ---
ORCH_FM="$(awk 'NR == 1 && $0 != "---" { exit } NR > 1 && $0 == "---" { exit } NR > 1 { print }' "$ORCH_AGENT")"
echo "=== agents/measure-orchestrator.md: default shell effect is ask ==="
default_effect="$(printf '%s\n' "$ORCH_FM" | awk '
  $0 == "  - action: shell" { shell = 1; next }
  shell && $0 == "    resource: \"*\"" { want = 1; next }
  want && $0 ~ /^    effect: / { print $2; exit }
  { shell = 0; want = 0 }
')"
if [ "$default_effect" = "ask" ]; then pass "default shell effect is ask"
else fail "default shell effect is [$default_effect], expected ask"; fi

DISPATCH="$(section "$ORCH_AGENT" '## Canonical Instructions' '^## ')"
in_flat 'dispatch paragraph names agent: "build"' "$DISPATCH" 'with `session.create`, `agent: "build"`, a full brief'
in_flat 'dispatch paragraph forbids an agent-less session' "$DISPATCH" 'Never dispatch a session without an `agent` value'
PROGRESS="$(section "$ORCH_AGENT" '## Progress And Recovery' '^## ')"
in_flat 'progress rule reads session.status after a dispatch' "$PROGRESS" 'read `session.status` at the next orchestration step'
in_flat 'progress rule stops a session waiting for a permission' "$PROGRESS" 'stop a session that waits for a permission'

echo "=== agents/measure-orchestrator.md: the S2 change kept the other sections (Decision 22) ==="
# Decision 22 applies to the S2 change only, so compare the phase base with the S2 checkpoint.
# Later tracks may change other sections of the file.
S2_CHECKPOINT=25b9064
outside() { awk '$0 == "## Role Handoff Rules" { skip = 1; next } skip && /^## / { skip = 0 } !skip { print }'; }
if ! git -C "$ROOT" cat-file -e "$PHASE_BASE:agents/measure-orchestrator.md" 2>/dev/null \
  || ! git -C "$ROOT" cat-file -e "$S2_CHECKPOINT:agents/measure-orchestrator.md" 2>/dev/null; then
  fail "the phase base or the S2 checkpoint is not in the git history"
else
  base_out="$(git -C "$ROOT" show "$PHASE_BASE:agents/measure-orchestrator.md" | outside)"
  s2_out="$(git -C "$ROOT" show "$S2_CHECKPOINT:agents/measure-orchestrator.md" | outside)"
  if blank "$base_out" || blank "$s2_out"; then fail "an extract is empty"
  elif [ "$base_out" = "$s2_out" ]; then pass "at the S2 checkpoint, text outside Role Handoff Rules equals the phase base"
  else fail "at the S2 checkpoint, text outside Role Handoff Rules differs from the phase base"; fi
fi

# ---------------------------------------------------------------------------
# Command description, README row
has_line 'command description' "$COMMAND" 'description: "Measure: run the active track with the orchestrator and its subagents (spec review, strategy, red, green, reviews, acceptance)"'

echo "=== README: measure-spec-review row follows the measure-orchestrator row ==="
ROW_ORCH='| `measure-orchestrator` | Runs the sequence and routes the handoffs. |'
ROW_SR='| `measure-spec-review` | Reviews spec.md and plan.md before Red starts: a paraphrase, a zoom-out check, and a zero-decision check. |'
lo=$(grep -nxF -- "$ROW_ORCH" "$README" 2>/dev/null | head -n 1 | cut -d: -f1)
ls=$(grep -nxF -- "$ROW_SR" "$README" 2>/dev/null | head -n 1 | cut -d: -f1)
if [ -z "$lo" ]; then fail "README has no measure-orchestrator row"
elif [ -z "$ls" ]; then fail "README has no measure-spec-review row"
elif [ "$ls" -eq $((lo + 1)) ]; then pass "spec-review row at line $ls directly after the orchestrator row at line $lo"
else fail "spec-review row at line $ls, expected line $((lo + 1))"; fi

# ---------------------------------------------------------------------------
# Role counts (A3: labeled integers)
FILES=$(find "$ROOT/agents" -maxdepth 1 -name 'measure-*.md' ! -name 'measure-agent-result-block.md' | wc -l)
labeled_int() { # FILE REGEX: first labeled integer, or nothing
  grep -oE -- "$2" "$1" 2>/dev/null | head -n 1 | grep -oE '[0-9]+' | head -n 1
}
count_check() { # LABEL FILE REGEX
  echo "=== $1 ==="
  local n
  n=$(labeled_int "$2" "$3")
  if [ -z "$n" ]; then fail "$1: no labeled count matches [$3] in $2"
  elif [ "$n" -ne 14 ]; then fail "$1: labeled count is $n, contract says 14"
  elif [ "$n" -ne "$FILES" ]; then fail "$1: labeled count $n, but agents/ holds $FILES measure-*.md files"
  else pass "$1: $n role definitions, $FILES files"; fi
}
count_check 'product.md role count' "$PRODUCT" '[0-9]+ role definitions'
count_check 'tech-stack.md role count' "$TECH" '[0-9]+ measure-\* role definitions'

# ---------------------------------------------------------------------------
# Audit role shell rules (review 2026-11-10, finding 4): the blanket `>*` deny
# also blocked `2>&1`; each audit role keeps narrower write-redirect denies.
echo "=== audit roles narrow the redirect deny so 2>&1 is not blocked ==="
AUDIT_ROLES=(
  agents/measure-review-a-correctness.md
  agents/measure-review-b-security.md
  agents/measure-review-c-ux-api.md
  agents/measure-phase-acceptance.md
  agents/measure-final-acceptance.md
  agents/measure-orchestrator-audit.md
  agents/measure-spec-review.md
  agents/measure-ux-browser-review.md
)
AUDIT_BLANKET=""
AUDIT_GAP=""
for f in "${AUDIT_ROLES[@]}"; do
  if [ ! -f "$ROOT/$f" ]; then AUDIT_GAP+=" $f"; continue; fi
  grep -qxF '    resource: "*>*"' "$ROOT/$f" && AUDIT_BLANKET+=" $f"
  grep -qxF '    resource: "* > *"' "$ROOT/$f" || AUDIT_GAP+=" $f"
done
if [ -n "$AUDIT_BLANKET" ]; then fail "audit roles still deny the bare > pattern:$AUDIT_BLANKET"
else pass "no audit role denies the bare > pattern"; fi
if [ -n "$AUDIT_GAP" ]; then fail "audit roles missing the narrowed write-redirect deny:$AUDIT_GAP"
else pass "each audit role keeps a narrowed write-redirect deny"; fi

# --- merge base allow: the audit roles accept the read-only git merge-base (PM request, 2026-11-14) ---
echo "=== audit roles allow git merge-base while git merge and git merge-file stay denied ==="
# v2_shell_effect FILE CMD: evaluate the shell rules of FILE for CMD with the
# OpenCode V2 rules: whole-value wildcard match (`*` is zero or more characters,
# `?` is one character, other characters are literal; the quotes of the resource
# are stripped), a pattern that ends in " *" also matches the value without that
# suffix, the last matching rule gives the effect, and no match gives ask.
v2_shell_effect() {
  local cmd="$2" act res pat eff result="ask"
  while IFS='|' read -r act res eff; do
    [ "$act" = "shell" ] || continue
    pat="${res%\"}"
    pat="${pat#\"}"
    if [[ "$cmd" == $pat ]] || { [[ "$pat" == *' *' ]] && [[ "$cmd" == ${pat%' *'} ]]; }; then
      result="$eff"
    fi
  done < <(rules "$1" | grep '^shell|')
  printf '%s' "$result"
}
for f in "${AUDIT_ROLES[@]}"; do
  if [ ! -f "$ROOT/$f" ]; then
    fail "$f: the role file is missing"
    continue
  fi
  mb="$(v2_shell_effect "$ROOT/$f" 'git merge-base --is-ancestor A B')"
  mg="$(v2_shell_effect "$ROOT/$f" 'git merge X')"
  mf="$(v2_shell_effect "$ROOT/$f" 'git merge-file a b c')"
  if [ "$mb" = "allow" ]; then pass "$f: git merge-base --is-ancestor A B is allowed"; else fail "$f: git merge-base --is-ancestor A B gives $mb, expected allow"; fi
  if [ "$mg" = "deny" ]; then pass "$f: git merge X is denied"; else fail "$f: git merge X gives $mg, expected deny"; fi
  if [ "$mf" = "deny" ]; then pass "$f: git merge-file a b c is denied"; else fail "$f: git merge-file a b c gives $mf, expected deny"; fi
done

# --- final acceptance head scope: path-scoped HEAD coverage (PM ruling, 2026-11-13) ---
FA_AGENT="$ROOT/agents/measure-final-acceptance.md"
echo "=== agents/measure-final-acceptance.md: path-scoped HEAD coverage ==="
if [ ! -f "$FA_AGENT" ]; then
  fail "agents/measure-final-acceptance.md is missing"
else
  fa_old=""
  fa_new=""
  grep -qF -- 'so no later changes remain unaccepted' "$FA_AGENT" && fa_old=" [old current-HEAD rule text]"
  grep -qF -- '`git -c core.quotepath=off diff --no-renames -z --name-only <audited HEAD> HEAD`' "$FA_AGENT" || fa_new+=" [path-diff command]"
  grep -qF -- 'plan and evidence files' "$FA_AGENT" || fa_new+=" [plan and evidence files]"
  grep -qF -- 'in the `evidence` list of the result JSON' "$FA_AGENT" || fa_new+=" [evidence list rule]"
  if [ -n "$fa_old" ] || [ -n "$fa_new" ]; then
    fail "line 115 does not hold the path-scoped rule; old text present:$fa_old; missing:$fa_new"
  else
    pass "the old rule text is absent and the path-diff coverage text is present"
  fi
fi

# --- heavy-run prompt line: the five audit roles run tests with no shell redirection (PM request, 2026-11-15) ---
HEAVY_PARA='Run tests with no shell redirection (`>`, `>>`, or `tee`), also through a wrapper such as `heavy-run.sh` (the wrapper path that the brief or `MEASURE_HEAVY_RUN` gives). The shell rules of this role deny redirection. Read the test output in the tool result.'
HEAVY_ROLES=(
  agents/measure-review-a-correctness.md
  agents/measure-review-b-security.md
  agents/measure-review-c-ux-api.md
  agents/measure-phase-acceptance.md
  agents/measure-final-acceptance.md
)
HEAVY_OTHER=(
  agents/measure-spec-review.md
  agents/measure-orchestrator-audit.md
  agents/measure-ux-browser-review.md
)
HEAVY_COUNT_BAD=""
HEAVY_POS_BAD=""
for f in "${HEAVY_ROLES[@]}"; do
  if [ ! -s "$ROOT/$f" ]; then
    HEAVY_COUNT_BAD+=" $f(missing or empty)"
    HEAVY_POS_BAD+=" $f(missing or empty)"
    continue
  fi
  n=$(grep -cF -- "$HEAVY_PARA" "$ROOT/$f")
  if [ "$n" -ne 1 ]; then HEAVY_COUNT_BAD+=" $f(count=$n)"; fi
  after=$(awk 'seen { if ($0 ~ /[^[:space:]]/) { print; exit } } /^Do not use the question tool\./ { seen = 1 }' "$ROOT/$f")
  if [ "$after" != "$HEAVY_PARA" ]; then HEAVY_POS_BAD+=" $f"; fi
done
echo "=== heavy-run prompt line: each of the five audit roles holds the paragraph exactly once ==="
if [ -n "$HEAVY_COUNT_BAD" ]; then fail "the paragraph count is not exactly 1:$HEAVY_COUNT_BAD"
else pass "each of the five audit roles holds the paragraph exactly once"; fi
echo "=== heavy-run prompt line: the paragraph is the first non-empty line after the question-tool paragraph ==="
if [ -n "$HEAVY_POS_BAD" ]; then fail "the paragraph is not the first non-empty line after the question-tool paragraph:$HEAVY_POS_BAD"
else pass "the paragraph directly follows the question-tool paragraph in the five audit roles"; fi
HEAVY_OTHER_BAD=""
for f in "${HEAVY_OTHER[@]}"; do
  if [ -f "$ROOT/$f" ] && grep -qF -- "$HEAVY_PARA" "$ROOT/$f"; then HEAVY_OTHER_BAD+=" $f"; fi
done
echo "=== heavy-run prompt line: no other audit role holds the paragraph ==="
if [ -n "$HEAVY_OTHER_BAD" ]; then fail "other audit roles hold the paragraph:$HEAVY_OTHER_BAD"
else pass "none of the three other audit roles holds the paragraph"; fi

# --- result line: the 13 role files end the final message with RESULT: PASS or RESULT: FAIL (PM order, 2026-11-15) ---
RESULT_LINE='The last line of your final message is `RESULT: PASS` or `RESULT: FAIL` (FAIL when the work or the gate did not pass).'
# result_anchor FILE: the line that must sit two lines above the RESULT line (the anchor line of spec.md, whole line)
result_anchor() {
  case "$1" in
    agents/measure-adversarial-testing.md) printf '%s' 'Own durable Playwright coverage when browser automation is needed. Add valuable tests, but do not fix production behavior exposed by those tests. Commit useful tests, return `status: "fail"`, and route implementation defects to Green. Any subsequent implementation commit invalidates this result and requires the relevant adversarial gate to rerun. Write provenance-bound audit JSON. Every role writes its `MEASURE_AGENT_RESULT` block to the supplied `.log` file and ends its final message with the same block. Allowed `status` values are `pass`, `fail`, `complete`, `partial`, and `blocked`; Red also writes `baseline_sha` (PM, 2026-12-12).' ;;
    agents/measure-closeout.md) printf '%s' 'Commit closeout. Write the required audit result JSON. Every role writes its `MEASURE_AGENT_RESULT` block to the supplied `.log` file and ends its final message with the same block. Allowed `status` values are `pass`, `fail`, `complete`, `partial`, and `blocked`; Red also writes `baseline_sha` (PM, 2026-12-12).' ;;
    agents/measure-final-acceptance.md) printf '%s' 'This is a gate-only role. Do not edit implementation, tests, plans, registry, metadata, or archive state and do not commit. Write only the supplied result artifact. Do not archive the track or update closeout metadata. Every role writes its `MEASURE_AGENT_RESULT` block to the supplied `.log` file and ends its final message with the same block. Allowed `status` values are `pass`, `fail`, `complete`, `partial`, and `blocked`; Red also writes `baseline_sha` (PM, 2026-12-12).' ;;
    agents/measure-jr-green.md) printf '%s' '- the immutable `phase_base_sha` and final Green HEAD' ;;
    agents/measure-mid-red.md) printf '%s' 'Every role writes its `MEASURE_AGENT_RESULT` block to the supplied `.log` file and ends its final message with the same block. Allowed `status` values are `pass`, `fail`, `complete`, `partial`, and `blocked`; Red also writes `baseline_sha` (PM, 2026-12-12). Set its `baseline_sha` field to the supplied `phase_base_sha`, and identify this role, track, phase, resulting HEAD, commits, tests, files, and exact remaining failures.' ;;
    agents/measure-orchestrator-audit.md) printf '%s' 'Every role writes its `MEASURE_AGENT_RESULT` block to the supplied `.log` file and ends its final message with the same block. Allowed `status` values are `pass`, `fail`, `complete`, `partial`, and `blocked`; Red also writes `baseline_sha` (PM, 2026-12-12).' ;;
    agents/measure-phase-acceptance.md) printf '%s' 'This is a gate-only role. Do not edit implementation, tests, plans, or registry files and do not commit. Write only the supplied result artifact. Any blocker fails acceptance and routes to the owning role; acceptance must be rerun against the resulting new HEAD. Every role writes its `MEASURE_AGENT_RESULT` block to the supplied `.log` file and ends its final message with the same block. Allowed `status` values are `pass`, `fail`, `complete`, `partial`, and `blocked`; Red also writes `baseline_sha` (PM, 2026-12-12).' ;;
    agents/measure-review-a-correctness.md) printf '%s' 'Write provenance-bound audit JSON at the supplied result path. Every role writes its `MEASURE_AGENT_RESULT` block to the supplied `.log` file and ends its final message with the same block. Allowed `status` values are `pass`, `fail`, `complete`, `partial`, and `blocked`; Red also writes `baseline_sha` (PM, 2026-12-12).' ;;
    agents/measure-review-b-security.md) printf '%s' 'Write the required audit result JSON at the orchestrator-supplied result path. Every role writes its `MEASURE_AGENT_RESULT` block to the supplied `.log` file and ends its final message with the same block. Allowed `status` values are `pass`, `fail`, `complete`, `partial`, and `blocked`; Red also writes `baseline_sha` (PM, 2026-12-12).' ;;
    agents/measure-review-c-ux-api.md) printf '%s' 'This is an audit-only role. Do not edit implementation, tests, plans, or registry files and do not commit. Write only the supplied result artifact and route blockers to Green. Every role writes its `MEASURE_AGENT_RESULT` block to the supplied `.log` file and ends its final message with the same block. Allowed `status` values are `pass`, `fail`, `complete`, `partial`, and `blocked`; Red also writes `baseline_sha` (PM, 2026-12-12).' ;;
    agents/measure-spec-review.md) printf '%s' 'This is a report-only role. Edit no file outside your two artifacts. Make no commit. Every role writes its `MEASURE_AGENT_RESULT` block to the supplied `.log` file and ends its final message with the same block. Allowed `status` values are `pass`, `fail`, `complete`, `partial`, and `blocked`; Red also writes `baseline_sha` (PM, 2026-12-12). Set `role: spec-review` and `phase: track setup`.' ;;
    agents/measure-strategy.md) printf '%s' 'Refresh and commit the strategy for the current revision. A pre-existing file without a committed change does not satisfy this role. Every role writes its `MEASURE_AGENT_RESULT` block to the supplied `.log` file and ends its final message with the same block. Allowed `status` values are `pass`, `fail`, `complete`, `partial`, and `blocked`; Red also writes `baseline_sha` (PM, 2026-12-12).' ;;
    agents/measure-ux-browser-review.md) printf '%s' 'Write the required UX audit result JSON. Every role writes its `MEASURE_AGENT_RESULT` block to the supplied `.log` file and ends its final message with the same block. Allowed `status` values are `pass`, `fail`, `complete`, `partial`, and `blocked`; Red also writes `baseline_sha` (PM, 2026-12-12).' ;;
    *) printf '%s' '' ;;
  esac
}
RESULT_ROLES=(
  agents/measure-adversarial-testing.md
  agents/measure-closeout.md
  agents/measure-final-acceptance.md
  agents/measure-jr-green.md
  agents/measure-mid-red.md
  agents/measure-orchestrator-audit.md
  agents/measure-phase-acceptance.md
  agents/measure-review-a-correctness.md
  agents/measure-review-b-security.md
  agents/measure-review-c-ux-api.md
  agents/measure-spec-review.md
  agents/measure-strategy.md
  agents/measure-ux-browser-review.md
)
RESULT_COUNT_BAD=""
RESULT_POS_BAD=""
for f in "${RESULT_ROLES[@]}"; do
  if [ ! -s "$ROOT/$f" ]; then
    RESULT_COUNT_BAD+=" $f(missing or empty)"
    RESULT_POS_BAD+=" $f(missing or empty)"
    continue
  fi
  n=$(grep -cxF -- "$RESULT_LINE" "$ROOT/$f")
  if [ "$n" -ne 1 ]; then RESULT_COUNT_BAD+=" $f(count=$n)"; fi
  if [ "$n" -eq 1 ]; then
    ln=$(grep -nxF -- "$RESULT_LINE" "$ROOT/$f" | cut -d: -f1)
    if [ -n "$(sed -n "$((ln-1))p" "$ROOT/$f")" ]; then RESULT_POS_BAD+=" $f(line-before-not-empty)"; fi
    if [ "$(sed -n "$((ln-2))p" "$ROOT/$f")" != "$(result_anchor "$f")" ]; then RESULT_POS_BAD+=" $f(anchor-mismatch)"; fi
    if [ -n "$(sed -n "$((ln+1))p" "$ROOT/$f")" ]; then RESULT_POS_BAD+=" $f(line-after-not-empty)"; fi
  fi
done
echo "=== result line: each of the 13 role files holds the RESULT line exactly once ==="
if [ -n "$RESULT_COUNT_BAD" ]; then fail "the RESULT line count is not exactly 1:$RESULT_COUNT_BAD"
else pass "each of the 13 role files holds the RESULT line exactly once"; fi
echo "=== result line: the line sits after the anchor paragraph, empty line on each side ==="
if [ -n "$RESULT_POS_BAD" ]; then fail "the RESULT line placement is wrong:$RESULT_POS_BAD"
else pass "the RESULT line follows the anchor paragraph in the 13 role files"; fi
echo "=== result line: the orchestrator role file does not hold the line ==="
if [ -s "$ROOT/agents/measure-orchestrator.md" ] && grep -qF -- "$RESULT_LINE" "$ROOT/agents/measure-orchestrator.md"; then
  fail "agents/measure-orchestrator.md holds the RESULT line"
else
  pass "agents/measure-orchestrator.md does not hold the RESULT line"
fi

echo "=== subagent rules: the orchestrator role allows the five global subagents in order ==="
if [ ! -s "$ORCH_AGENT" ]; then fail "agents/measure-orchestrator.md is missing or empty"
else
  SUBAGENT_RULES="$(rules "$ORCH_AGENT" | grep '^subagent|' | cut -d'|' -f2,3)"
  EXPECT_SUBAGENT=$'"*"|deny\n"measure-*"|allow\n"coder"|allow\n"www-publisher"|allow\n"copywriter"|allow\n"fact-gate-checker"|allow\n"thai-writer"|allow\n"print-proof-auditor"|allow\n"change-quality-reviewer"|allow'
  if blank "$SUBAGENT_RULES"; then fail "the orchestrator role has no subagent rules"
  elif [ "$SUBAGENT_RULES" = "$EXPECT_SUBAGENT" ]; then pass "the subagent rules equal the nine pairs in order"
  else fail "the subagent rules differ from the nine pairs"; fi
fi

# ---------------------------------------------------------------------------
# Edge checks
echo "=== edge: the fallback standard exists ==="
if [ -s "$STANDARD" ] && [ "$(sed -n 1p "$STANDARD")" = '# Spec Review Standard' ]; then pass "skills/measure/references/spec-review.md exists"; else fail "skills/measure/references/spec-review.md is missing or has no title"; fi

echo "=== edge: every --role name in the skill is accepted by audit-result ==="
NAMES=$(grep -oE -- '--role [A-Za-z0-9_-]+' "$SKILL" 2>/dev/null | awk '{ print $2 }' | sort -u)
if blank "$NAMES"; then fail "no --role name found in the orchestrator skill"
else
  bad=""
  for name in $NAMES; do
    out=$(env -i PATH="$PATH" python3 -I "$CHECKER" audit-result --role "$name" --file /nonexistent 2>&1)
    if grep -qF -- 'unknown role' <<< "$out"; then bad+=" [$name]"; fi
  done
  if [ -z "$bad" ]; then pass "no unknown role among: $(echo $NAMES)"; else fail "unknown role for:$bad"; fi
fi

echo "=== edge: the skill names spec-review in a --role example ==="
if blank "$NAMES"; then fail "no --role name found in the orchestrator skill"
elif grep -qxF -- 'spec-review' <<< "$NAMES"; then pass "--role spec-review occurs in the skill"
else fail "the skill has no --role spec-review example"; fi

echo "=== edge: no stale role count of 13 ==="
stale=""
for f in "$PRODUCT" "$TECH"; do
  if [ ! -s "$f" ]; then stale+=" [missing: $f]"; continue; fi
  grep -qF -- '13 role definitions' "$f" && stale+=" [13 role definitions in ${f##*/}]"
  grep -qF -- '13 measure-*' "$f" && stale+=" [13 measure-* in ${f##*/}]"
done
if [ -z "$stale" ]; then pass "neither file contains '13 role definitions' or '13 measure-*'"; else fail "stale count text:$stale"; fi

# ---------------------------------------------------------------------------
echo ""
echo "=== Results ==="
for r in "${RESULTS[@]}"; do echo "$r"; done
TOTAL=$((PASS_COUNT + FAIL_COUNT))
echo "=== Total: $TOTAL checks (PASS=$PASS_COUNT, FAIL=$FAIL_COUNT) ==="
exit "$FAILED"

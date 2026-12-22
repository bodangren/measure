#!/usr/bin/env bash
# FR-5: the installer rows of the trial side b (the agents rows of
# bin/install-targets.tsv and the agent files they copy).
#
# The script runs the real installer (bin/install-measure-skill) on a fixture
# git repository inside a temporary world. The fixture holds the real agents/
# folder, three decoy files, and the agents rows of the real
# bin/install-targets.tsv. The real home folder is never written: the installer
# runs with HOME inside the temporary world, and the last check reads the real
# home to prove that it did not change.
#
# Every check prints "PASS: <label>" or "FAIL: <label>". The script does not
# stop at the first failure and ends with a labeled count.
#
# Usage: bash tests/dsh/test-trial-side-b-install.sh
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

# The integer of a labeled count line, for example "installed: 14" -> 14.
labeled_int() { # label text
  local label="$1" text="$2" value
  value="$(sed -n "s/^${label}:[[:space:]]*\([0-9][0-9]*\).*$/\1/p" <<<"$text" | head -n 1)"
  if [[ -z "$value" ]]; then
    printf 'no labeled integer for %s in: %s\n' "$label" "$text" >&2
    return 1
  fi
  printf '%s' "$value"
}

# The count of the files that match the glob, printed with a label.
labeled_count() { # label folder glob
  local count
  count="$(find "$2" -maxdepth 1 -type f -name "$3" 2>/dev/null | wc -l | tr -d ' ')"
  printf '%s: %s\n' "$1" "$count"
}

# True when every file of the source folder that matches the glob is in the
# target folder and equal to its source after the @HOME@ fill.
same_files() { # source-folder target-folder glob
  local src="$1" dst="$2" glob="$3" file name src_text dst_text
  while IFS= read -r file; do
    name="$(basename -- "$file")"
    if [[ ! -f "$dst/$name" ]]; then
      printf 'missing in the target: %s\n' "$name" >&2
      return 1
    fi
    src_text="$(cat -- "$file")"
    dst_text="$(cat -- "$dst/$name")"
    if [[ "$dst_text" != "${src_text//@HOME@/$HOME}" ]]; then
      printf 'not equal after the @HOME@ fill: %s\n' "$name" >&2
      return 1
    fi
  done < <(find "$src" -maxdepth 1 -type f -name "$glob" | sort)
  return 0
}

# The fingerprint of a folder: the name and the hash of every file in it.
folder_fingerprint() { # folder
  local folder="$1"
  if [[ ! -d "$folder" ]]; then
    printf 'absent\n'
    return 0
  fi
  (cd -- "$folder" && find . -maxdepth 1 -type f -print0 2>/dev/null | sort -z | xargs -0 -r sha256sum 2>/dev/null | sort)
}

# --- The temporary world ------------------------------------------------------

REAL_HOME="$HOME"
if [[ -d /tmp/opencode ]]; then export TMPDIR=/tmp/opencode; fi
W="$(mktemp -d -t measure-trial-install.XXXXXX)"
trap 'rm -rf -- "$W"' EXIT
FIXTURE="$W/repo"
export HOME="$W/home"
export XDG_CONFIG_HOME="$HOME/.config" XDG_STATE_HOME="$HOME/.local/state"
export XDG_DATA_HOME="$HOME/.local/share" XDG_CACHE_HOME="$HOME/.cache"
export GIT_CONFIG_NOSYSTEM=1
case "$HOME" in
  "$W"/*) ;;
  *)
    printf 'unsafe HOME outside the temporary world: %s\n' "$HOME" >&2
    exit 1
    ;;
esac
mkdir -p "$HOME" "$HOME/.agents" "$HOME/.config/opencode"

# The fixture repository: the real agents folder, the decoys, the real
# installer, and the agents rows of the real targets file.
mkdir -p "$FIXTURE/agents" "$FIXTURE/bin"
cp -R -- "$REPO_ROOT/agents/." "$FIXTURE/agents/"
printf 'a decoy that no row may install\n' >"$FIXTURE/agents/coder-orchestrator-old.md"
printf 'a decoy that no row may install\n' >"$FIXTURE/agents/xcoder-orchestrator.md"
printf 'a decoy that no row may install\n' >"$FIXTURE/agents/notes.md"
cp -- "$REPO_ROOT/bin/install-measure-skill" "$FIXTURE/bin/install-measure-skill"
chmod 755 -- "$FIXTURE/bin/install-measure-skill"
awk -F'\t' 'NF >= 3 && $1 !~ /^#/ && $1 == "agents"' "$REPO_ROOT/bin/install-targets.tsv" >"$FIXTURE/bin/install-targets.tsv"
git -C "$FIXTURE" init -q
git -C "$FIXTURE" add -A
git -C "$FIXTURE" -c user.name="Measure Test" -c user.email="test@example.invalid" commit -q -m "fixture"

OPENCODE_TARGET="$HOME/.config/opencode/agents"
AGENTS_TARGET="$HOME/.agents/agents"

# The real home before the script writes anything (it must not).
REAL_PROMPT="$REAL_HOME/.config/opencode/agents/measure-orchestrator.md"
REAL_PROMPT_BEFORE="$(sha256sum -- "$REAL_PROMPT" 2>/dev/null | cut -d' ' -f1)"
[[ -n "$REAL_PROMPT_BEFORE" ]] || REAL_PROMPT_BEFORE="absent"
REAL_FOLDER_BEFORE="$(folder_fingerprint "$REAL_HOME/.config/opencode/agents")"

# The install.
INSTALL_OUT="$("$FIXTURE/bin/install-measure-skill" --ref HEAD 2>&1)"
INSTALL_RC=$?
printf '%s\n' "$INSTALL_OUT"

# --- Checks -------------------------------------------------------------------

check "I1 the real repository holds a non-empty agents/coder-orchestrator.md" \
  test -s "$REPO_ROOT/agents/coder-orchestrator.md"

check "I2a the install exits 0" test "$INSTALL_RC" -eq 0

check "I2b the install output holds no warn line" \
  bash -c '! grep -qE "^warn: " <<<"$1"' _ "$INSTALL_OUT"

check "I2c the install output holds no skip line" \
  bash -c '! grep -qE "^skip " <<<"$1"' _ "$INSTALL_OUT"

check "I2d the install output names both agents targets" \
  bash -c 'grep -qE "^installed ~/\.config/opencode/agents from " <<<"$1" && grep -qE "^installed ~/\.agents/agents from " <<<"$1"' _ "$INSTALL_OUT"

check "I3 the opencode target holds a byte equal coder-orchestrator.md" \
  cmp -s -- "$REPO_ROOT/agents/coder-orchestrator.md" "$OPENCODE_TARGET/coder-orchestrator.md"

SOURCE_COUNTS="$(labeled_count source "$FIXTURE/agents" 'measure-*.md')"
OPENCODE_COUNTS="$(labeled_count installed "$OPENCODE_TARGET" 'measure-*.md')"
AGENTS_COUNTS="$(labeled_count installed "$AGENTS_TARGET" 'measure-*.md')"
printf '%s\n%s\n%s\n' "$SOURCE_COUNTS" "$OPENCODE_COUNTS" "$AGENTS_COUNTS"

SOURCE_N="$(labeled_int source "$SOURCE_COUNTS")"
OPENCODE_N="$(labeled_int installed "$OPENCODE_COUNTS")"
AGENTS_N="$(labeled_int installed "$AGENTS_COUNTS")"

check "I4a the source holds at least 12 measure-*.md files" \
  test "${SOURCE_N:-0}" -ge 12

check "I4b the installed count of the opencode target equals the source count" \
  test "${OPENCODE_N:-0}" -eq "${SOURCE_N:-0}"

check "I4c the installed count of the agents target equals the source count" \
  test "${AGENTS_N:-0}" -eq "${SOURCE_N:-0}"

check "I4d every measure-*.md of the source is equal in the opencode target after the @HOME@ fill" \
  same_files "$FIXTURE/agents" "$OPENCODE_TARGET" 'measure-*.md'

check "I4e every measure-*.md of the source is equal in the agents target after the @HOME@ fill" \
  same_files "$FIXTURE/agents" "$AGENTS_TARGET" 'measure-*.md'

check "I5a the decoys are absent in the opencode target" \
  bash -c 'for name in coder-orchestrator-old.md xcoder-orchestrator.md notes.md; do [[ ! -e "$1/$name" ]] || exit 1; done' _ "$OPENCODE_TARGET"

check "I5b the decoys are absent in the agents target" \
  bash -c 'for name in coder-orchestrator-old.md xcoder-orchestrator.md notes.md; do [[ ! -e "$1/$name" ]] || exit 1; done' _ "$AGENTS_TARGET"

check "I5c coder-orchestrator.md is absent in the agents target" \
  test ! -e "$AGENTS_TARGET/coder-orchestrator.md"

CHECK_OUT="$("$FIXTURE/bin/install-measure-skill" --ref HEAD --check 2>&1)"
CHECK_RC=$?
printf '%s\n' "$CHECK_OUT"

check "I6 the check mode exits 0 in the fixture world" test "$CHECK_RC" -eq 0

TSV="$REPO_ROOT/bin/install-targets.tsv"
TSV_TARGETS="$(awk -F'\t' 'NF >= 3 && $1 !~ /^#/ {print $2}' "$TSV" | sort)"
TSV_DUPES="$(awk -F'\t' 'NF >= 3 && $1 !~ /^#/ {print $2}' "$TSV" | sort | uniq -d)"
TSV_ROWS="$(printf '%s\n' "$TSV_TARGETS" | wc -l | tr -d ' ')"
TSV_UNIQUE="$(printf '%s\n' "$TSV_TARGETS" | uniq | wc -l | tr -d ' ')"

check "I7a every target of the real targets file has exactly one row" \
  test "$TSV_ROWS" -eq "$TSV_UNIQUE"

check "I7b no target of the real targets file has a second row" \
  test -z "$TSV_DUPES"

check "I7c the opencode agents row names coder-orchestrator.md" \
  bash -c '[[ "$(awk -F"\t" "\$2 == \"~/.config/opencode/agents\" {print \$3}" "$1")" == "@(measure-*|coder-orchestrator).md" ]]' _ "$TSV"

check "I7d the agents row keeps the measure-*.md pattern" \
  bash -c '[[ "$(awk -F"\t" "\$2 == \"~/.agents/agents\" {print \$3}" "$1")" == "measure-*.md" ]]' _ "$TSV"

REAL_PROMPT_AFTER="$(sha256sum -- "$REAL_PROMPT" 2>/dev/null | cut -d' ' -f1)"
[[ -n "$REAL_PROMPT_AFTER" ]] || REAL_PROMPT_AFTER="absent"
REAL_FOLDER_AFTER="$(folder_fingerprint "$REAL_HOME/.config/opencode/agents")"

check "I8 the real measure-orchestrator.md keeps its hash" \
  test "$REAL_PROMPT_BEFORE" = "$REAL_PROMPT_AFTER"

check "I8b the real opencode agents folder keeps its fingerprint" \
  test "$REAL_FOLDER_BEFORE" = "$REAL_FOLDER_AFTER"

# --- Summary ------------------------------------------------------------------

printf '=== Total: %d checks (PASS=%d, FAIL=%d) ===\n' "$((PASS_COUNT + FAIL_COUNT))" "$PASS_COUNT" "$FAIL_COUNT"
if ((FAIL_COUNT > 0)); then
  exit 1
fi
exit 0

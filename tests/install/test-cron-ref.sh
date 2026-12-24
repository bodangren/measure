#!/usr/bin/env bash
# Red test for task 1.3 (measure_machine_checks_followups5_20261224).
# C3.1-C3.4: cron install picks origin/main when that ref exists.
# Safety: stubbed crontab on PATH, HOME and all install targets under a temp dir.
# Never touches the real crontab, the real home folder, or an installed file.
set -uo pipefail

WORKTREE="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/../.." && pwd)"
SCRIPT_SRC="$WORKTREE/bin/install-measure-skill"
README_SRC="$WORKTREE/README.md"

FAILED=0
PASS_COUNT=0
FAIL_COUNT=0
RESULTS=()

pass() { PASS_COUNT=$((PASS_COUNT + 1)); RESULTS+=("PASS: $1"); printf 'PASS: %s\n' "$1"; }
fail() { FAIL_COUNT=$((FAIL_COUNT + 1)); FAILED=1; RESULTS+=("FAIL: $1"); printf 'FAIL: %s\n' "$1"; }

# --- Safety: temp sandbox ----------------------------------------------------
TMPROOT="$(mktemp -d)"
cleanup() { rm -rf -- "$TMPROOT"; }
trap cleanup EXIT

export HOME="$TMPROOT/home"
mkdir -p -- "$HOME"

# Safety check before the first run (required by card instructions).
if [[ "$HOME" != "$TMPROOT"/* ]]; then
  echo "FATAL: HOME is not under temp root: $HOME" >&2
  exit 3
fi
if [[ -z "$TMPROOT" || "$TMPROOT" == "/" ]]; then
  echo "FATAL: temp root is unsafe: $TMPROOT" >&2
  exit 3
fi
case "$HOME" in
  /home/*|/Users/*) echo "FATAL: HOME looks like a real home: $HOME" >&2; exit 3 ;;
esac
# Confirm no real crontab command will be used: stub comes first on PATH.
STUB_BIN="$TMPROOT/bin"
mkdir -p -- "$STUB_BIN"
export CRONTAB_STORE="$TMPROOT/crontab.store"
export CRONTAB_CAPTURE="$TMPROOT/crontab.captured"
export CRONTAB_LOG="$TMPROOT/crontab.log"

cat >"$STUB_BIN/crontab" <<'STUB'
#!/usr/bin/env bash
set -euo pipefail
store="${CRONTAB_STORE:?}"
capture="${CRONTAB_CAPTURE:?}"
log="${CRONTAB_LOG:?}"
printf 'crontab %s\n' "$*" >>"$log"
case "${1:-}" in
  -l)
    if [[ -f "$store" ]]; then
      cat -- "$store"
      exit 0
    fi
    echo "no crontab for $(id -un)" >&2
    exit 1
    ;;
  -)
    cat >"$store"
    cp -- "$store" "$capture"
    exit 0
    ;;
  *)
    echo "stub crontab: unexpected args: $*" >&2
    exit 1
    ;;
esac
STUB
chmod +x "$STUB_BIN/crontab"
export PATH="$STUB_BIN:$PATH"

# Verify stub is the one that will run (safety before first run).
resolved_crontab="$(command -v crontab)"
if [[ "$resolved_crontab" != "$STUB_BIN/crontab" ]]; then
  echo "FATAL: crontab is not the stub: $resolved_crontab" >&2
  exit 3
fi

# Helper: make a minimal git repo with the installer copy.
make_repo() {
  local repo="$1"
  mkdir -p -- "$repo/bin"
  cp -- "$SCRIPT_SRC" "$repo/bin/install-measure-skill"
  chmod +x "$repo/bin/install-measure-skill"
  # Minimal targets file and bundle so manual install can run.
  mkdir -p -- "$repo/skills/measure"
  printf '# test skill\n' >"$repo/skills/measure/SKILL.md"
  cat >"$repo/bin/install-targets.tsv" <<'TSV'
# bundle	target	files
skills/measure	~/.test-measure-skill	*
TSV
  git -C "$repo" init -q
  git -C "$repo" config user.email test@test.invalid
  git -C "$repo" config user.name "Test"
  git -C "$repo" add -A
  git -C "$repo" commit -qm "init"
  git -C "$repo" branch -M main
}

make_origin_main() {
  local repo="$1"
  local sha
  sha="$(git -C "$repo" rev-parse main)"
  mkdir -p -- "$repo/.git/refs/remotes/origin"
  printf '%s\n' "$sha" >"$repo/.git/refs/remotes/origin/main"
}

reset_crontab() {
  rm -f -- "$CRONTAB_STORE" "$CRONTAB_CAPTURE" "$CRONTAB_LOG"
}

# --- C3.1 --------------------------------------------------------------------
echo "=== C3.1 cron install writes --ref origin/main when origin/main exists ==="
(
  set -uo pipefail
  repo="$TMPROOT/repo-c31"
  make_repo "$repo"
  make_origin_main "$repo"
  reset_crontab
  # Seed an old measure line plus another line (must be kept).
  other_line="5 4 * * * /usr/bin/echo keep-me"
  old_line="17 * * * * $repo/bin/install-measure-skill >/dev/null 2>>\"\$HOME/.local/state/measure/install.log\" # measure-skill-install"
  printf '%s\n%s\n' "$other_line" "$old_line" >"$CRONTAB_STORE"

  out="$("$repo/bin/install-measure-skill" --cron install 2>&1)"
  rc=$?
  if [[ $rc -ne 0 ]]; then
    echo "FAIL:C3.1 exit code $rc: $out" >&2
    exit 1
  fi
  if [[ ! -f "$CRONTAB_CAPTURE" ]]; then
    echo "FAIL:C3.1 stub crontab did not receive a new line (code likely kept old line as already-installed). Output:" >&2
    printf '%s
' "$out" >&2
    exit 1
  fi
  captured="$(cat -- "$CRONTAB_CAPTURE")"
  # Must contain --ref origin/main
  if ! printf '%s\n' "$captured" | grep -Fq -- '--ref origin/main'; then
    echo "FAIL:C3.1 written line missing --ref origin/main. Got:" >&2
    printf '%s\n' "$captured" >&2
    exit 1
  fi
  # Must keep the other line
  if ! printf '%s\n' "$captured" | grep -Fxq -- "$other_line"; then
    echo "FAIL:C3.1 other crontab line was not kept. Got:" >&2
    printf '%s\n' "$captured" >&2
    exit 1
  fi
  # Must replace old measure line (only one measure line, and it is the new one)
  measure_count="$(printf '%s\n' "$captured" | grep -c -- '# measure-skill-install$' || true)"
  if [[ "$measure_count" -ne 1 ]]; then
    echo "FAIL:C3.1 expected exactly 1 measure line, got $measure_count. Got:" >&2
    printf '%s\n' "$captured" >&2
    exit 1
  fi
  # The single measure line must be the one with --ref origin/main
  measure_line="$(printf '%s\n' "$captured" | grep -- '# measure-skill-install$')"
  if ! printf '%s\n' "$measure_line" | grep -Fq -- '--ref origin/main'; then
    echo "FAIL:C3.1 the measure line lacks --ref origin/main: $measure_line" >&2
    exit 1
  fi
  # Old exact line must be gone
  if printf '%s\n' "$captured" | grep -Fxq -- "$old_line"; then
    echo "FAIL:C3.1 old measure line was not replaced. Got:" >&2
    printf '%s\n' "$captured" >&2
    exit 1
  fi
  echo "OK:C3.1"
) && pass "C3.1 cron install writes --ref origin/main and replaces old line (other lines kept)" || fail "C3.1 cron install writes --ref origin/main and replaces old line (other lines kept)"

# --- C3.2 --------------------------------------------------------------------
echo "=== C3.2 without origin/main ref the line stays as now ==="
(
  set -uo pipefail
  repo="$TMPROOT/repo-c32"
  make_repo "$repo"
  # No origin/main ref.
  reset_crontab
  out="$("$repo/bin/install-measure-skill" --cron install 2>&1)"
  rc=$?
  if [[ $rc -ne 0 ]]; then
    echo "FAIL:C3.2 exit code $rc: $out" >&2
    exit 1
  fi
  if [[ ! -f "$CRONTAB_CAPTURE" ]]; then
    echo "FAIL:C3.2 stub crontab did not receive a line (no capture file)" >&2
    exit 1
  fi
  captured="$(cat -- "$CRONTAB_CAPTURE")"
  expected="17 * * * * $repo/bin/install-measure-skill >/dev/null 2>>\"\$HOME/.local/state/measure/install.log\" # measure-skill-install"
  if ! printf '%s\n' "$captured" | grep -Fxq -- "$expected"; then
    echo "FAIL:C3.2 line is not the current form. Expected:" >&2
    printf '%s\n' "$expected" >&2
    echo "Got:" >&2
    printf '%s\n' "$captured" >&2
    exit 1
  fi
  # Must not contain --ref origin/main
  if printf '%s\n' "$captured" | grep -Fq -- '--ref origin/main'; then
    echo "FAIL:C3.2 line unexpectedly contains --ref origin/main. Got:" >&2
    printf '%s\n' "$captured" >&2
    exit 1
  fi
  echo "OK:C3.2"
) && pass "C3.2 without origin/main ref the cron line stays as now (no --ref)" || fail "C3.2 without origin/main ref the cron line stays as now (no --ref)"

# --- C3.3 --------------------------------------------------------------------
echo "=== C3.3 a run by hand with no --ref still reads main ==="
(
  set -uo pipefail
  repo="$TMPROOT/repo-c33"
  make_repo "$repo"
  # No origin/main ref; only main exists. Manual run (no --cron).
  mkdir -p -- "$HOME/.test-measure-skill"
  out="$("$repo/bin/install-measure-skill" 2>&1)"
  rc=$?
  if [[ $rc -ne 0 ]]; then
    echo "FAIL:C3.3 exit code $rc: $out" >&2
    exit 1
  fi
  # Must mention main (installed from main)
  if ! printf '%s\n' "$out" | grep -Fq -- 'from main ('; then
    echo "FAIL:C3.3 output does not show install from main. Got:" >&2
    printf '%s\n' "$out" >&2
    exit 1
  fi
  # Stamp must record ref main
  stamp="$HOME/.test-measure-skill/.measure-install"
  if [[ ! -f "$stamp" ]]; then
    echo "FAIL:C3.3 stamp not written: $stamp" >&2
    exit 1
  fi
  if ! grep -Fxq -- 'ref main' "$stamp"; then
    echo "FAIL:C3.3 stamp does not record ref main. Got:" >&2
    cat -- "$stamp" >&2
    exit 1
  fi
  echo "OK:C3.3"
) && pass "C3.3 manual run with no --ref installs from main (stamp records ref main)" || fail "C3.3 manual run with no --ref installs from main (stamp records ref main)"

# --- C3.4 --------------------------------------------------------------------
echo "=== C3.4 README states the ref of the hourly job ==="
(
  set -uo pipefail
  # The cron/hourly-job text must name origin/main (artifact evidence only).
  if grep -E 'cron|hourly' "$README_SRC" | grep -Fq -- 'origin/main'; then
    echo "OK:C3.4"
    exit 0
  fi
  echo "FAIL:C3.4 README cron/hourly text does not mention origin/main" >&2
  echo "Cron/hourly lines found:" >&2
  grep -nE 'cron|hourly' "$README_SRC" >&2 || true
  exit 1
) && pass "C3.4 README cron/hourly text states origin/main" || fail "C3.4 README cron/hourly text states origin/main"

# --- Keep-passing guardrail: --cron install ignores caller --ref --------------
echo "=== Guardrail: --cron install ignores caller --ref ==="
(
  set -uo pipefail
  repo="$TMPROOT/repo-guard-ref"
  make_repo "$repo"
  # No origin/main ref; caller passes --ref main explicitly but also no origin/main exists.
  # With current behavior (no origin/main) line should stay as now regardless of caller --ref.
  reset_crontab
  out="$("$repo/bin/install-measure-skill" --ref some-other --cron install 2>&1)"
  rc=$?
  if [[ $rc -ne 0 ]]; then
    echo "FAIL:guard-ref exit code $rc: $out" >&2
    exit 1
  fi
  captured="$(cat -- "$CRONTAB_CAPTURE")"
  # Should not contain the caller's ref
  if printf '%s\n' "$captured" | grep -Fq -- '--ref some-other'; then
    echo "FAIL:guard-ref cron line used caller --ref. Got:" >&2
    printf '%s\n' "$captured" >&2
    exit 1
  fi
  # Should still be a valid measure cron line
  if ! printf '%s\n' "$captured" | grep -Fq -- '# measure-skill-install'; then
    echo "FAIL:guard-ref no measure line written. Got:" >&2
    printf '%s\n' "$captured" >&2
    exit 1
  fi
  echo "OK:guard-ref"
) && pass "Guardrail: --cron install ignores caller --ref" || fail "Guardrail: --cron install ignores caller --ref"

# --- Keep-passing guardrail: no fetch (stub git logs calls) -------------------
echo "=== Guardrail: cron install does not fetch ==="
(
  set -uo pipefail
  repo="$TMPROOT/repo-guard-fetch"
  make_repo "$repo"
  make_origin_main "$repo"
  reset_crontab
  # git wrapper that logs calls and fails on fetch
  gitlog="$TMPROOT/git.calls"
  : >"$gitlog"
  realgit="$(command -v git)"
  cat >"$STUB_BIN/git" <<GITSTUB
#!/usr/bin/env bash
set -euo pipefail
echo "\$*" >>"$gitlog"
for arg in "\$@"; do
  if [[ "\$arg" == "fetch" ]]; then
    echo "stub git: fetch is forbidden" >&2
    exit 99
  fi
done
exec "$realgit" "\$@"
GITSTUB
  chmod +x "$STUB_BIN/git"
  out="$("$repo/bin/install-measure-skill" --cron install 2>&1)"
  rc=$?
  if [[ $rc -ne 0 ]]; then
    echo "FAIL:guard-fetch exit code $rc: $out" >&2
    exit 1
  fi
  if grep -qw -- 'fetch' "$gitlog"; then
    echo "FAIL:guard-fetch git fetch was called:" >&2
    cat -- "$gitlog" >&2
    exit 1
  fi
  echo "OK:guard-fetch"
) && pass "Guardrail: cron install does not run git fetch" || fail "Guardrail: cron install does not run git fetch"

# --- Summary -----------------------------------------------------------------
echo
echo "=== Summary ==="
echo "Total: $((PASS_COUNT + FAIL_COUNT)) checks (PASS=$PASS_COUNT, FAIL=$FAIL_COUNT)"
for r in "${RESULTS[@]}"; do echo "  $r"; done

if [[ $FAILED -ne 0 ]]; then
  exit 1
fi
exit 0

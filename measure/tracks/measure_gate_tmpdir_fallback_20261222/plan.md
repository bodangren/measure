# Plan: A gate command has a TMPDIR fallback

Status: in_progress, created 2026-12-22. Light card: no spec, no review, no gates.

Source: PM item of 2026-12-22. `/tmp` is a small tmpfs, and a gate test failed with a write error there.

## Phase 1

- [~] Task 1: With no `TMPDIR` from the caller, a gate command gets `${RA_TMP_FALLBACK:-/var/tmp/ra-tmp-<uid>}` (mode 700, never removed), as `heavy-run.sh` does. A `TMPDIR` from the caller stays.

# Plan: A gate command has a TMPDIR fallback

Status: done 2026-12-22, created 2026-12-22. Light card: no spec, no review, no gates.

Source: PM item of 2026-12-22. `/tmp` is a small tmpfs, and a gate test failed with a write error there.

## Phase 1

- [x] Task 1: With no `TMPDIR` from the caller, a gate command gets `${RA_TMP_FALLBACK:-/var/tmp/ra-tmp-<uid>}` (mode 700, never removed), as `heavy-run.sh` does. A `TMPDIR` from the caller stays. `a9899b6`
  - Evidence: `python3 -m unittest discover -s tests/spec_review_gate -p test_role_gate_heavy_run.py`: the new test failed before the change; 11 of 11 pass after it.

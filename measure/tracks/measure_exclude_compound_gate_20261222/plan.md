# Plan: --exclude keeps the shell operators of a gate command

Status: in_progress, created 2026-12-22. Light card: no spec, no review, no gates.

`--exclude` on a gate command with `&&` changes what runs, so a false pass is possible. `apply_exclusions` in `skills/measure-orchestrator/scripts/measure_interphase_checks.py` joins the tokens again and quotes `&&` as a plain argument.

## Phase 1

- [~] Task 1.1: A gate command with shell operators runs the same commands after `--exclude`, or the gate fails. One test with `&&`.

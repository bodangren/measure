# Plan: --exclude keeps the shell operators of a gate command

Status: done 2026-12-22, created 2026-12-22. Light card: no spec, no review, no gates.

`--exclude` on a gate command with `&&` changes what runs, so a false pass is possible. `apply_exclusions` in `skills/measure-orchestrator/scripts/measure_interphase_checks.py` joins the tokens again and quotes `&&` as a plain argument.

## Phase 1

- [x] Task 1.1: A gate command with shell operators runs the same commands after `--exclude`, or the gate fails. One test with `&&`. `104c979`
  - Evidence: `python3 -m unittest discover -s tests/spec_review_gate -p test_role_gate_heavy_run.py`: the new test failed before the change; 12 of 12 pass after it. The gate now refuses the exclusion for a command with shell syntax.

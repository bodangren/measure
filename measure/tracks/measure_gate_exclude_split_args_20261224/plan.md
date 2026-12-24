# Plan: Split command arguments in the gate exclude check

Status: in progress, started 2026-12-24.

- Paths: skills/measure-orchestrator/scripts/measure_interphase_checks.py, tests/spec_review_gate/test_role_gate_heavy_run.py

Source: Review A of `32f81f4` (F5) and Review B of `8a6d7a6` (B1, N1), carried from `measure_gate_list_followups_20261223` after its round limit.

F5 and N1 closed without a code change on 2026-12-24. `spec.md` holds the reasons and the evidence.

## Phase 1: Follow-ups

- [~] Nested braces: `--exclude` gives a nested brace list the same verdict as a flat list (`spec.md`, item 1). Write the failing test first.
- [ ] B1: `--exclude` refuses a `**` glob whose head holds the repository when it can select the excluded file (`spec.md`, item 2). Write the failing test first.

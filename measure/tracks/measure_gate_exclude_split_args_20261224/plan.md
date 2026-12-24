# Plan: Split command arguments in the gate exclude check

Status: planned, created 2026-12-24.

- Paths: skills/measure-orchestrator/scripts/measure_interphase_checks.py, tests/spec_review_gate/test_role_gate_heavy_run.py

Source: Review A of `32f81f4` (F5) and Review B of `8a6d7a6` (B1, N1), carried from `measure_gate_list_followups_20261223` after its round limit. No access, data, or user-step fault.

## Phase 1: Follow-ups

- [ ] F5: a name option keeps its value when a command splits a quoted argument, such as `env -S`. A literal list in an argument stays refused (`spec.md`). Write the failing test first.
- [ ] B1: `--exclude` refuses, or proves safe, a `**` glob whose literal head leaves the repository through `..` or an absolute path (`spec.md`). Write the failing test first.
- [ ] N1: an argument with a long `:` or `,` list takes less time, or the card records why the time is accepted (`spec.md`).

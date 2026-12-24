# Plan: Split command arguments in the gate exclude check

Status: planned, created 2026-12-24.

- Paths: skills/measure-orchestrator/scripts/measure_interphase_checks.py, tests/spec_review_gate/test_role_gate_heavy_run.py

Source: Review A of `32f81f4` (F5) and Review B of `8a6d7a6` (B1, N1), carried from `measure_gate_list_followups_20261223` after its round limit. No access, data, or user-step fault.

## Phase 1: Follow-ups

- [ ] F5: a name option keeps its value when a command splits a quoted argument, such as `env -S`. A literal list in an argument stays refused (`spec.md`). Write the failing test first.
- [ ] B1: `--exclude` refuses, or proves safe, a `**` glob whose literal head leaves the repository through `..` or an absolute path (`spec.md`). Write the failing test first.
- [ ] N1: an argument with a long `:` or `,` list takes less time, or the card records why the time is accepted (`spec.md`).
- [ ] Nested braces: `--exclude` refuses a nested brace pattern that selects the excluded file. Write the failing test first.
  - With `--exclude tests/unit/a/drop.test.js`, the gate passes `node --test tests/unit/a/drop.test.js tests/unit/a/{keep,{drop,x}}.test.js` and keeps the pattern. It refuses `{keep,drop}.test.js`.
  - Evidence of the fault (2026-12-24, main at 9cf2e28): `bash` expands the pattern to `drop.test.js`. Node 24 also runs that test when `sh` leaves the braces. The gate script of `9e89373` has the same brace rule.

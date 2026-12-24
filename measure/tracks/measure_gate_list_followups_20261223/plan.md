# Plan: Follow-ups of the gate exclude check

Status: in_progress, created 2026-12-23.

- Paths: skills/measure-orchestrator/scripts/measure_interphase_checks.py, skills/measure-orchestrator/scripts/measure_prereq.py, tests/spec_review_gate/test_role_gate_heavy_run.py, tests/spec_review_gate/test_prereq.py, tests/dsh/test-registry.sh, mods/measure-guard/tests/heavy-run.test.ts, measure/tracks.md, measure/tracks/measure_gate_list_followups_20261223

Source: Review A run 16025 and Review B run 16027 of `b27a633`. `spec.md` states what must be true for each finding, and its proof.

The folder case of the recursive-glob rule was added after the second spec review (run 16652, F4). No third spec review runs: Review A and final acceptance check it.

## Phase 1: Follow-ups [phase_base_sha: d872b55]

- [ ] F2: `--exclude` refuses a list item that names a folder that holds the excluded file. Name filters and script names stay accepted (`spec.md`, "Folder lists"). Write the failing tests first.
- [ ] L1: `--exclude` reads a `..` after a glob part as the shell does, and refuses a `**` glob that it cannot prove, also one that can select a folder that holds the excluded file (`spec.md`, "Recursive globs"). Write the failing tests first.
- [ ] F4, F5, and N3: the UTF-8 test reads stderr, the test comments are true, and the `not UTF-8` verdict prints no byte of a bad file.
- [ ] N4: `tests/dsh/test-registry.sh` starts no `basename` process in its loops and ends in less than 60 s.
- [x] N1 and N2: close with no code change.
  - Evidence: `spec.md`, section "Closed without a code change".

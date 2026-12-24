# Plan: Follow-ups of the gate exclude check

Status: in_progress, created 2026-12-23.

- Paths: skills/measure-orchestrator/scripts/measure_interphase_checks.py, skills/measure-orchestrator/scripts/measure_prereq.py, tests/spec_review_gate/test_role_gate_heavy_run.py, tests/spec_review_gate/test_prereq.py, tests/dsh/test-registry.sh, mods/measure-guard/tests/heavy-run.test.ts, measure/tracks.md, measure/tracks/measure_gate_list_followups_20261223

Source: Review A run 16025 and Review B run 16027 of `b27a633`. `spec.md` states what must be true for each finding, and its proof.

## Phase 1: Follow-ups [phase_base_sha: d872b55]

- [ ] L1: `--exclude` refuses a glob whose `..` follows a link that the glob reaches after its first glob character, such as `bridg*/jump/../*.test.js`. Write the failing test first.
- [ ] F4, F5, and N3: the UTF-8 test reads stderr, the test comments are true, and the `Fix:` text of the `not UTF-8` verdict covers a name and file content.
- [ ] N4: `tests/dsh/test-registry.sh` starts no `basename` process in its loops and ends in less than 60 s.
- [x] F2, N1, N2, and the `**` part of L1: close with no code change.
  - Evidence: `spec.md`, section "Closed without a code change". Reproducers ran on `d872b55` on 2026-12-24.

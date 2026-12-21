# Plan: Fast check order and two-patch round limit

Status: in_progress, created 2026-12-22. Light card: no spec, no review, no gates.

Source: PM order of 2026-12-22 05:20, due today 12:00. Measured over 72 h: checks ran one after another and patch rounds had no working limit. Outcome: the orchestrator skill makes the fast check order the rule.

## Phase 1

- [x] Task 1.1: Tests and rule change on the branch. Make the parallel check order and the two-patch round limit the rule in `skills/measure-orchestrator/SKILL.md`, `skills/measure-orchestrator/references/contracts.md`, `agents/measure-orchestrator.md`, and `skills/measure-orchestrator/scripts/measure_prereq.py`. Reviews A, B, C, the adversarial pass, and the UX review start together on the Green HEAD. After 2 failed fix rounds in one component, one measure-strategy step closes the class, then one Red, one Green, and one full parallel round. Remove the escalation key rule and its registry test. Done when both suites exit 0. — d6419f1
  - Evidence: red-first run of the changed suites on the old text failed (test_prereq.py 1 failure; test_s5_late_finding_stop.sh 10 FAIL; test_s6_fast_check_order.sh 19 FAIL). After the change: `bash tests/dsh/run.sh` exit 0 (20 passed, 0 failed); `bash tests/spec_review_gate/run.sh` exit 0 (29 suites, PASS=29, FAIL=0), both through heavy-run.
- [ ] Task 1.2: One review of the branch.
- [ ] Task 1.3: Merge to main, dated backups, install to ~/.agents/skills and the installed orchestrator prompts, push, `--check` clean.

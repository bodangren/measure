# Plan: Follow-ups of the lanes

Status: done, created 2026-12-23, closed 2026-12-24.

- Paths: skills/measure-orchestrator/scripts/measure_lanes.py, skills/measure-orchestrator/scripts/measure_prereq.py, tests/spec_review_gate/test_lanes.py, tests/spec_review_gate/test_prereq.py, CHANGELOG.md

Source: PM order of 2026-12-23. Findings of review `review-a-e1bc1f1.json` (run 15473) and of `review-a-98847e8.json` that the fix round left open. None loses data, opens access, or breaks a user step.

## Phase 1: Follow-ups [phase_base_sha: 2140271]

Red tests: commit 66fa8fd. Lane rules: commit 88c5afa. Gate: commit 4ac9238.
Fix round after Review A (run 16227): red commit cb0e732, code commit d1980d5.
Fix after Review A round 2 (run 16253): red commit 144e377, code commit 745c4c7.
After Review A run 16262: red commit 94cabc8, code commit 594b926.

- [x] 98847e8 N4: with more than one phase, a phase acceptance that names no phase serves no phase. d1980d5
  - Evidence: commit 4ac9238 and four tests in `test_prereq.py`. A card with one phase keeps such a result.
  - Such a pass also moves no phase end, so it makes no named review stale. A failed one still moves it.

- [x] e1bc1f1 N1: a `.service` unit with a sign-in or migration word in its path reads full, also under `measure/`. d1980d5
- [x] e1bc1f1 N2: Stripe service names match by prefix, and the missing services are in the list. 88c5afa

The open items moved to `measure_lanes_run_cuts_20261224` and `measure_lanes_missed_matches_20261224`.

- [x] Final acceptance, then close. — d872b55
  - Evidence: final acceptance passed at d872b55 (run 16647); CI run 51529874710 success on the same commit; closeout run 16653.
  - The green CI result counts for the full suites; no local full suite ran.

# Plan: Fewer repeated gate runs and review rounds

Status: done 2026-12-22, created 2026-12-22. Light card: no spec, no review, no gates.

Source: PM order of 2026-12-22. The order of work is step 3, 1, 2, 4. Each step is a small change with its own test. It goes live when its tests pass.

## Phase 1

- [x] Step 3: No second full suite when nothing changed. `PROJECT_TESTS` accepts an earlier pass when the diff since that commit touches only `measure/`, and the work tree is clean outside `measure/`. `a19a3e3`
  - Evidence: `python3 -m unittest discover -s tests/spec_review_gate -p test_project_tests_reuse.py`: 12 of 12 failed before the change and passed after it.
- [x] Step 1: A reviewer that passed does not run again. Only the role that failed reviews the fix, and it reads only the fix. Exception: when the fix changes sign-in, access rights, student data, payments, or a database migration, Review B also runs again. `25ac5be`
  - Evidence: `python3 -m unittest discover -s tests/spec_review_gate -p test_prereq.py`: five of the six new tests failed before the change; 25 of 25 pass after it.
- [x] Step 2: The round limit counts for the phase, not for each component. After two failed fix rounds: one redesign step, then the rest becomes follow-up cards. Only an open access or data fault may hold the phase longer. `03ac5f9`
  - Evidence: `python3 -m unittest discover -s tests/spec_review_gate -p test_prereq.py`: the new tests failed before the change; 30 of 30 pass after it. The stale test `test_s5b_standalone.sh` failed CI run 51041352016; `c112791` fixed it; CI run 51042404633 passed.
- [x] Step 4: Final acceptance of an art, text, or document card runs no code suite. It checks the assets and the evidence. `0341e75`
  - Evidence: `python3 -m unittest discover -s tests/spec_review_gate -p test_asset_card.py`: the tests failed before the change; 9 of 9 pass after it. CI run 51049686395 on `d6033e1` passed.
  - Fix of a design fault (2026-12-22): a card that changed only code under `measure/` skipped the suite. Under `measure/`, only `runs/`, `tracks/`, `archive/`, and documents now count as records. `a0af54f`, merge `725a5bf`.
- [x] Task 5: A pass must be true (PM, added 2026-12-22, after step 4). When the plan has no `Paths` line, `scripts/jobs/track-scope` of advantage-pr counts a commit with no tag and no path as in scope. A commit tagged for another track stays skipped. A plan with a `Paths` line behaves as today. `5a7dd3b58` (advantage-pr), `0274156`
  - Evidence: `python3 -I tests/jobs/track_scope.test.py` in advantage-pr: the new test failed before the change; 15 of 15 pass after it. A read-only run on a real track with no `Paths` line: skipped commits went from 8 to 0. CI run 51062635417 on `725a5bf` passed.

# Plan: Follow-ups of the final reviews

Status: done, created 2026-12-24, closed 2026-12-24. [Spec](./spec.md)

- Paths: skills/measure-orchestrator/scripts, tests

Source: the reviews of `2140271` and `032d227`. None loses data or breaks a user step.

## Phase 1: Follow-ups [phase_base_sha: 5ae0dfb]

The commands of `measure/gates.json` do not select one Python test file. For G1, S1, and D1, set `RED_TEST_COMMAND` and `GREEN_TEST_COMMAND` to `bash tests/spec_review_gate/run.sh <files>`. The files are `test_role_gate_heavy_run.py` (G1), `test_lanes.py` (S1), and `test_project_tests_reuse.py test_prereq.py` (D1).

- [x] G1: A glob with mixed parts through a leading symbolic link: `alias/**/unit/**/drop.test.js` can still select an excluded file, and `alias/*/unit/**/drop.test.js` can wrongly block one. Match such a glob one folder at a time (`linked_match`), or refuse it. (87aea5b)
  - Red: `bash tests/spec_review_gate/run.sh test_role_gate_heavy_run.py` exited 1. The gate accepted three unsafe globs and refused one safe glob. The controls passed.
- [x] S1: Two narrow sign-in shapes read Standard: a bare `login()` in a neutral path, and `cookies().set` of a session (`measure_lanes.py`). (87aea5b)
  - Red: `bash tests/spec_review_gate/run.sh test_lanes.py` exited 1. Both bare calls and six cookie writes gave Standard without the sign-in flag. The controls passed.
- [x] D1: A new untracked executable under `measure/` still reads as a clean tree (`clean_outside_measure`). The gate's own close result stays clean in every command that reads the tree, and only that file. (87aea5b)
  - Red: `bash tests/spec_review_gate/run.sh test_project_tests_reuse.py` exited 1. Four dirty entries read clean. Both file modes reused the pass instead of running the tests again. The controls passed.
  - Red: `bash tests/spec_review_gate/run.sh test_prereq.py` exited 1 with seven failures. The gate omitted the path and digest, accepted two copies, changed bytes and a link, and kept an unrecorded executable. An untracked tool did not block machine checks. The original executable result passed the next acceptance.
  - Green: the four test files exited 0 one at a time at 87aea5b (48, 89, 17 and 105 tests).
  - Review fixes of 216b293 (seven findings): tests 66845ac, code e934c83.
  - Review fixes of a856be7 (F8, F9): tests 02965a0, code e2b5e08.
  - Finding F5 of the second spec review is folded in. Review A and final acceptance check it. There is no third spec review.
- C1 (cleanup of old worktrees and merged branches, with the C1 row of the spec) moved to `measure_final_review_followups2_20261224` on 2026-12-24. It is no task of this card.
- [x] Merge into main and go live. 43a30a4
  - Evidence: merge commit 43a30a4 merges the branch at 4ec4902 into main. Live: 2026-12-24 19:41:38 +07.
- [x] Final acceptance, then close. 43a30a4
  - Evidence: final acceptance passed at 43a30a4 (run 16974), with PREREQ PASS at the same commit. CI run 51587175049 on 43a30a4 passed. Closeout run 16979.
  - The green CI result counts for the full suites; no local full suite ran.

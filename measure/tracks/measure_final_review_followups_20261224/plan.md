# Plan: Follow-ups of the final reviews

Status: in progress, created 2026-12-24. [Spec](./spec.md)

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
- [b] C1: Remove the lanes, suffix, flake, close-on-green, track base, files narrow, gate follow-ups, gate open items (`measure-wt-gate-open`, branch `measure/gate_review_followups_20261223`), final review faults (`measure-wt-review-faults`, branch `measure/final_review_faults_20261224`), and two duel d-15584 worktrees and their merged branches with `cleanup worktrees` (dry run, then `--go`). Moved from Task 3.3 of `measure_lanes_by_risk_20261223`. Added 2026-12-24: the worktree `measure-wt-index-names`, and the branches `measure/index_quoted_names_20261224` and `measure/final_acceptance_faults_20261224`. (deferred:closeout) The orchestrator runs it after the merge, once the worktrees are 24 h old.
  - The tool keeps a worktree with a HEAD under 24 h old. Branch heads: lanes_small_parts 3f0303a, gate_test_suffixes 3f0303a, flake_rule 2066774, close_on_green 7514f49, track_base_fallbacks e59b55d, duel/d-15584-a 1f42240, track_card_files_narrow 47abbef. The d-15584-b worktree is detached at 3be6e75. Added 2026-12-23: `measure-wt-followups`, branch measure/gate_followups_20261223 at 920fcb2, merged in d233800. Added 2026-12-23: the worktree `/tmp/opencode/measure-fold-roles`, branch measure/fold_role_edits_20261223 at c3ec19c, merged in c3ec19c.
  - Order of the steps:
    1. Keep the detached commit: `git branch kept/d-15584-b 3be6e75`. The command `git branch --contains 3be6e75` must print that branch. Without it, leave `measure-d-15584-b` in place. The branch `kept/d-15584-b` stays.
    2. Run `cleanup worktrees` as a dry run. Run it with `--go` only when the dry run selects no worktree outside the named list.
    3. Delete each named merged branch that has no worktree with `git branch -d`. Never use `-D`.
    4. Run `git branch --contains 3be6e75` again.
  - Dry run 2026-12-24: 7 worktrees, all KEEP, 0 bytes. Six have a HEAD under 24 h old or a session in the last 24 h. `measure-d-15584-b` is detached at 3be6e75, which no branch holds.
  - The worktrees of lanes small, suffix, flake, close-on-green, track base, files narrow, gate follow-ups, gate open items, and `measure-fold-roles` are already gone. Their merged branches remain. The tool deletes a branch only with its worktree, so they need `git branch -d`.

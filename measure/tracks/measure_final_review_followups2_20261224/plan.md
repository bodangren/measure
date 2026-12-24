# Plan: Follow-ups of the final reviews, second card

Status: planned, created 2026-12-24.

- Paths: skills/measure-orchestrator/scripts, tests

Source: the review and Green notes of `measure_final_review_followups_20261224`, and its cleanup task.

## Phase 1: Follow-ups

- [ ] X1: The exclude check (`measure_interphase_checks.py`) reads some globs wrong.
  - Review A F10: with no link, a glob with two recursive parts is accepted. `tests/**/unit/**/drop.test.js` and `target/**/**/?/**` let `bash` with globstar select the excluded file. Also at `5ae0dfb`.
  - With no link, a nested brace list is accepted: `tests/unit/a/{keep,{drop,x}}.test.js` with `--exclude tests/unit/a/drop.test.js`. Found at the setup of the source card.
  - Review A F12: a brace list in a folder position keeps the bound of 256 readings with no link. `packages/{400 names}/src/*.test.js` is refused with a `through a link` message. Align the bound, the message, and the test name `test_brace_lists_with_no_link_have_no_bound`.
  - Review A F6: the fallback mask removes a `**` inside a name. `alias/a**/drop.test.js` is refused, and `bash` does not select `tests/adrop.test.js`.
  - Review B F4: a `**` glob under a link to itself selects nothing, and the reason says that it picks up the file. Name the loop as the reason.
- [ ] D1: The dirty-tree check and the close record.
  - Review B F3: `untracked_record` reads a whole untracked executable into memory for its hash. Bound the read by size.
  - Review C F3: the "pass not recorded" line gives the wrong cause for an untracked entry.
  - A worktree that is removed and added again under the same name gets the same git folder name. A copy of the old close result reads clean there.
  - Review A F11: the dirty-refusal test in `test_prereq.py` leaves its fixture after a failed subtest.
- [ ] S1: Lane rules and records.
  - Review A F5: `measure_lanes.py` misses a cookie `name:` that comes after a nested object.
  - `(await cookies()).delete("session")` does not match the deletion rule. Found at the setup of the source card.
  - Review A F7: the plan of the source card states test counts that later tests make stale. Cite the Green log.
- [ ] C1: Remove the old worktrees and merged branches with `cleanup worktrees`. Moved from `measure_final_review_followups_20261224`, and before that from Task 3.3 of `measure_lanes_by_risk_20261223`.
  - Named worktrees: `measure-d-15584-b` (detached at 3be6e75), `measure-wt-review-faults`, `measure-wt-index-names`, `measure-wt-gate-list`, `measure-wt-lanes-fu`, `measure-wt-final-review`, `measure-wt-mcf3`, `measure-wt-mcf4`, `measure-wt-run-cuts`, and `/tmp/opencode/wt-mcf`.
  - `measure-wt-mcf4` held the card `measure_machine_checks_followups4_20261224`. That card is merged (9550552) and archived.
  - Also named, already gone at the last check: the worktrees of lanes small, suffix, flake, close-on-green, track base, files narrow, gate follow-ups, gate open items, and `/tmp/opencode/measure-fold-roles`.
  - Named merged branches, with their heads: `duel/d-15584-a` 1f42240, `measure/lanes_small_parts_20261223` 3f0303a, `measure/gate_test_suffixes_20261223` 3f0303a, `measure/flake_rule_20261223` 2066774, `measure/close_on_green_20261223` 7514f49, `measure/track_base_fallbacks_20261223` e59b55d, `measure/track_card_files_narrow_20261223` 47abbef, `measure/gate_followups_20261223` 920fcb2, `measure/gate_review_followups_20261223` 8a59f25, `measure/fold_role_edits_20261223` c3ec19c, `measure/final_review_faults_20261224` 3e352cb, `measure/final_acceptance_faults_20261224` afc0094, `measure/index_quoted_names_20261224` b5cbb8f.
  - Added 2026-12-24: `measure/gate_list_followups_20261224` 10013bf, `measure/lanes_followups_20261224` d872b55, `measure/machine_checks_followups_20261223` 323766c, `measure/machine_checks_followups3_20261224` 9ec5265, `measure/lanes_run_cuts_20261224` 2d9ce60, `measure/machine_checks_followups4_20261224` after its merge, and `measure/final_review_followups_20261224` after its merge.
  - Order of the steps:
    1. Keep the detached commit: `git branch kept/d-15584-b 3be6e75`. The command `git branch --contains 3be6e75` must print that branch. Without it, leave `measure-d-15584-b` in place. The branch `kept/d-15584-b` stays.
    2. Run `cleanup worktrees` as a dry run. Run it with `--go` only when the dry run selects no worktree outside the named list. The tool keeps a worktree with a HEAD under 24 h old.
    3. Delete each named merged branch that has no worktree with `git branch -d`. Never use `-D`.
    4. Run `git branch --contains 3be6e75` again.

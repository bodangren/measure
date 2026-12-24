# Plan: Worktree cleanup

Status: planned, created 2026-12-25.

- Paths: none; cleanup, not code.

Source: the cleanup task C1 moved from [the second follow-up card](../../archive/measure_final_review_followups2_20261224/plan.md), and before that from Task 3.3 of `measure_lanes_by_risk_20261223`.

## Phase 1: Cleanup

- [ ] C1: Remove the old worktrees and merged branches with `cleanup worktrees`.
  - Files: none; C1 is cleanup, not code.
  - Named worktrees: `measure-d-15584-b` (detached at 3be6e75), `measure-wt-review-faults`, `measure-wt-index-names`, `measure-wt-gate-list`, `measure-wt-lanes-fu`, `measure-wt-final-review`, `measure-wt-mcf3`, `measure-wt-mcf4`, `measure-wt-run-cuts`, and `/tmp/opencode/wt-mcf`.
  - `measure-wt-mcf4` held the card `measure_machine_checks_followups4_20261224`. That card is merged (9550552) and archived.
  - Also named, already gone at the last check: the worktrees of lanes small, suffix, flake, close-on-green, track base, files narrow, gate follow-ups, gate open items, and `/tmp/opencode/measure-fold-roles`.
  - Named merged branches, with their heads: `duel/d-15584-a` 1f42240, `measure/lanes_small_parts_20261223` 3f0303a, `measure/gate_test_suffixes_20261223` 3f0303a, `measure/flake_rule_20261223` 2066774, `measure/close_on_green_20261223` 7514f49, `measure/track_base_fallbacks_20261223` e59b55d, `measure/track_card_files_narrow_20261223` 47abbef, `measure/gate_followups_20261223` 920fcb2, `measure/gate_review_followups_20261223` 8a59f25, `measure/fold_role_edits_20261223` c3ec19c, `measure/final_review_faults_20261224` 3e352cb, `measure/final_acceptance_faults_20261224` afc0094, `measure/index_quoted_names_20261224` b5cbb8f.
  - Added 2026-12-24: `measure/gate_list_followups_20261224` 10013bf, `measure/lanes_followups_20261224` d872b55, `measure/machine_checks_followups_20261223` 323766c, `measure/machine_checks_followups3_20261224` 9ec5265, `measure/lanes_run_cuts_20261224` 2d9ce60, `measure/machine_checks_followups4_20261224` after its merge, and `measure/final_review_followups_20261224` after its merge.
  - Added 2026-12-25: worktrees `measure-wt-lanedb` (branch `measure/lane_database_followups_20261224` at 53aec058), `measure-wt-finalfu2` (branch `measure/final_review_followups2_20261224`), `measure-wt-exsplit` (branch `measure/gate_exclude_split_args_20261224` at ed158d7e), `measure-wt-gsf` (branch `measure/gate_sample_faults_20261224` at bbeb7a3d), `measure-wt-guard-vision` (branch `measure/guard_vision_refusal_20261224` at be0dcee6), and `measure-wt-mcf5` (branch `measure/machine_checks_followups5_20261224` at 08712875). Merged branches: `measure/lane_database_followups_20261224` 53aec058, `measure/final_review_followups2_20261224` 59c02fa2 (merge 0c7886b2), `measure/gate_exclude_split_args_20261224` ed158d7e, `measure/gate_sample_faults_20261224` bbeb7a3d, `measure/guard_vision_refusal_20261224` be0dcee6, and `measure/machine_checks_followups5_20261224` 08712875.
  - Order of the steps:
    1. Keep the detached commit: `git branch kept/d-15584-b 3be6e75`. The command `git branch --contains 3be6e75` must print that branch. Without it, leave `measure-d-15584-b` in place. The branch `kept/d-15584-b` stays.
    2. Run `cleanup worktrees` as a dry run. Run it with `--go` only when the dry run selects no worktree outside the named list. The tool keeps a worktree with a HEAD under 24 h old.
    3. Delete each named merged branch that has no worktree with `git branch -d`. Never use `-D`.
    4. Run `git branch --contains 3be6e75` again.
  - Not code: the whole task is cleanup with no code change. This card does not run C1.

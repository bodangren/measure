# Plan: Follow-ups of the final reviews

Status: planned, created 2026-12-24.

- Paths: skills/measure-orchestrator/scripts, tests

Source: the reviews of `2140271` and `032d227`. None loses data or breaks a user step.

## Phase 1: Follow-ups

- [ ] A glob with mixed parts through a leading symbolic link: `alias/**/unit/**/drop.test.js` can still select an excluded file, and `alias/*/unit/**/drop.test.js` can wrongly block one. Match such a glob one folder at a time (`linked_match`), or refuse it.
- [ ] Two narrow sign-in shapes read Standard: a bare `login()` in a neutral path, and `cookies().set` of a session (`measure_lanes.py`).
- [ ] A new untracked executable under `measure/` still reads as a clean tree (`clean_outside_measure`).
- [ ] Remove the lanes, suffix, flake, close-on-green, track base, files narrow, gate follow-ups, gate open items (`measure-wt-gate-open`, branch `measure/gate_review_followups_20261223`), final review faults (`measure-wt-review-faults`, branch `measure/final_review_faults_20261224`), and two duel d-15584 worktrees and their merged branches with `cleanup worktrees` (dry run, then `--go`). Moved from Task 3.3 of `measure_lanes_by_risk_20261223`. Added 2026-12-24: the worktree `measure-wt-index-names`, and the branches `measure/index_quoted_names_20261224` and `measure/final_acceptance_faults_20261224`.
  - The tool keeps a worktree with a HEAD under 24 h old. Branch heads: lanes_small_parts 3f0303a, gate_test_suffixes 3f0303a, flake_rule 2066774, close_on_green 7514f49, track_base_fallbacks e59b55d, duel/d-15584-a 1f42240, track_card_files_narrow 47abbef. The d-15584-b worktree is detached at 3be6e75. Added 2026-12-23: `measure-wt-followups`, branch measure/gate_followups_20261223 at 920fcb2, merged in d233800. Added 2026-12-23: the worktree `/tmp/opencode/measure-fold-roles`, branch measure/fold_role_edits_20261223 at c3ec19c, merged in c3ec19c.

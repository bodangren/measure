# Plan: Lanes by risk

Status: in_progress, created 2026-12-23.

- Paths: skills/measure-orchestrator, agents, tests, measure/tracks/measure_fast_check_order_20261222/plan.md, measure/tracks.md

## Phase 1: Lanes [phase_base_sha: 38cd3ee]

- [x] Task 1.1: Text parts: one Green family per phase, the final-acceptance `--for` value, the gate export before acceptance, and the cleanup tool. 471b30a
  - Evidence: commit 4be1c95.
- [x] Task 1.2: The lane function, the `lane` command, and the sample counter, with table-driven tests first. 471b30a
  - Evidence: red 44d53af and 363802d, code 72eda85 and ad82173; tests/spec_review_gate/test_lanes.py, 29 tests pass.
- [x] Task 1.3: Lanes in the prerequisite and the closeout gate, the round 2 carry, rule 3, and the 30 output lines. 471b30a
  - Evidence: f1465f7, 0615e65, 759cf60; test_prereq.py 82 tests and test_checker.py 56 tests pass.
- [x] Task 1.4: Align the skill, the contracts, and the role files. Skill plus measure-* roles stay under 25126 words. 471b30a
  - Evidence: 5cbb684, af293a6, 6bd8ffc; the word count of the skill, its references, and the measure-* role files is under 25126.
- [x] Task 1.5: One Review A per round, then merge and install. No PM wait. c5488c1
  - Evidence: merged in c5488c1; `main` 7f5b240 on the remote; installed live 2026-12-23 08:49:49 +07.

## Phase 2: Fix round after the lane trial [phase_base_sha: 98847e8]

- [x] Task 2.1: Failing tests from the trial cases. ba6c2f6
  - Evidence: red commits ba6c2f6 and 5a5a3da.
- [x] Task 2.2: Batched git reads, committed files plus the Paths files, and no commit of another card. 041f3ef
  - Evidence: 5aaadd8, 0a04446, 041f3ef; 52 lane tests, 82 prerequisite tests, 56 checker tests pass.
- [x] Task 2.3: restrictTo guards, narrower path words and Stripe match, sign-out deletes, and no self-read of the rules file. 5aaadd8
  - Evidence: 5aaadd8; 27 exclusion tests and 17 asset card tests pass.
- [x] Task 2.4: Prove the same track files as the scope tool on the trial cards, then measure each card from its own worktree. 041f3ef
  - Evidence: the same paths as the scope tool on all 71 trial cards; 71 of 71 lanes in under 30 s, the slowest 16.2 s; 17 of 18 Full lanes rest on a real file.
  - The five commits of this phase were rewritten from head 9b444ca before any push, to give the test cases neutral names.
  - Known limit for the follow-up card at install: a pure access rule in a logic file needs a person to raise the lane.
  - Known limit for the same card: a bare `.role` compare with a student value reads as an access check, also on a text record.
- [x] Task 2.5: Short Review A of 98847e8..HEAD, then merge and install. One Review A per round; no PM wait. c5488c1
  - Evidence: Review A passed at e1bc1f1 (run 15473) and at 3f0303a (run 15476); merged in c5488c1.
- [x] Task 2.6: Fix the false Full matches and the slow lane that the trial on real cards found, one short review, then install. c5488c1
  - Evidence: live 2026-12-23 08:49:49 +07; `bin/install-measure-skill --check` prints "No differences" at main 7f5b240; 24 backups with the suffix .bak-20261223-lanes.
  - Proof with the installed `lane` command on the 71 trial cards: 0 errors, 16 Full, 55 Standard, slowest 25.6 s at a load of 16 to 19.
  - Two cards read Standard only from a checkout without their branch; on the branch both read Full.
  - The live sample counter uses `~/.local/state/measure/lanes.json`; `MEASURE_LANE_STATE` overrides it.
- [x] Task 2.7: The gate counts `.test.` and `.spec.` files with the extensions mjs, cjs, mts, and cts as test files (PM fault report). f143951
  - Evidence: red 6d9ce24, code f143951; 22 test files that read the gate script, and the prerequisite and exclusion tests, pass.

## Phase 3: Closeout

- [b] deferred:date 2026-12-24 Task 3.2: Proof for the PM: runs per accepted phase and card, by lane, for the first ten cards after live, against 45 to 111. Read the data after 09:00.
- [ ] Task 3.3: After 2026-12-24 09:00, remove the lanes, suffix, flake, close-on-green, track base, files narrow, gate follow-ups, gate open items (`measure-wt-gate-open`, branch `measure/gate_review_followups_20261223`), and two duel d-15584 worktrees and their merged branches with `cleanup worktrees` (dry run, then `--go`).
  - The tool keeps a worktree with a HEAD under 24 h old. Branch heads: lanes_small_parts 3f0303a, gate_test_suffixes 3f0303a, flake_rule 2066774, close_on_green 7514f49, track_base_fallbacks e59b55d, duel/d-15584-a 1f42240, track_card_files_narrow 47abbef. The d-15584-b worktree is detached at 3be6e75. Added 2026-12-23: `measure-wt-followups`, branch measure/gate_followups_20261223 at 920fcb2, merged in d233800. Added 2026-12-23: the worktree `/tmp/opencode/measure-fold-roles`, branch measure/fold_role_edits_20261223 at c3ec19c, merged in c3ec19c.
- [ ] Not before 4 January: Task 3.1: Final acceptance, then close. Held: full suites; CI runs them on each push.

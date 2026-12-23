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
- [ ] Task 1.5: One Review A per round, then merge and install. No PM wait.

## Phase 2: Fix round after the lane trial [phase_base_sha: 98847e8]

- [~] Task 2.1: Failing tests from the trial cases.
- [ ] Task 2.2: Batched git reads, committed files plus the Paths files, and no commit of another card.
- [ ] Task 2.3: restrictTo guards, narrower path words and Stripe match, sign-out deletes, and no self-read of the rules file.
- [ ] Task 2.4: Prove the same track files as the scope tool on the trial cards, then measure each card from its own worktree.
- [ ] Task 2.5: Short Review A of 98847e8..HEAD, then merge and install. One Review A per round; no PM wait.
- [~] Task 2.6: Fix the false Full matches and the slow lane that the trial on real cards found, one short review, then install.

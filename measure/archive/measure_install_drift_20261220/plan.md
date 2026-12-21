# Plan: Fold the 15 drifted installed Measure files into source

Status: planned, created 2026-12-20. Light card: no spec, no review, no gates.

Source: decision D1 of `measure_trial_side_b_20261220` (test-strategy.md section 7, option C). In the real HOME, `bin/install-measure-skill --check` lists 17 local-edit lines. Two belong to the track `measure_trial_side_b_20261220`. The other 15 are 13 role prompts in `~/.config/opencode/agents` and two SKILL.md files.

## Phase 1

- [x] Task 1.1: Fold or adopt each of the 15 local-edit files that `bin/install-measure-skill --check` lists. Fold an installed edit into the repo source, or adopt the repo source over it. Record the choice for each file. These are live shared files: follow the AGENTS.md section 7 three-step go-live (shadow log, one repo, then all) and make a dated backup of each installed file first. Done when `bin/install-measure-skill --check` lists none of the 15 files.
  Evidence (build session, 2026-12-22, source commit 11650a4 on branch `measure/install_drift_20261220`):
  - The installer copies each source file to its target as is. It has no rendering step. It reads the bundles from the ref (default `main`), not from the working tree. `--check` writes nothing.
  - The check against the branch (`--ref measure/install_drift_20261220 --check`) no longer lists the 14 folded files and the build-graph file in `~/.agents`.
  - Every installed-only hunk was a live edit that the source lacked. No hunk was older text that the source had replaced. All 15 files are FOLD. The installed copy is the source now.
  - Two files stay out of scope: `~/.config/opencode/agents/measure-orchestrator.md` and `~/.agents/skills/measure-orchestrator/SKILL.md` (track `measure_maker_pair_green_first_20261221`).

  | File | Choice | Reason |
  | --- | --- | --- |
  | coder-orchestrator.md | FOLD | Live PM edits of 2026-12-21: a side b rule sentence and `--exclude-route` in step 7. `ra-quota pick` supports `--exclude-route`. |
  | measure-adversarial-testing.md | FOLD | PM 2026-12-12 result block paragraph and the block file reference. |
  | measure-closeout.md | FOLD | Same result block paragraph and reference. |
  | measure-final-acceptance.md | FOLD | Result block paragraph, plus `track-scope` path rule (the script exists), gate-only wording (PM 2026-11-25), and the `doctor.sh` rule (PM 2026-11-25). |
  | measure-jr-green.md | FOLD | Result block paragraph. |
  | measure-mid-red.md | FOLD | Result block paragraph. |
  | measure-orchestrator-audit.md | FOLD | Result block paragraph and reference. |
  | measure-phase-acceptance.md | FOLD | Result block paragraph and reference. |
  | measure-review-a-correctness.md | FOLD | Result block paragraph and reference. |
  | measure-review-b-security.md | FOLD | Result block paragraph and reference. |
  | measure-review-c-ux-api.md | FOLD | Result block paragraph and reference. |
  | measure-spec-review.md | FOLD | Result block paragraph and reference. |
  | measure-strategy.md | FOLD | Result block paragraph. |
  | measure-ux-browser-review.md | FOLD | Result block paragraph and reference. |
  | ~/.agents/skills/build-graph/SKILL.md | FOLD | The installed file is a newer rewrite (405 lines, `repo-graph` CLI). The source is the 2026-10-31 text (333 lines). Adopt would lose the rewrite. The newest copy is in the repo-graph project, `.agents/skills/build-graph/SKILL.md` (435 lines). See the question in the report. |

  Added source file: `agents/measure-agent-result-block.md` (copy of the live file). The role prompts name it, and `outcomes_close.py` reads the `run_id` that it defines. It is not a role. The test `test_s2_role_docs.sh` now leaves it out of the role count. The same test now holds the folded anchors and the folded `track-scope` diff command.

  Tests (worktree): `tests/dsh/run.sh` exit 0 (18 passed, 0 failed). `tests/spec_review_gate/run.sh` exit 0 (28 suites, 0 failed). `tests/ci/run.sh` exit 0. `tests/readme/run.sh` exit 1 on `test-readme-heavy-run.sh`. This test compares the plugin README with commit `cd3c41b`. No file of the plugin README changed in this card.

- [x] Task 1.2: Install with dated backups `.bak-YYYYMMDD-drift` of each installed file, three-step go-live (shadow, one repo, all) per AGENTS.md section 7. Done when `bin/install-measure-skill --check` lists none of the folded files.
  Evidence (install session, 2026-12-22, main at c9aed98, run_id 14354):
  - Shadow check (`--ref measure/install_drift_20261220 --check`, exit 1) listed the two out-of-scope local-edit lines plus `different` for `~/.claude/skills/build-graph/SKILL.md` and 13 `~/.agents/agents/measure-*.md` files, plus `missing` for `~/.agents/agents/measure-agent-result-block.md`.
  - Merge: `git merge --ff-only measure/install_drift_20261220` moved main 961e2ba..c9aed98 with no merge commit; `git push origin main` succeeded (961e2ba..c9aed98).
  - Backups: 29 files copied with `cp -p` to the same path plus `.bak-20261222-drift` (14 `~/.config/opencode/agents` role prompts, 13 `~/.agents/agents` files, `~/.claude/skills/build-graph/SKILL.md`, `~/.agents/skills/build-graph/SKILL.md`). None were missing.
  - Install from main: `bin/install-measure-skill` then `bin/install-measure-skill --adopt-matching`. First run: `written=15 removed=0 kept=2` (exit 2, the two kept files are the out-of-scope local edits); 15 `adopted` lines for the folded files, 2 `warn: local-edit` lines for the out-of-scope files. Second run: `written=0 removed=0 kept=2`.
  - Final `bin/install-measure-skill --check` (exit 1) lists only the two out-of-scope local-edit lines: `~/.agents/skills/measure-orchestrator/SKILL.md` and `~/.config/opencode/agents/measure-orchestrator.md`.
  - Backup compare: every `~/.config/opencode/agents` backup equals its installed file (cmp SAME, 14 of 14). The fold made the source equal to the live copy.
  - Hash table (sha256, before to after install): `~/.claude/skills/build-graph/SKILL.md` 7b485542...59280 to 1058af44...1e376; `~/.agents/agents/measure-adversarial-testing.md` 8d97de30...6a47 to ba6df3b9...655e; `measure-closeout.md` b540a07c...07f7 to 777a7e5d...1c36; `measure-final-acceptance.md` 45e82dbb...e172 to 8b006294...669c; `measure-jr-green.md` ada6f280...dbce to 35d1287e...e7a; `measure-mid-red.md` 39e721c6...7cad to 54d06a82...980a; `measure-orchestrator-audit.md` bf271231...77d9 to 2dab7382...f6c1; `measure-phase-acceptance.md` dacddff7...52f1 to cfba61cb...f6d; `measure-review-a-correctness.md` 74f40b94...d773 to acd825a8...925; `measure-review-b-security.md` 79656a1b...5b8 to a62b85c2...6f39; `measure-review-c-ux-api.md` 260a9cd2...31c4 to 29e06c26...efe; `measure-spec-review.md` b1a8759d...3663 to adc13bde...951; `measure-strategy.md` ec8b4b6a...dcb5 to a7cda041...f8c; `measure-ux-browser-review.md` 75c35eed...d7a4 to ebae7a9d...606. `measure-agent-result-block.md` was installed new in `~/.agents/agents` (hash after: 7eafb51d2954fc34cf5b6f4aef79617ecf2db7259f6deeda0091421095500ab8); `measure-orchestrator.md` (out of scope) kept hash 09e75638...8318.
  - Tests on main c9aed98 via heavy-run.sh: `bash tests/dsh/run.sh` exit 0 (summary: 18 passed, 0 failed). `bash tests/spec_review_gate/run.sh` exit 0 (28 suites, PASS=28, FAIL=0).

### Follow-up

- tests/readme/test-readme-heavy-run.sh fails on main 961e2ba (check readme-nothing-else-moves pins the plugin README text before the trial side b paragraph). Found 2026-12-22; not caused by this card.

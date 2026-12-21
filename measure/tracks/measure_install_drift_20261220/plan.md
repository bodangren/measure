# Plan: Fold the 15 drifted installed Measure files into source

Status: planned, created 2026-12-20. Light card: no spec, no review, no gates.

Source: decision D1 of `measure_trial_side_b_20261220` (test-strategy.md section 7, option C). In the real HOME, `bin/install-measure-skill --check` lists 17 local-edit lines. Two belong to the track `measure_trial_side_b_20261220`. The other 15 are 13 role prompts in `~/.config/opencode/agents` and two SKILL.md files.

## Phase 1

- [~] Task 1.1: Fold or adopt each of the 15 local-edit files that `bin/install-measure-skill --check` lists. Fold an installed edit into the repo source, or adopt the repo source over it. Record the choice for each file. These are live shared files: follow the AGENTS.md section 7 three-step go-live (shadow log, one repo, then all) and make a dated backup of each installed file first. Done when `bin/install-measure-skill --check` lists none of the 15 files.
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

- [ ] Task 1.2: Install with dated backups `.bak-YYYYMMDD-drift` of each installed file, three-step go-live (shadow, one repo, all) per AGENTS.md section 7. Done when `bin/install-measure-skill --check` lists none of the folded files.

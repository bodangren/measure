# Plan: Follow-ups of the machine checks, fifth card

Status: done, planned 2026-12-24, closed 2026-12-24.

- Paths: plugins, mods/measure-guard, bin/install-measure-skill, tests, README.md

Source: split of `measure_machine_checks_followups2_20261224` (PM item, 2026-12-24), two guard faults, and one run-cost fault. The criteria and the closed items are in [spec.md](./spec.md).

## Phase 1: Follow-ups [phase_base_sha: 9550552]

- [x] Task 1.1: A merge of main asks for the reviews again. Closed with no code: spec review run 17013, finding F1, at bfe39c1
  - Evidence: of 11 merges of main into a card branch, 5 bring no path outside `measure/` and 6 bring a card file. No measured merge gets a saved run. Result file: `measure/runs/measure_machine_checks_followups5_20261224/spec-review-bfe39c1.json`.
- [x] Task 1.2: The guard does not refuse a safe shell command after a merge, in the three adapters (spec C2.1 to C2.3). Start at `shellWritePaths` in `plugins/opencode-measure-guard/src/core/guards.ts`. (7df72e9)
  - Green (2026-12-24, 7df72e9): `shellProven` in the shared `guards.ts` removes a refusal only after it proves each write. `main` merged at c40c995.
  - After the merge, run one file at a time: 24 OpenCode test files and 30 DSH test files pass, `claude plugin test mods/measure-guard` gives 201 pass and 0 fail, and both parity scripts print `parity: ok`.
  - 144 built commands ran in real bash in a temporary project: 0 commands pass the guard, change `src/`, and were refused before.
  - Stricter than the spec, so the refusal stays: a shell, `eval`, `source`, or `.` in the command turns R2 to R4 off too. A command substitution anywhere turns all rules off. A `cp`, `mv`, `install`, `ln`, `tee`, or `sed` under a `cd` passes only as the program of its statement. A link into the project, and `ln` in the same command, keep the refusal.
  - Added tests: `tests/shell-proof.test.*` in the three adapters. `mods/measure-guard/tests/world.ts` now answers `$.env.get`, `sh -c cd`, and `realpath`.
  - Red (2026-12-24, 1eafe22): added `plugins/opencode-measure-guard/tests/shell-write.test.ts`, `mods/measure-guard/tests/shell-write.test.ts`, `plugins/dsh-measure-guard/tests/shell-write.test.js`.
  - `cd plugins/opencode-measure-guard && bun test tests/shell-write.test.ts` -> 5 pass, 5 fail (C2.1 quoted commit/merge, heredoc/comment, cd outside, assignment outside, tilde home cache fail as intended; C2.2/F8/F9/F10 and installer --check pass).
  - `node --test plugins/dsh-measure-guard/tests/shell-write.test.js` -> 7 pass, 5 fail (same 5 C2.1 cases fail as intended; keep-refused pass).
  - `claude plugin test mods/measure-guard` -> 197 pass, 1 fail (shell-write C2.1 fails as intended; keep-refused pass; other mod tests pass).
  - `bash plugins/opencode-measure-guard/scripts/check-parity.sh` -> parity: ok. `bash plugins/dsh-measure-guard/scripts/check-parity.sh` -> parity: ok.
- [x] Task 1.3: The hourly job installs `origin/main` when that ref exists (spec C3.1 to C3.4). (4c3ce6d)
  - Green (2026-12-24, 4c3ce6d): `--cron install` writes `--ref origin/main` when `refs/remotes/origin/main` exists. `README.md` states the ref. `main` merged at a834bc7.
  - After the merge, `bash tests/install/test-cron-ref.sh` gives 6 pass and 0 fail. `tests/dsh/test-skill-install.sh` and `test-skill-adopt.sh` pass. The guard shell-write and shell-proof files pass, and both parity scripts print `parity: ok`.
  - Test fault: the no-fetch guardrail searches the call log for the word `fetch`, and its folder name is `repo-guard-fetch`. So a `git -C <folder>` call fails it with no fetch. The installer runs this one check from inside the folder. The test is unchanged.
  - Closeout (2026-12-24, main 59f0f2e): the live state is recorded as 2026-12-24 +07: guard copy for OpenCode 22:33:57, read by the running server; cron line 22:34:06 now with --ref origin/main. Final acceptance passed at 59f0f2e (run 17132; measure/runs/measure_machine_checks_followups5_20261224/final-acceptance-59f0f2e.json). CI run 51615707927 is green and counts for the full suites. The open cron step is closed.
  - Red (2026-12-24, role_base_sha 3088e2db): added `tests/install/test-cron-ref.sh` (C3.1-C3.4) with stubbed crontab on PATH; HOME and install targets under a temp dir (safety check before first run); no real crontab, home folder, or installed file touched.
  - `bash tests/install/test-cron-ref.sh` -> exit 1, 6 checks (PASS=4, FAIL=2). Intended fails: C3.1 no new cron line written because current code kept old line as already-installed (missing --ref origin/main when origin/main ref exists); C3.4 README cron/hourly text does not mention origin/main. Passes: C3.2 line stays as now without origin/main ref, C3.3 manual run with no --ref installs from main (stamp ref main), guardrail --cron install ignores caller --ref, guardrail cron install does not run git fetch.

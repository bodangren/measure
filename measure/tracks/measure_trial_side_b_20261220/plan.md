# Plan: Trial routes run as duel side b

Status: in progress, created 2026-12-20 (PM assignment).

Lane: standard Measure lane. The orchestrator decides at pickup if Review B applies. The change touches a guard, so a security-minded review of the fail-closed rule is likely.

Branch rule (spec review F1). The hourly cron `17 * * * * bin/install-measure-skill` installs from main, so a Green commit on main goes live for all projects before review. All work from Red on runs on branch `measure/trial_side_b_20261220` in the worktree `/home/daniebo/Desktop/measure-wt-trial-side-b-track` (AGENTS.md section 7: edit a shared tool in a worktree). Main moves to the branch only after final acceptance and closeout, by a fast-forward at the install step (Task 1.5).

## Phase 1: Trial side b

- [x] Task 1.1: Create the track. — 557cd8c
- [x] Task 1.2: Red: failing tests for FR-1 and for FR-5 (`bin/install-targets.tsv` installs `coder-orchestrator.md`). Red commits the PM test file `plugins/opencode-measure-guard/tests/trial-side-b.test.ts` from `ddf2e7a` as its base and may add cases. The tests must fail on the base (spec review F3). — 0e2cdfd
  - Evidence: the Red command `rc=0; (cd plugins/opencode-measure-guard && bun test tests/trial-side-b.test.ts tests/trial-side-b-hook.test.ts) || rc=1; bash tests/dsh/test-trial-side-b-install.sh || rc=1; bash tests/dsh/test-trial-side-b-prompts.sh || rc=1; exit $rc` exits 1 at `0e2cdfd`. The plugin run fails on the allow cases of the hook file with the refusal text `not an approved route` and reports the link error of the PM file. The installer script fails on the missing `agents/coder-orchestrator.md`, the missing install, and the row pattern. The prompts script fails on each missing sentinel.
  - Files: `plugins/opencode-measure-guard/tests/trial-side-b.test.ts` (from `ddf2e7a`), `plugins/opencode-measure-guard/tests/trial-side-b-hook.test.ts`, `tests/dsh/test-trial-side-b-install.sh`, `tests/dsh/test-trial-side-b-prompts.sh`.
  - Base result of the pre-existing suites is unchanged: the plugin suite passes at `c29234a`, `check-parity.sh` prints `parity: ok`, and `plugins/opencode-measure-guard/tests/install.sh` prints `[PASS]`.
- [x] Task 1.3: Green: guard implementation in both copies (FR-1, FR-2). — 204988b
  - Evidence: checkpoint G1 `(cd plugins/opencode-measure-guard && bun test) && bash plugins/opencode-measure-guard/scripts/check-parity.sh` exits 0 at `204988b`; `bun test` has no failure, the new files included; `check-parity.sh` prints `parity: ok`. Source: the three guard files of `ddf2e7a`, taken as they are.
  - Remediation round 2 (`89b13c9`, review round 1 of `c609847`): the DSH copy `plugins/dsh-measure-guard/src/core/guards.ts` now follows the mod copy (A-F1). Both parity checks print `parity: ok`: `bash plugins/opencode-measure-guard/scripts/check-parity.sh` and `bash plugins/dsh-measure-guard/scripts/check-parity.sh`. `node --test plugins/dsh-measure-guard/tests/*.test.js` has no failure. The marker is one whole trimmed line, exactly once (B-F1). The allow note is role aware (B-F4). The refusal adds the trial side b sentence (C-F3). New tests: `plugins/opencode-measure-guard/tests/trial-side-b-remediation.test.ts` and `tests/dsh/test-trial-side-b-prompt-fixes.sh`; they failed on `c609847` first. B-F2 (bind the allow to the duel caller) is not done: it makes 8 committed Red cases fail, because their fixtures have no `caller` column. It needs a Mid Red retry.
- [x] Task 1.4: Green: prompts and install targets (FR-3, FR-4, FR-5). — 31a6451
  - Evidence: `RED_TEST_COMMAND` exits 0 at `31a6451`. `GREEN_TEST_COMMAND` exits 0 at `31a6451`. `agents/measure-orchestrator.md` and `agents/coder-orchestrator.md` are byte equal to `2ecf71921` of the advantage-pr prompts branch. The agents row for `~/.config/opencode/agents` has the pattern `@(measure-*|coder-orchestrator).md`. The three P6 doc checks pass through `README.md`, `measure/tech-stack.md`, and `plugins/opencode-measure-guard/README.md`. The `--check exits 0` wording of FR-5 is unchanged (decision D1 stays with the orchestrator).
  - Remediation round 2 (`89b13c9`): the prompts name the literal line `Duel: d-<id> side b` beside `marker_b` (C-F1), say "an open or offered duel" (C-F2), and say the guard rule covers `measure-*` spawns only (C-F4). `GREEN_TEST_COMMAND` with both parity checks and the DSH package test exits 0 at `89b13c9`; `RED_TEST_COMMAND` exits 0.
- [b] Task 1.5: Install with dated backups after final acceptance (FR-6). The install sequence is (spec review F2): — deferred:orchestrator (after final acceptance)
  1. Make a dated backup `<file>.bak-20261220-trial-b` of each installed file that changes: the plugin files under `~/.config/opencode/plugins/opencode-measure-guard/`, `~/.config/opencode/agents/measure-orchestrator.md` and `coder-orchestrator.md`, and the same two prompts under `~/.agents/agents/` when present.
  2. Fast-forward main to the accepted branch.
  3. Copy the repo source over each installed prompt that the installer keeps as a stamped local edit or as unstamped (`measure-orchestrator.md`, `coder-orchestrator.md`).
  4. Run `bin/install-measure-skill`.
  5. Run `bin/install-measure-skill --check` after the install. It names none of this track's files (`agents/measure-orchestrator.md`, `agents/coder-orchestrator.md`, the guard plugin files). The 15 other drifted files go to the follow-up card `measure_install_drift_20261220`.
- [b] Task 1.6: Smoke on an open trial duel (FR-7). — deferred:orchestrator (after final acceptance)
- [b] Task 1.7: Clean up the worktree and the branch; PM handoff for advantage-pr (FR-8). — deferred:orchestrator (after final acceptance)
- [b] Task 1.8: Closeout and push. — deferred:orchestrator (after final acceptance)

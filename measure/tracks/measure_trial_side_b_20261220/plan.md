# Plan: Trial routes run as duel side b

Status: in progress, created 2026-12-20 (PM assignment).

Lane: standard Measure lane. The orchestrator decides at pickup if Review B applies. The change touches a guard, so a security-minded review of the fail-closed rule is likely.

Branch rule (spec review F1). The hourly cron `17 * * * * bin/install-measure-skill` installs from main, so a Green commit on main goes live for all projects before review. All work from Red on runs on branch `measure/trial_side_b_20261220` in the worktree `/home/daniebo/Desktop/measure-wt-trial-side-b-track` (AGENTS.md section 7: edit a shared tool in a worktree). Main moves to the branch only after final acceptance and closeout, by a fast-forward at the install step (Task 1.5).

## Phase 1: Trial side b

- Late finding ADV-1: one-fix-round (guard approval is the delivered behaviour; a BOM-edged marker gets a trial approval that the duel tool never binds)
- Late finding ADV-2: one-fix-round (unsure: a whitespace caller and session give a trial approval; careful call)
- Late finding ADV-3: one-fix-round (unsure: conflicting rows for one id give a trial approval from the first row; careful call)
- Late finding ADV-2r: one-fix-round (third round by escalation: a defect in the lines that 87d0202 changed; input class found one form at a time; fix as a class)

- [x] Task 1.1: Create the track. — 557cd8c
- [x] Task 1.2: Red: failing tests for FR-1 and for FR-5 (`bin/install-targets.tsv` installs `coder-orchestrator.md`). Red commits the PM test file `plugins/opencode-measure-guard/tests/trial-side-b.test.ts` from `ddf2e7a` as its base and may add cases. The tests must fail on the base (spec review F3). — 0e2cdfd
  - Evidence: the Red command `rc=0; (cd plugins/opencode-measure-guard && bun test tests/trial-side-b.test.ts tests/trial-side-b-hook.test.ts) || rc=1; bash tests/dsh/test-trial-side-b-install.sh || rc=1; bash tests/dsh/test-trial-side-b-prompts.sh || rc=1; exit $rc` exits 1 at `0e2cdfd`. The plugin run fails on the allow cases of the hook file with the refusal text `not an approved route` and reports the link error of the PM file. The installer script fails on the missing `agents/coder-orchestrator.md`, the missing install, and the row pattern. The prompts script fails on each missing sentinel.
  - Files: `plugins/opencode-measure-guard/tests/trial-side-b.test.ts` (from `ddf2e7a`), `plugins/opencode-measure-guard/tests/trial-side-b-hook.test.ts`, `tests/dsh/test-trial-side-b-install.sh`, `tests/dsh/test-trial-side-b-prompts.sh`.
  - Base result of the pre-existing suites is unchanged: the plugin suite passes at `c29234a`, `check-parity.sh` prints `parity: ok`, and `plugins/opencode-measure-guard/tests/install.sh` prints `[PASS]`.
  - Remediation round 2 Mid Red retry (`b5959de`): the duel fixtures of `plugins/opencode-measure-guard/tests/trial-side-b.test.ts` and `plugins/opencode-measure-guard/tests/trial-side-b-hook.test.ts` now hold the `caller` column with the spawn session `ses_1`, so the committed allow cases stay valid. New caller-binding cases refuse a spawn from another session, a null caller, and an empty caller, and allow the same caller as control. The Red command `cd plugins/opencode-measure-guard && bun test tests/trial-side-b.test.ts tests/trial-side-b-hook.test.ts tests/trial-side-b-remediation.test.ts` exits 1 at `b5959de`; only the new caller deny cases fail (review-b `c609847` B-F2).
- [x] Task 1.3: Green: guard implementation in both copies (FR-1, FR-2). — 204988b
  - Adversarial evidence (`5dc1e84`): `bun test tests/trial-side-b-adversarial.test.ts` passes in the OpenCode plugin. The additional probes in `measure/runs/measure_trial_side_b_20261220/adversarial-9ad9c18.log` fail. The guard grants trial approval for invalid evidence.
  - Late finding ADV-1: one-fix-round (The guard approves a marker with an edge BOM that the duel tool does not bind. This confirms review-b B-F5.)
  - Late finding ADV-2: one-fix-round (The guard approves a blank session when the stored caller and event contain the same space.)
  - Late finding ADV-3: one-fix-round (The reader approves an open row despite a conflicting void row for the same ID in a malformed table.)
  - Evidence: checkpoint G1 `(cd plugins/opencode-measure-guard && bun test) && bash plugins/opencode-measure-guard/scripts/check-parity.sh` exits 0 at `204988b`; `bun test` has no failure, the new files included; `check-parity.sh` prints `parity: ok`. Source: the three guard files of `ddf2e7a`, taken as they are.
  - Remediation round 2 (`89b13c9`, review round 1 of `c609847`): the DSH copy `plugins/dsh-measure-guard/src/core/guards.ts` now follows the mod copy (A-F1). Both parity checks print `parity: ok`: `bash plugins/opencode-measure-guard/scripts/check-parity.sh` and `bash plugins/dsh-measure-guard/scripts/check-parity.sh`. `node --test plugins/dsh-measure-guard/tests/*.test.js` has no failure. The marker is one whole trimmed line, exactly once (B-F1). The allow note is role aware (B-F4). The refusal adds the trial side b sentence (C-F3). New tests: `plugins/opencode-measure-guard/tests/trial-side-b-remediation.test.ts` and `tests/dsh/test-trial-side-b-prompt-fixes.sh`; they failed on `c609847` first. B-F2 (bind the allow to the duel caller) was open here because the Red fixtures had no `caller` column; the Mid Red retry `b5959de` and round 3 closed it.
  - Remediation round 3 (`a94e11c`): B-F2 closed. The duel reader in `plugins/opencode-measure-guard/src/guard.ts` selects `caller` and gives no duel row unless `caller` equals the session id of the spawn; a null or empty caller is refused. The reader stays read only. The pure `trialSideB` and the three guard copies are unchanged, so both parity checks still print `parity: ok`. `RED_TEST_COMMAND` (three trial files) and `GREEN_TEST_COMMAND` with both parity checks and the DSH package test exit 0 at `a94e11c`.
  - Late finding round (`812b27f` tests, `87d0202` fix): ADV-1 closed (the marker line is trimmed like Python `str.strip`, so a BOM at an edge is refused; the brief of a spawn is kept untrimmed), ADV-2 closed (a blank caller or a blank session is refused), ADV-3 closed (the reader needs exactly one row for the duel id). The four new cases of `trial-side-b-adversarial.test.ts` failed at `890b5f7` and pass at `87d0202`. `RED_TEST_COMMAND` with the four trial files and `GREEN_TEST_COMMAND` exit 0 at `87d0202`. The three guard copies are in parity.
- [x] Task 1.4: Green: prompts and install targets (FR-3, FR-4, FR-5). — 31a6451
  - Evidence: `RED_TEST_COMMAND` exits 0 at `31a6451`. `GREEN_TEST_COMMAND` exits 0 at `31a6451`. Both prompts equal advantage-pr 2ecf71921 plus the review C fixes of 89b13c9 (the literal marker line, open or offered, the measure-* scope); the advantage-pr factory copy does not hold these lines. The agents row for `~/.config/opencode/agents` has the pattern `@(measure-*|coder-orchestrator).md`. The three P6 doc checks pass through `README.md`, `measure/tech-stack.md`, and `plugins/opencode-measure-guard/README.md`. The `--check exits 0` wording of FR-5 is unchanged (decision D1 stays with the orchestrator).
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
  - Deferred nonblocking review items for the follow-up list:
    - review-b B-F3: the same caller can repeat side b on an open duel (read-only guard).
    - review-b B-F5: U+FEFF is trimmed by JS and kept by duellib.
    - review-c F5: the refusal names no caller condition.
    - review-c F6: the prompts leave "the duel caller" undefined.
    - review-c F7: the plugin README headline says "an open duel".
    - Orchestrator note: `measure_exclusions.py` printed no base commit before the first phase result and an empty EXCLUDE line after Green (Green ran on claude).

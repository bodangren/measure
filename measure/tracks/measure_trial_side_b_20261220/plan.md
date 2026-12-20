# Plan: Trial routes run as duel side b

Status: in progress, created 2026-12-20 (PM assignment).

Lane: standard Measure lane. The orchestrator decides at pickup if Review B applies. The change touches a guard, so a security-minded review of the fail-closed rule is likely.

Branch rule (spec review F1). The hourly cron `17 * * * * bin/install-measure-skill` installs from main, so a Green commit on main goes live for all projects before review. All work from Red on runs on branch `measure/trial_side_b_20261220` in the worktree `/home/daniebo/Desktop/measure-wt-trial-side-b-track` (AGENTS.md section 7: edit a shared tool in a worktree). Main moves to the branch only after final acceptance and closeout, by a fast-forward at the install step (Task 1.5).

## Phase 1: Trial side b

- [x] Task 1.1: Create the track. — 557cd8c
- [~] Task 1.2: Red: failing tests for FR-1 and for FR-5 (`bin/install-targets.tsv` installs `coder-orchestrator.md`). Red commits the PM test file `plugins/opencode-measure-guard/tests/trial-side-b.test.ts` from `ddf2e7a` as its base and may add cases. The tests must fail on the base (spec review F3).
- [ ] Task 1.3: Green: guard implementation in both copies (FR-1, FR-2).
- [ ] Task 1.4: Green: prompts and install targets (FR-3, FR-4, FR-5).
- [ ] Task 1.5: Install with dated backups after final acceptance (FR-6). The install sequence is (spec review F2):
  1. Make a dated backup `<file>.bak-20261220-trial-b` of each installed file that changes: the plugin files under `~/.config/opencode/plugins/opencode-measure-guard/`, `~/.config/opencode/agents/measure-orchestrator.md` and `coder-orchestrator.md`, and the same two prompts under `~/.agents/agents/` when present.
  2. Fast-forward main to the accepted branch.
  3. Copy the repo source over each installed prompt that the installer keeps as a stamped local edit or as unstamped (`measure-orchestrator.md`, `coder-orchestrator.md`).
  4. Run `bin/install-measure-skill`.
  5. Run `bin/install-measure-skill --check`. It must exit 0.
- [ ] Task 1.6: Smoke on an open trial duel (FR-7).
- [ ] Task 1.7: Clean up the worktree and the branch; PM handoff for advantage-pr (FR-8).
- [ ] Task 1.8: Closeout and push.

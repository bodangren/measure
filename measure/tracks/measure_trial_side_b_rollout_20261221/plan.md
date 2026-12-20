# Plan: Roll out trial side b: backups, install, smoke, cleanup

Status: planned, created 2026-12-21. Light card: no spec, no review, no gates.

Source: phase acceptance of `measure_trial_side_b_20261220` at `d9ee8f8` (F4). It carries FR-6, FR-7, and FR-8 of that track. It starts only after the track closeout on its branch `measure/trial_side_b_20261220`. The hourly cron `17 * * * * bin/install-measure-skill` installs from main, so the dated backups come before main moves. These are live shared files: AGENTS.md section 7 applies.

## Phase 1

- [ ] Task 1.1: Make a dated backup `<file>.bak-20261221-trial-b` of every installed file that `bin/install-measure-skill --check` names for the track `measure_trial_side_b_20261220`: the plugin files under `~/.config/opencode/plugins/opencode-measure-guard/`, `~/.config/opencode/agents/measure-orchestrator.md` and `coder-orchestrator.md`, and `~/.agents/agents/measure-orchestrator.md`. Done when each backup exists and equals its installed file.
- [ ] Task 1.2: Fast-forward main to the closed branch `measure/trial_side_b_20261220` and run a plain `git push origin main`. Run `git status` first (AGENTS.md section 7). Done when main and origin/main equal the branch HEAD.
- [ ] Task 1.3: Copy the repo prompts over the installed prompts that the installer keeps (installer targets only; leave `~/.agents/agents/coder-orchestrator.md` alone, it has hard links). Run `bin/install-measure-skill`. Then run `bin/install-measure-skill --check`. Done when it names none of this track's files (`agents/measure-orchestrator.md`, `agents/coder-orchestrator.md`, the guard plugin files). The 15 other drifted files stay with the card `measure_install_drift_20261220`.
- [ ] Task 1.4: Smoke on the next open trial duel (FR-7). Done when an open trial review duel side b spawns, the guard allows it, and the guard note names the duel. The duel `d-13072` is decided (void), so it does not count.
- [ ] Task 1.5: Remove the worktrees `~/Desktop/measure-wt-trial-b` and `~/Desktop/measure-wt-trial-side-b-track`. Delete the merged branches `pm/trial-side-b` and `measure/trial_side_b_20261220`. Send the PM handoff for the advantage-pr branch, worktree, and factory/live copies of the prompts and the guard plugin (FR-8). Done when the worktrees and branches are gone and the handoff is sent.

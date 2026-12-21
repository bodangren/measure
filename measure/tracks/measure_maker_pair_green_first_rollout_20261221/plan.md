# Plan: Roll out the green-first maker pair: backups, install, first live use, cleanup

Status: planned, created 2026-12-21. Light card: no spec, no review, no gates.

Source: spec review of `measure_maker_pair_green_first_20261221` (F3). It starts only after the track closeout on its branch `measure/maker_pair_green_first_20261221`. The hourly cron `17 * * * * bin/install-measure-skill` installs from main, so the dated backups come before main moves. These are live shared files: AGENTS.md section 7 applies.

## Phase 1

- [~] Task 1.1: Make a dated backup `.bak-20261221-green-first` of every installed file that the installer names for this track. Build the list with `bin/install-measure-skill --ref measure/maker_pair_green_first_20261221 --check`, run before main moves. Done when each backup exists and its sha256 equals the sha256 of its installed source.
- [ ] Task 1.2: Fast-forward main to the closed branch `measure/maker_pair_green_first_20261221` and run a plain `git push origin main`. Run `git status` first. Avoid minute 14 to 21. Done when main and origin/main equal the branch HEAD.
- [ ] Task 1.3: Copy the repo prompts over the installed prompts that the installer keeps. Run `bin/install-measure-skill`. Then run `bin/install-measure-skill --check`. Done when it names none of this track's files.
- [ ] Task 1.4: First live use (F8). Done when the record holds the Red pick line and the Green pick line, and both families: the next Red pick of any track in this repo carries `--not-family` with the route of a Green dry run made before it, and the next Green spawn's family differs from the shipped Red family. Record both pick lines and the families. Track done-when (PM, 2026-12-21 15:45): a live Green run picks a Claude route first, and the Red pick of the same pair excludes the Claude family. The evidence is the ledger run ids of the Green dry run, the Red pick, and the real Green pick.
- [ ] Task 1.5: Remove the worktree `~/Desktop/measure-wt-maker-pair` and the branch `measure/maker_pair_green_first_20261221`. Done when the worktree and branch are gone.

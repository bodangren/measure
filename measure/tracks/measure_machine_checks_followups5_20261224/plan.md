# Plan: Follow-ups of the machine checks, fifth card

Status: in progress, planned 2026-12-24.

- Paths: skills/measure-orchestrator/scripts, plugins, mods/measure-guard, bin/install-measure-skill, tests, README.md

Source: split of `measure_machine_checks_followups2_20261224` (PM item, 2026-12-24), two guard faults, and one run-cost fault. The criteria and the closed items are in [spec.md](./spec.md).

## Phase 1: Follow-ups [phase_base_sha: 9550552]

- [~] Task 1.1: A merge of main does not ask for the reviews again when it changes no card file (spec C1.1 to C1.3). Change `card_changes` and `check_acceptance` in `measure_prereq.py`.
- [ ] Task 1.2: The guard reads a shell write path correctly, in the three adapters (spec C2.1 to C2.3). It covers the worktree fault and the refusals after a merge. Start at `shellWritePaths` in `plugins/opencode-measure-guard/src/core/guards.ts`.
- [ ] Task 1.3: The hourly job installs `origin/main` when that ref exists (spec C3.1 to C3.4).

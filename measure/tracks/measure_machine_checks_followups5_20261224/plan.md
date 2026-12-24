# Plan: Follow-ups of the machine checks, fifth card

Status: in progress, planned 2026-12-24.

- Paths: plugins, mods/measure-guard, bin/install-measure-skill, tests, README.md

Source: split of `measure_machine_checks_followups2_20261224` (PM item, 2026-12-24), two guard faults, and one run-cost fault. The criteria and the closed items are in [spec.md](./spec.md).

## Phase 1: Follow-ups [phase_base_sha: 9550552]

- [x] Task 1.1: A merge of main asks for the reviews again. Closed with no code: spec review run 17013, finding F1, at bfe39c1
  - Evidence: of 11 merges of main into a card branch, 5 bring no path outside `measure/` and 6 bring a card file. No measured merge gets a saved run. Result file: `measure/runs/measure_machine_checks_followups5_20261224/spec-review-bfe39c1.json`.
- [~] Task 1.2: The guard does not refuse a safe shell command after a merge, in the three adapters (spec C2.1 to C2.3). Start at `shellWritePaths` in `plugins/opencode-measure-guard/src/core/guards.ts`.
- [ ] Task 1.3: The hourly job installs `origin/main` when that ref exists (spec C3.1 to C3.4).

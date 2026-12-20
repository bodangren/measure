# Plan: Fold the 15 drifted installed Measure files into source

Status: planned, created 2026-12-20. Light card: no spec, no review, no gates.

Source: decision D1 of `measure_trial_side_b_20261220` (test-strategy.md section 7, option C). In the real HOME, `bin/install-measure-skill --check` lists 17 local-edit lines. Two belong to the track `measure_trial_side_b_20261220`. The other 15 are 13 role prompts in `~/.config/opencode/agents` and two SKILL.md files.

## Phase 1

- [ ] Task 1.1: Fold or adopt each of the 15 local-edit files that `bin/install-measure-skill --check` lists. Fold an installed edit into the repo source, or adopt the repo source over it. Record the choice for each file. These are live shared files: follow the AGENTS.md section 7 three-step go-live (shadow log, one repo, then all) and make a dated backup of each installed file first. Done when `bin/install-measure-skill --check` lists none of the 15 files.

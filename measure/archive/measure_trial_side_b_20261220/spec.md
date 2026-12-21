# Spec: Trial routes run as duel side b

Track: measure_trial_side_b_20261220. Type: chore. Lane: standard. Status: done, created 2026-12-20. Source: PM assignment, 2026-12-20.

Owner: the Measure session. Owner rule (Daniel and PM, 2026-12-20): the Measure session owns every change to the skill, measure-guard, and the Measure agent prompts `measure-orchestrator.md` and `coder-orchestrator.md`.

## Problem

Daniel, 2026-12-20: "Model should be tested as soon as possible in as high a rotation early on as possible so that they can be properly ranked."

No trial side has run. measure-guard refuses each spawn of a trial route with the reason "not an approved review-X route" (ledger runs 13050, 13052, and 13067). The orchestrator prompt runs maker duels for the coder role only (run 13032, green, refused). Daniel approved the install for all project sessions.

## Input

A PM coder built this work. It is not merged and not installed.

- Guard: branch `pm/trial-side-b`, commit `ddf2e7a` (parent `62633ca`), worktree `~/Desktop/measure-wt-trial-b`. Files: `plugins/opencode-measure-guard/src/core/guards.ts`, `plugins/opencode-measure-guard/src/guard.ts`, `mods/measure-guard/hooks/guards.ts` (parity source), and `plugins/opencode-measure-guard/tests/trial-side-b.test.ts`.
- Prompts: advantage-pr branch `pm/trial-side-b-prompts`, worktree `~/Desktop/advantage-pr-wt/trial-side-b-prompts`. Commit `e532056a0` syncs `factory/live/opencode/agents/{measure,coder}-orchestrator.md` to the installed copies (drift). Commit `2ecf71921` holds the trial side b edits.

## Functional Requirements

- **FR-1 (guard).** measure-guard allows a stage trial route that is NOT on the approved routes of the role for a measure-* spawn only as side b of an open duel. All of these conditions must hold:
  - The brief has the line `Duel: d-<id> side b`.
  - The table `duel` in `~/.local/state/ra-quota/duels/duels.sqlite` has that id with `b_route` equal to the spawn model, `b_class` equal to `trial`, `state` equal to `open` or `offered`, and `role` equal to the role of the agent.
  - In `~/.config/ra-quota/stages.json`, `routes[<model>].stage` is `trial`, and its `repos` is `all` or holds the duel repo.

  Any other case keeps the current decision (fail closed). The guard refuses such a trial route as side a, as a normal spawn, or as side b of another route or role.
  - A route on the approved routes of the role keeps ordinary approval without a side b marker. This holds also when the route is trial-stage, and also when `stages.json` is missing or malformed. The pick tool decides through `routes.json` `trialIsolation.exempt` (PM decision 2026-12-21 08:35: the routes file decides).
  - A brief with a side b marker on any trial-stage route is judged by the side b rule. A valid side b gets the trial note. An invalid side b is denied.
- **FR-2 (parity).** `mods/measure-guard/hooks/guards.ts` and the plugin copy agree. The existing parity check passes.
- **FR-3 (orchestrator prompt).** `agents/measure-orchestrator.md` runs maker duels for red, green, small, and record like `coder-orchestrator` step 4 a to f, with the agent of the role. A trial review duel side b is non-deciding. It runs every time. The orchestrator never drops it as "not approved". The stage record in `stages.json` holds the approval of a trial route (rule 4 exception).
- **FR-4 (coder prompt).** `agents/coder-orchestrator.md` step 4 c and the cost guardrails carry the same trial rule.
- **FR-5 (one source).** This repo is the only source of both prompts.
  - `agents/measure-orchestrator.md` folds in every PM edit of the installed `~/.config/opencode/agents/measure-orchestrator.md` that the repo lacks.
  - `agents/coder-orchestrator.md` is added.
  - `bin/install-targets.tsv` installs both prompts to `~/.config/opencode/agents` and keeps `~/.agents/agents` as now. The agents row for `~/.config/opencode/agents` uses the pattern `@(measure-*|coder-orchestrator).md`. The installer enables extglob and rejects a second line for one target.
  - `bin/install-measure-skill --check` after the install names none of this track's files (`agents/measure-orchestrator.md`, `agents/coder-orchestrator.md`, the guard plugin files). The 15 other drifted files go to the follow-up card `measure_install_drift_20261220`.
- **FR-6 (install).** Install from main for all targets. Make a dated backup `<file>.bak-20261220-trial-b` of every installed file that changes. (delivered by the card `measure_trial_side_b_rollout_20261221`)
- **FR-7 (smoke).** An open trial review duel side b spawns, and the guard allows it. The guard note names the duel. The duel `d-13072` (review-b, `openkodo/subq-savant-1.4#high`, run 13073) is already decided (void, 20:13), so the smoke uses the next open trial duel. (delivered by the card `measure_trial_side_b_rollout_20261221`)
- **FR-8 (clean up).** `pm/trial-side-b` is merged or replaced by the commits of this track. The worktree `~/Desktop/measure-wt-trial-b` is removed and its branch is deleted. The advantage-pr branch and worktree, and the factory/live copies of the prompts and of the guard plugin in that repo, go to the PM by handoff (other repo). (delivered by the card `measure_trial_side_b_rollout_20261221`)
- **FR-9 (prerequisite check).** The prerequisite check (`skills/measure-orchestrator/scripts/measure_prereq.py`) reads only deciding results. It ignores duel side b result files (`ROLE-duel-SHORTHEAD.json`), so a side b result never masks or replaces the side a result.

## Non-functional requirements

- Do not change ra-quota, duel, `stages.json`, or any file outside this repo, except the install targets.
- The Workbooks Thai filter stays as it is.
- The hourly cron `17 * * * * bin/install-measure-skill` installs from main. All work from Red on runs on branch `measure/trial_side_b_20261220` in the worktree `/home/daniebo/Desktop/measure-wt-trial-side-b-track`. The order is: final acceptance, closeout on the branch, then the card `measure_trial_side_b_rollout_20261221` (dated backups, fast-forward of main and plain push, install, smoke, cleanup). The cron installs from main, so the dated backups come before main moves.

## Out of scope

- The ra-quota pick logic.
- The duel tool.
- The Workbooks filter (run 13010).

## Done when

Each FR has a recorded result in `plan.md`. Final acceptance passes at one HEAD. The closeout archives the track on the branch. The rollout card owns the push.

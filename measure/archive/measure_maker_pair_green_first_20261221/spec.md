# Spec: Maker pair gives Claude to Green first

Track: measure_maker_pair_green_first_20261221. Type: chore. Lane: standard. Priority: P0. Status: planned, created 2026-12-21 05:45 ICT. Source: PM card, 2026-12-21.

Owner: the Measure session. Owner rule (Daniel and PM, 2026-12-20): the Measure session owns every change to the skill, measure-guard, and the Measure agent prompts `measure-orchestrator.md` and `coder-orchestrator.md`.

## Problem

PM data, 2026-12-21: 98 of 296 maker pick records in 24 h carried `--not-family claude`. Of those, 87 were green picks and 11 were red picks. Claude 7d is 67 % used against a pace of 80 %, with 17 points at risk by 2026-12-22 15:00.

Cause: Red picks `claude-agent/sonnet#high` first, so Green must exclude the claude family. The independence rule (Red and Green use different families) is correct and stays.

## PM decision

Pick the pair so that Claude goes to Green, the role that runs more (about 87 picks a day).

PM dry runs at 05:44 ICT on 2026-12-21:

- green gives `claude-agent/sonnet#high`.
- green `--not-family claude` gives `opencode-go/hy4-flash#high`.
- red gives `claude-agent/sonnet#high`.
- red `--not-family claude` gives `minimax-cn-coding-plan/DeepSeek-Flash#high`.

## Functional Requirements

- **FR-1 (green-first pair in the prompt).** `agents/measure-orchestrator.md` (rule 2 Independence and the "Duels are live" maker line) and `skills/measure-orchestrator/SKILL.md` (the bullet under `## Model Selection` that names `measure_exclusions.py`) tell the orchestrator to do this when it plans a Red/Green pair:
  - In rule 2 of `agents/measure-orchestrator.md`, before the Red pick, run one Green dry run: `ra-quota pick green --json --dry-run --tag "TRACK Pn" --task "FIRST 300 CHARACTERS OF THE PLANNED GREEN BRIEF"`.
  - Do not use `duel pick --dry-run` for the plan.
  - A dry run is a plan, not a pick. Its output never opens a duel, and the orchestrator never spawns a side for it, even when a duel value is shown.
  - Confirmed 2026-12-21 (read only): both `ra-quota pick` and `duel pick` accept `--dry-run`. The `duel pick` usage line shows `[--dry-run]`. The `ra-quota pick` usage line shows `[--dry-run]`.
  - Pick Red with `duel pick red --json --checked-by test --task ... --not-family THE_GREEN_DRY_RUN_ROUTE` in addition to any exclusion rule 2 needs. THE_GREEN_DRY_RUN_ROUTE is the route string of the Green dry run. The tool skips its whole family.
  - The duel tool passes `--not-family` to the second list and the trial list. A Red side b is therefore also outside the Green dry-run family.
  - After a two-sided Red duel, Green excludes the route of the shipped Red side only. Rule 2 never excludes a side whose work did not merge.
  - The "Duels are live" maker line refers to this rule in one clause.
- **FR-2 (Green pick at run time).** At Green time, the orchestrator runs the real checked pick `duel pick green --json --checked-by test --task ... --not-family THE_RED_ROUTE` and spawns only from that pick, with its `run_id` and `duel` object. When the real route differs from the dry run, the real pick decides. The `--not-family THE_RED_ROUTE` rule keeps the families different. Rule 2 is unchanged. Red still writes only tests and may accept.
- **FR-3 (prompt contract tests).** One test file: `tests/dsh/test-maker-pair-green-first.sh`, picked up by `tests/dsh/run.sh`. It checks, each as its own named check:
  - (a) rule 2 holds the `ra-quota pick green --json --dry-run` command and the dry-run sentence.
  - (b) in rule 2 the Green dry run comes before the Red pick line.
  - (c) the Red pick line has `--checked-by test` and `--not-family` with the Green dry-run route.
  - (d) the real Green pick keeps `--not-family THE_RED_ROUTE` (FR-2 unchanged).
  - (e) the "never a duel" sentence exists.
  - (f) `SKILL.md` names the dry-run step in the named section `## Model Selection`.
  - (g) the exclusion of the shipped Red side only after a Red duel.
  - Each check fails on the current prompt.
- **FR-4 (exclusions script unchanged).** `measure_exclusions.py` is unchanged. The planned Green family has no commits yet, so the prompt passes it by hand.

## Out of scope

- Changing ra-quota.
- Changing the duel tool.
- Changing the independence rule itself.

## Branch rule

Base commit: `920b6a6eb471f117c6b4bae2bef62c97abe5ba34` (the tip of `main` when this card rebased on 2026-12-21). The trial side b track is closed and installed. That track rewrote the same prompt lines, and this card rebases on main after its closeout.

All work runs on branch `measure/maker_pair_green_first_20261221` in the worktree `/home/daniebo/Desktop/measure-wt-maker-pair`. Main moves only after final acceptance and closeout. The rollout uses dated backups like the trial rollout card. The light card `measure_maker_pair_green_first_rollout_20261221` holds install and first live use.

This track's own Red and Green follow the new rule by hand: the orchestrator runs the Green dry run before the Red pick.

## Done when

Done-when (PM): after the rollout, the next Red pick of any track in this repo carries `--not-family` with the route of a Green dry run made before it, and the next Green spawn's family differs from the shipped Red family. Rollout Task 1.4 records both pick lines and the families.

- Track done-when (PM, 2026-12-21 15:45): a live Green run picks a Claude route first, and the Red pick of the same pair excludes the Claude family. The evidence is the ledger run ids of the Green dry run, the Red pick, and the real Green pick.

The PM aim is that Claude goes to Green. The PM measures this expected effect from ra-quota records (share of maker picks with `--not-family claude`). It is not a gate.

Each FR has a recorded result in `plan.md`. Final acceptance passes at one HEAD. Closeout archives the track.

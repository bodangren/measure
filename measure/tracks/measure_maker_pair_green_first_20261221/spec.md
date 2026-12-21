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

- **FR-1 (green-first pair in the prompt).** `agents/measure-orchestrator.md` (rule 2 Independence and the maker duel line that names `duel pick ROLE --json --checked-by test`) and `skills/measure-orchestrator/SKILL.md` tell the orchestrator to do this when it plans a Red/Green pair:
  - Before the Red pick, run the Green pick as a dry run. Use `ra-quota pick green --json --dry-run`, or `duel pick green --json --checked-by test --dry-run` if the duel tool accepts `--dry-run`. Confirm the duel tool and ra-quota behaviour in `/home/daniebo/Desktop/advantage-pr/scripts/jobs/duel` and ra-quota, read only.
  - Confirmed 2026-12-21 (read only): both `ra-quota pick` and `duel pick` accept `--dry-run`. The `duel pick` usage line shows `[--dry-run]`. The `ra-quota pick` usage line shows `[--dry-run]`.
  - Read the family of its route.
  - Pick Red with `--not-family THAT_GREEN_ROUTE` in addition to any exclusion rule 2 needs.
- **FR-2 (Green pick at run time).** At Green time, the real Green pick keeps `--not-family THE_RED_ROUTE`. Rule 2 is unchanged. Red still writes only tests and may accept.
- **FR-3 (prompt contract tests).** A new `tests/dsh/test-maker-pair-green-first.sh` (which `tests/dsh/run.sh` picks up), or the existing prompt test pattern, checks three things:
  - The Green dry run comes before the Red pick in the text.
  - Red gets the Green route as `--not-family`.
  - The dry run creates no run (the text names the `--dry-run` flag).
- **FR-4 (exclusions script unchanged).** `measure_exclusions.py` is unchanged. The planned Green family has no commits yet, so the prompt passes it by hand.

## Out of scope

- Changing ra-quota.
- Changing the duel tool.
- Changing the independence rule itself.

## Branch rule

Base commit: `920b6a6eb471f117c6b4bae2bef62c97abe5ba34` (the tip of `main` when this card rebased on 2026-12-21). The trial side b track is closed and installed. That track rewrote the same prompt lines, and this card rebases on main after its closeout.

All work runs on branch `measure/maker_pair_green_first_20261221` in the worktree `/home/daniebo/Desktop/measure-wt-maker-pair`. Main moves only after final acceptance and closeout. The rollout uses dated backups like the trial rollout card.

## Done when

Done-when (PM): after the rollout, the next Green spawn in a track uses `claude-agent/sonnet#high` and its Red excludes claude. The orchestrator reports the route and the Red `--not-family` line.

Each FR has a recorded result in `plan.md`. Final acceptance passes at one HEAD. Closeout archives the track.

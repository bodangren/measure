# Plan: Fewer model runs from the lane rules

Status: in progress, created 2026-12-24.

- Paths: skills/measure-orchestrator/scripts/measure_lanes.py, skills/measure-orchestrator/SKILL.md, agents/measure-orchestrator.md, agents/measure-mid-red.md, agents/measure-jr-green.md, tests/spec_review_gate/test_lanes.py, CHANGELOG.md

Source: the open items of `measure_lanes_followups_20261223`. Planning closed all three; see [spec.md](./spec.md). Task 1.1 is the lane rule that the run records support.

## Phase 1: Follow-ups [phase_base_sha: 415faf0]

- [~] Task 1.1: A strategy run only in lane full (spec R1 to R9).
  - Red: add the cases of the spec test criterion to `tests/spec_review_gate/test_lanes.py`.
  - Green: `report_lines` in `measure_lanes.py` prints the `STRATEGY:` line from the `lane` of the answer.
  - Green: change the role texts of spec R6 to R9, and add the `CHANGELOG.md` entry.
- [ ] Merge into main and go live.
- [ ] Final acceptance, then close.

## Overlap

- Branch `measure/final_review_followups_20261224` also changes `measure_lanes.py` and `test_lanes.py`. In `measure_lanes.py` it changes only `SIGNIN_RE`, not `report_lines`.
- Both branches add tests to `test_lanes.py`. The later merge keeps both sets.
- `measure_lanes_missed_matches_20261224` names the same two files.

## Closed at planning (2026-12-24, checked at `415faf0`)

The reasons and the numbers are in [spec.md](./spec.md), section "Closed without a code change".

- 98847e8 N2, a `.delete()` with no argument: saves no run.
- A `role` field of a text record: a narrow rule lets a permission check pass without its gates.
- 98847e8 N3, a phase gate reads later phases: saves almost no run, and an earlier range end can drop a fix from its gate.

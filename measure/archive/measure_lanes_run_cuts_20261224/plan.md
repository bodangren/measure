# Plan: Fewer model runs from the lane rules

Status: done, created 2026-12-24, closed 2026-12-24.

- Paths: measure/archive/measure_lanes_run_cuts_20261224

Source: the open items of `measure_lanes_followups_20261223`. No code, so no review: [spec.md](./spec.md) holds the result and its proof.

## Phase 1: Follow-ups [phase_base_sha: 415faf0]

- [x] Merge these records into main, then archive the card. 0f7abea
  - Evidence: merge commit 0f7abea merges branch 2d9ce60 into main. The card has no code work, so no acceptance run was made; the result lines in [spec.md](./spec.md) are the proof. Closeout run 16932.

## Closed without a code change (2026-12-24, checked at `415faf0`)

The reasons and the numbers are in [spec.md](./spec.md).

- 98847e8 N2, a `.delete()` with no argument: saves no run.
- A `role` field of a text record: a narrow rule lets a permission check pass without its gates.
- 98847e8 N3, a phase gate reads later phases: saves almost no run, and an earlier range end can drop a fix from its gate.
- Task 1.1, a strategy run only in lane full: a Red test depended on a line that only a strategy holds (`75ddb92`, `test_final_with_close_record`). No narrower rule keeps it.

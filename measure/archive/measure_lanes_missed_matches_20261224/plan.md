# Plan: Missed matches of the lane rules

Status: planned, created 2026-12-24.

- Paths: skills/measure-orchestrator/scripts/measure_lanes.py, tests/spec_review_gate/test_lanes.py, tests/readme/test-readme-heavy-run.sh, CHANGELOG.md

Source: the open items of `measure_lanes_followups_20261223`.

## Disposition (2026-12-24, main 2ffc3fd5)

All items were checked against main with probes and moved to `measure_lane_database_followups_20261224` or closed with reason:

- [x] `e1bc1f1 N3` (program under `measure/` that deletes files with `shutil.rmtree` reads standard) — closed, not worth a fix. Text match cannot distinguish call/comment/string; read-only previews would read full (Review A runs 16253, 16262). Detecting it would raise lanes.
- [x] `e1bc1f1 N4` (line over 5000 characters not read) — closed, not worth a fix. Reading long lines would make built/minified files read full; deliberate tradeoff.
- [x] `F7` (Stripe example `stripe.taxIds.create(input)` in a help string reads Full) — closed, not worth a fix. Real Stripe API shape; narrowing risks missed review (false negative). Over-detection only in code-shaped strings.
- [x] Access rule in a plain logic file — closed, not a code fix. Person raises lane; documented limit.
- [x] `.service` unit with no sign-in/migration word reads standard (rest of `e1bc1f1 N1`) — closed, not worth a fix. Unit content not read; niche rule risks higher lane.
- [x] `tests/readme/test-readme-heavy-run.sh` `readme-nothing-else-moves` fails on `main` since 89b13c9 — moved to `measure_lane_database_followups_20261224` as a small test-normalization fix (no lane fault, CI does not run it).

No open items remain in this card.

Closed 2026-12-25. No code change; items closed or moved to measure_lane_database_followups_20261224.

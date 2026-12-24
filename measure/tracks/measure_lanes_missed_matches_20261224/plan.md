# Plan: Missed matches of the lane rules

Status: planned, created 2026-12-24.

- Paths: skills/measure-orchestrator/scripts/measure_lanes.py, tests/spec_review_gate/test_lanes.py, tests/readme/test-readme-heavy-run.sh, CHANGELOG.md

Source: the open items of `measure_lanes_followups_20261223`.

## Phase 1: Follow-ups

- [ ] Code that the content rules do not read, or read wrong.
  - e1bc1f1 N3: a program under `measure/` that deletes files with `shutil.rmtree` reads standard. A text match cannot tell a call from a comment or a string. Review A (runs 16253 and 16262) showed read-only previews that read full.
  - e1bc1f1 N4: a line over 5000 characters is not read. A read of long lines makes each committed built file read full. A rule that tells source from built output is not small.
  - F7 (Review A, run 16616): a help file that only shows `stripe.taxIds.create(input)` in a string reads Full. The prefix rule also matches an example that calls nothing, so it adds reviews.
- [ ] Files that no path word or code shape marks.
  - An access rule in a plain logic file: a person raises the lane.
  - The rest of e1bc1f1 N1: a `.service` unit whose path holds no sign-in or migration word reads standard. The rules do not read unit content.
- [ ] `tests/readme/test-readme-heavy-run.sh` check `readme-nothing-else-moves` fails on `main` since 89b13c9. CI does not run this test. It is no lane fault: it was found in the lanes merge.

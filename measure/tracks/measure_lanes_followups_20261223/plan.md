# Plan: Follow-ups of the lanes

Status: in_progress, created 2026-12-23.

- Paths: skills/measure-orchestrator, tests, plugins/opencode-measure-guard/README.md

Source: PM order of 2026-12-23. Findings of review `review-a-e1bc1f1.json` (run 15473) and of `review-a-98847e8.json` that the fix round left open. None loses data, opens access, or breaks a user step.

## Phase 1: Follow-ups

- [ ] e1bc1f1 N1: a `.service` file reads as a record, so a unit that starts a sign-in program reads Standard (`measure_lanes.py`, `RECORD_FILE_RE`).
- [ ] e1bc1f1 N2: `stripe.taxIds` and other lowercase Stripe services read Standard. Match the service names by prefix (`STRIPE_NAMES`).
- [ ] e1bc1f1 N3: a program under `measure/` that deletes files with `shutil.rmtree` reads Standard. Add a file deletion shape to `DELETE_RE`.
- [ ] e1bc1f1 N4: the content rules do not read a line over 5000 characters, so a deletion on such a line in a source file reads Standard.
- [~] 98847e8 N2: a `.delete()` with no argument, such as `cache.delete()`, reads Full.
- [ ] 98847e8 N3: a phase gate still reads the files of later phases, because its range ends at HEAD.
- [ ] 98847e8 N4: one phase-acceptance result that names no phase satisfies every phase at final acceptance (`check_acceptance` in `measure_prereq.py`).
- [ ] Access rule in a plain logic file: no path word or code shape marks it, so a person raises the lane.
- [ ] Wrong Full: a `role` field of a text record reads as an access check. PM accepted this on 2026-12-23; narrow it only with no new missed permission check.
- [ ] Found in the lanes merge, not a lane fault: `tests/readme/test-readme-heavy-run.sh` check `readme-nothing-else-moves` fails on `main` since 89b13c9. CI does not run this test.

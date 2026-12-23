# Plan: Follow-ups of the lanes

Status: in_progress, created 2026-12-23.

- Paths: skills/measure-orchestrator/scripts/measure_lanes.py, skills/measure-orchestrator/scripts/measure_prereq.py, tests/spec_review_gate/test_lanes.py, tests/spec_review_gate/test_prereq.py, CHANGELOG.md

Source: PM order of 2026-12-23. Findings of review `review-a-e1bc1f1.json` (run 15473) and of `review-a-98847e8.json` that the fix round left open. None loses data, opens access, or breaks a user step.

## Phase 1: Follow-ups [phase_base_sha: 2140271]

Red tests: commit 66fa8fd. Lane rules: commit 88c5afa. Gate: commit 4ac9238.
Fix round after Review A (run 16227): red commit cb0e732, code commit d1980d5.
Fix after Review A round 2 (run 16253): red commit 144e377, code commit 745c4c7.
After Review A run 16262: red commit 94cabc8, code commit 594b926.

- [ ] 98847e8 N2: a `.delete()` with no argument, such as `cache.delete()`, reads Full: open.
  - Reason: a name does not show what an object holds. A stored row or document named `cache` read standard with the narrow rule.
  - The narrow rule is not in the code. The tests keep those cases as full.
- [ ] Wrong Full: a `role` field of a text record reads as an access check: open.
  - Reason: a variable that holds a signed-in person can have any name. A membership record in `line` read standard with the narrow rule.
  - The narrow rule is not in the code. The tests keep those cases as full.
- [ ] 98847e8 N3: a phase gate still reads the files of later phases: open.
  - Reason: no data says which phase a commit after the next phase base belongs to, and phases can run at the same time.
  - A range that ends at the next base drops a late fix of this phase. The plan records are written by hand and are not complete.
  - A fix needs a commit convention that names the phase. That is a larger change.

- [x] 98847e8 N4: with more than one phase, a phase acceptance that names no phase serves no phase. d1980d5
  - Evidence: commit 4ac9238 and four tests in `test_prereq.py`. A card with one phase keeps such a result.
  - Such a pass also moves no phase end, so it makes no named review stale. A failed one still moves it.

- [x] e1bc1f1 N1: a `.service` unit with a sign-in or migration word in its path reads full, also under `measure/`. d1980d5
  - Still open inside this item: a unit whose path holds no such word reads standard. The rules do not read unit content.
- [x] e1bc1f1 N2: Stripe service names match by prefix, and the missing services are in the list. 88c5afa
- [ ] e1bc1f1 N3: a program under `measure/` that deletes files with `shutil.rmtree` reads standard: open.
  - Reason: a text match cannot tell a call from a comment or a string. Review A (runs 16253 and 16262) showed read-only previews that read full.
  - The code holds no `rmtree` shape, so it behaves as the installed rules do. The tests keep the preview cases as standard.
- [ ] e1bc1f1 N4: the content rules do not read a line over 5000 characters: open.
  - Reason: a read of long lines makes each committed built file read full. A rule that tells source from built output is not small.
- [ ] Access rule in a plain logic file: open.
  - Reason: no path word or code shape marks it, so a person raises the lane.

- [ ] Found in the lanes merge, not a lane fault: `tests/readme/test-readme-heavy-run.sh` check `readme-nothing-else-moves` fails on `main` since 89b13c9. CI does not run this test.
  - Not in this order: it is no missed match and no gate gap.

- [~] Review the branch `measure/lanes_followups_20261224`, then merge and install.

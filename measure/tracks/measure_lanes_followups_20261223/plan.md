# Plan: Follow-ups of the lanes

Status: in_progress, created 2026-12-23.

- Paths: skills/measure-orchestrator/scripts/measure_lanes.py, skills/measure-orchestrator/scripts/measure_prereq.py, tests/spec_review_gate/test_lanes.py, tests/spec_review_gate/test_prereq.py, CHANGELOG.md

Source: PM order of 2026-12-23. Findings of review `review-a-e1bc1f1.json` (run 15473) and of `review-a-98847e8.json` that the fix round left open. None loses data, opens access, or breaks a user step.

## Phase 1: Follow-ups [phase_base_sha: 2140271]

Red tests: commit 66fa8fd. Lane rules: commit 88c5afa. Gate: commit 4ac9238.
Three tighter cases after a self check: red commit 2dc6ad1, code commit 0683c04.

- [x] 98847e8 N2: a `.delete()` with no argument on a cache is no deletion of data. 88c5afa
  - Evidence: the name says cache, and the file builds a cache or imports it from a `cache` module.
  - Still full: a name with no such proof, a row or a model named cache, a table named cache, `row.cache`, and each other delete in the file.
- [x] Wrong Full, speaker role: a `student`, `teacher`, or `parent` role on a `line`, `turn`, or `utterance` is no access check. 88c5afa
  - Evidence: the file must hold the list (`lines`, `turns`, `utterances`). Review B still reads the file.
  - Still full: `admin` and other staff roles, `user.role`, a bare `role`, a 403 answer, and `request.line.role`.
  - Known limit: the rule reads names in the file, not scopes. A second binding of the same name can read lower.
- [ ] Wrong Full, other text records (`message`, `entry`, `item`): open.
  - Reason: a socket message or a request body can carry the role of the sender. A narrow rule would miss that permission check.
- [ ] 98847e8 N3: a phase gate still reads the files of later phases: open.
  - Reason: no data says which phase a commit after the next phase base belongs to, and phases can run at the same time.
  - A range that ends at the next base drops a late fix of this phase. The plan records are written by hand and are not complete.
  - A fix needs a commit convention that names the phase. That is a larger change.

- [x] 98847e8 N4: with more than one phase, a phase acceptance that names no phase serves no phase. 4ac9238
  - Evidence: two tests in `test_prereq.py`. A card with one phase keeps such a result.

- [x] e1bc1f1 N1: a `.service` unit with a sign-in or migration word in its path reads full. 88c5afa
  - Still open inside this item: a unit whose path holds no such word reads standard. The rules do not read unit content.
- [x] e1bc1f1 N2: Stripe service names match by prefix, and the missing services are in the list. 88c5afa
- [x] e1bc1f1 N3: a program under `measure/` with a deletion word in its path, which calls `rmtree`, reads full. 88c5afa
  - Not in the general deletion pattern: each temporary folder cleanup would read full.
- [ ] e1bc1f1 N4: the content rules do not read a line over 5000 characters: open.
  - Reason: a read of long lines makes each committed built file read full. A rule that tells source from built output is not small.
- [ ] Access rule in a plain logic file: open.
  - Reason: no path word or code shape marks it, so a person raises the lane.

- [ ] Found in the lanes merge, not a lane fault: `tests/readme/test-readme-heavy-run.sh` check `readme-nothing-else-moves` fails on `main` since 89b13c9. CI does not run this test.
  - Not in this order: it is no missed match and no gate gap.

- [~] Review the branch `measure/lanes_followups_20261224`, then merge and install.

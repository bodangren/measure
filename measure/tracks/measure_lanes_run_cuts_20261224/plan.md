# Plan: Fewer model runs from the lane rules

Status: planned, created 2026-12-24.

- Paths: skills/measure-orchestrator/scripts/measure_lanes.py, skills/measure-orchestrator/scripts/measure_prereq.py, tests/spec_review_gate/test_lanes.py, tests/spec_review_gate/test_prereq.py, CHANGELOG.md

Source: the open items of `measure_lanes_followups_20261223`. Each one can give a card more model runs than its change asks.

## Phase 1: Follow-ups

- [ ] 98847e8 N2: a `.delete()` with no argument, such as `cache.delete()`, reads Full.
  - Reason it is open: a name does not show what an object holds. A stored row or document named `cache` read standard with the narrow rule.
  - The narrow rule is not in the code. The tests keep those cases as full.
- [ ] Wrong Full: a `role` field of a text record reads as an access check.
  - Reason it is open: a variable that holds a signed-in person can have any name. A membership record in `line` read standard with the narrow rule.
  - The narrow rule is not in the code. The tests keep those cases as full.
- [ ] 98847e8 N3: a phase gate reads the files of later phases.
  - Reason it is open: no data says which phase a commit after the next phase base belongs to, and phases can run at the same time.
  - A range that ends at the next base drops a late fix of this phase. The plan records are written by hand and are not complete.
  - A fix needs a commit convention that names the phase. That is a larger change.

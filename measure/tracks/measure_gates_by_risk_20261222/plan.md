# Plan: Gates by risk

Status: in_progress, created 2026-12-22. Light card: no spec, no review, no gates.

Source: PM order of 2026-12-22, item 1 of the gates-by-risk card. Three cards in other projects wait for it. Outcome: an accepting family is excluded by the product code it still owns at HEAD, not by every commit it touched.

## Phase 1

- [~] Task 1.1: Red tests in `tests/spec_review_gate/test_exclusions.py` for the line share. Cases: a replaced line removes the family; a partly replaced commit keeps it; a deleted file counts its base lines; a moved or reformatted line is neither added nor removed; an UNKNOWN commit with no line prints nothing; the family line shows the counts and the percent; a family under 10 % is allowed in a standard lane and excluded in a full lane; a review role stays strict. Done when the new cases fail on the old script.
- [ ] Task 1.2: Change `skills/measure-orchestrator/scripts/measure_exclusions.py` and one sentence of `skills/measure-orchestrator/SKILL.md`. Done when `bash tests/dsh/run.sh` and `bash tests/spec_review_gate/run.sh` exit 0 through heavy-run.
- [ ] Task 1.3: Report the old and new output for the three waiting cards, read-only: Book 1 (`--lane full`), Verbal Edit Inspector (`--lane standard`), Forge Riven (`--lane standard`).

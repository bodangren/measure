# Plan: Gates by risk

Status: in_progress, created 2026-12-22. Light card: no spec, no review, no gates.

Source: PM order of 2026-12-22, item 1 of the gates-by-risk card. Three cards in other projects wait for it. Outcome: an accepting family is excluded by the product code it still owns at HEAD, not by every commit it touched.

## Phase 1

- [x] Task 1.1: Red tests in `tests/spec_review_gate/test_exclusions.py` for the line share. Cases: a replaced line removes the family; a partly replaced commit keeps it; a deleted file counts its base lines; a moved or reformatted line is neither added nor removed; an UNKNOWN commit with no line prints nothing; the family line shows the counts and the percent; a family under 10 % is allowed in a standard lane and excluded in a full lane; a review role stays strict. Done when the new cases fail on the old script. — 15fde4d
  - Evidence: `python3 tests/spec_review_gate/test_exclusions.py` on the old script: `Ran 14 tests`, `FAILED (failures=10)`. The 4 old tests pass; every new case fails.
- [x] Task 1.2: Change `skills/measure-orchestrator/scripts/measure_exclusions.py` and one sentence of `skills/measure-orchestrator/SKILL.md`. Done when `bash tests/dsh/run.sh` and `bash tests/spec_review_gate/run.sh` exit 0 through heavy-run. — 2ec4dbe
  - Evidence: `test_exclusions.py`: `Ran 14 tests`, `OK`. `bash tests/spec_review_gate/run.sh`: exit 0, `28 suites (PASS=28, FAIL=0)`. `bash tests/dsh/run.sh`: exit 0, `summary: 20 passed, 0 failed`. Both through heavy-run. `test-maker-pair-green-first.sh` does not require `measure_exclusions.py` to be unchanged, so it keeps its text.
- [x] Task 1.3: Report the old and new output for the three waiting cards, read-only: Book 1 (`--lane full`), Verbal Edit Inspector (`--lane standard`), Forge Riven (`--lane standard`).
  - Evidence: old and new output in the final report of the build session. Book 1 keeps 7 excluded families at lane full. Verbal keeps deepseek at 91.2 %. Forge frees deepseek at 0.0 % and keeps subq at 11.9 %.
- [x] Task 1.4: Fix round 1 of Review A (run 14579, `review-a-c8ae972.json`): F1 diff parse by hunk state, F2 re-added lines and the double count, F3 rename then delete, F4 track scope. Tests first. F5 is declined: the script stays, and one SKILL.md sentence changes. Done when `fixture_attacks.py` shows the correct result for every defect case and both suites exit 0 through heavy-run. — 9ae2906
  - Evidence: red on c8ae972: `python3 tests/spec_review_gate/test_exclusions.py`: `Ran 24 tests`, `FAILED (failures=8, errors=1)`. Green: `Ran 24 tests`, `OK`. `fixture_attacks.py`: C1 3 of 3, C1b 4 of 4, C2 deepseek 0 and kimi 1 of 1, C3 total 10 and kimi 10.0 % EXCLUDED, C4 kimi 0, C5 glm 3 of 3, C9 kimi 10 of 20 (50 %). `bash tests/spec_review_gate/run.sh`: exit 0, `28 suites (PASS=28, FAIL=0)`. `bash tests/dsh/run.sh`: exit 0, `summary: 20 passed, 0 failed`. Both through heavy-run.
- [~] Task 1.5: Claim-source ranking (PM correction of 2026-12-22): commit message and trailer, then plan line, then log. Every family at the strongest level of a commit gets all its lines, so a tie counts both and shares may pass 100 %. The total keeps each line once. Tests first. Done when both suites exit 0 through heavy-run.

# Plan: Follow-ups of the gate review

Status: planned, created 2026-12-22. Light card: no spec, no review, no gates.

Source: review run 15124 of `2a13520` and the PM decision of 2026-12-22.

## Phase 1

- [ ] F9: Decide if an empty `Paths` line of a plan means the same as no line. `track-scope` treats them as the same.
- [ ] F10: `test_s5b_standalone.sh` fails when the round-limit rule holds only its heading.
- [ ] F11: The archived plan of the gate run cuts states the correct count of tests that failed before `25ac5be`.
- [ ] A change to code under `measure/` after a review asks for a new review.
- [ ] N1 (review run 15171, side b): A later tagged commit adds a new product file, and the final-acceptance check covers it.
- [ ] F13 (review run 15171): A relative `RA_TMP_FALLBACK` is made under the folder of the caller, and the gate runs in `--repo`.
- [ ] The `measure-guard` plugins read the line output of git names: a name that is not ASCII is quoted, and a line break splits it.

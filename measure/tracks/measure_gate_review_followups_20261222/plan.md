# Plan: Follow-ups of the gate review

Status: in progress, created 2026-12-22. Light card: no spec, no review, no gates.

Source: review run 15124 of `2a13520` and the PM decision of 2026-12-22.

## Phase 1

- [x] F9: Decide if an empty `Paths` line of a plan means the same as no line. `track-scope` treats them as the same. — 50f3c30
  - Evidence: decided 2026-12-23: an empty `Paths` line means the same as no line. An empty list names no file, and track-scope already treats them as the same. No code change.
- [~] F10: `test_s5b_standalone.sh` fails when the round-limit rule holds only its heading.
- [x] F11: The archived plan of the gate run cuts states the correct count of tests that failed before `25ac5be`. — 40ab9c3
  - Evidence: on an export of `25ac5be^` under `/var/tmp/f11check` with `test_prereq.py` from `25ac5be`, five of the six new tests failed (11 failure records with subtests; `test_product_commit_with_no_failure_behind_it_needs_the_reviews` passed). The archived plan now states five of six.
- [ ] A change to code under `measure/` after a review asks for a new review.
- [ ] N1 (review run 15171, side b): A later tagged commit adds a new product file, and the final-acceptance check covers it.
- [ ] F13 (review run 15171): A relative `RA_TMP_FALLBACK` is made under the folder of the caller, and the gate runs in `--repo`.
- [x] The `measure-guard` plugins read the line output of git names: a name that is not ASCII is quoted, and a line break splits it. `a951430`

Live defects of `472592b` (review run 15200, `measure/runs/measure_gate_review_repairs_20261222/review-a-472592b.json`). No fix round follows.

- [ ] Review 15200 F1: The prerequisite check compares the audited tree of a saved result with HEAD and does not check ancestry. A result from an abandoned branch can require Review B on a branch with no sensitive change.
- [ ] Review 15200 F2: The round count reads names only. A failed edit of an executable document under `measure/` is not counted as a fix round, but `card-type` calls the file code.
- [ ] Review 15200 F8b: `track-scope` prints an accepted name with a line break on two lines. The check reads the first part as a track path and can reject a later commit of another track.
- [ ] Review 15200 F12: With `--exclude`, two forms still give the excluded file to the runner, and the gate passes: a glob with a quoted folder name that holds a space, and a glob through a symbolic link.

Redesign of these four: branch `measure/gate_redesign_20261222` (`f7b9a2e`), not merged. Review run 15211 failed it (`measure/runs/measure_gate_review_repairs_20261222/review-a-f7b9a2e.json`). No fix round follows.

- [ ] Review 15211 (a): A failed `git diff` counts as a fix round. A carry can then pass without three fixes. Live `472592b` refuses that case, so the branch must not merge as it is.
- [ ] Review 15211 (b): A name that is not UTF-8 and is already in scope gives a traceback and no verdict. Live `472592b` gives a verdict.
- [ ] Review 15211 (c): A colon list of files still selects the excluded file. Live does the same.
- [ ] Review 15211 (d): A `Phase 2` plan heading against a `Phase 1` test strategy splits the round count, and the check refuses the carry.

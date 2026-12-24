# Plan: Follow-ups of the gate review

Status: created 2026-12-22. Phase 1 and Phase 2 are merged and live (`a15539c`, 2026-12-23 23:39). The card closed on 2026-12-24.

- Paths: skills/measure-orchestrator/scripts/measure_interphase_checks.py, skills/measure-orchestrator/scripts/measure_prereq.py, tests/dsh/test-registry.sh, tests/spec_review_gate, mods/measure-guard/tests/heavy-run.test.ts, measure/tracks.md, measure/tracks/measure_gate_review_followups_20261222

Source: review run 15124 of `2a13520` and the PM decision of 2026-12-22.

## Phase 1

- [x] F9: Decide if an empty `Paths` line of a plan means the same as no line. `track-scope` treats them as the same. — 50f3c30
  - Evidence: decided 2026-12-23: an empty `Paths` line means the same as no line. An empty list names no file, and track-scope already treats them as the same. No code change.
- [x] F10: `test_s5b_standalone.sh` fails when the round-limit rule holds only its heading. — 8479347
  - Evidence: the extract now drops the heading. With a heading-only file the old test gave 3 passes and the new test gives 2 failures. 4 of 4 checks pass on the real file. Merged `d233800`, installed 2026-12-23 18:37.
- [x] F11: The archived plan of the gate run cuts states the correct count of tests that failed before `25ac5be`. — 40ab9c3
  - Evidence: on an export of `25ac5be^` under `/var/tmp/f11check` with `test_prereq.py` from `25ac5be`, five of the six new tests failed (11 failure records with subtests; `test_product_commit_with_no_failure_behind_it_needs_the_reviews` passed). The archived plan now states five of six.
- [x] A change to code under `measure/` after a review asks for a new review. — 27e640f
  - Evidence: a code file under `measure/` already asked for a new review (`a0af54f`). A document with an executable or link mode did not; it does now. Red `5652b2a`: `test_a_changed_executable_document_under_measure_breaks_a_pass` and two more cases. Merged `d233800`, installed 2026-12-23 18:37.
- [x] N1 (review run 15171, side b): A later tagged commit adds a new product file, and the final-acceptance check covers it. — 920fcb2b
  - Evidence: obsolete on `2e66b65`. A later new product file fails final acceptance in lane full, tagged or untagged, with one or two phases, and in a review lane. Checked with temporary repositories, 2026-12-23.
- [x] The `measure-guard` plugins read the line output of git names: a name that is not ASCII is quoted, and a line break splits it. `a951430`

Live defects of `472592b` (review run 15200, `measure/runs/measure_gate_review_repairs_20261222/review-a-472592b.json`). No fix round follows.

- [x] Review 15200 F1: The prerequisite check compares the audited tree of a saved result with HEAD and does not check ancestry. A result from an abandoned branch can require Review B on a branch with no sensitive change. — 27e640f
  - Evidence: reproduced on `2e66b65`. The check now counts only the paths that HEAD changed since the fork. `test_a_result_of_an_abandoned_branch_asks_no_review_b` was red. `test_a_rewritten_commit_with_a_sensitive_fix_still_asks_review_b` holds the other side. Merged `d233800`, installed 2026-12-23 18:37.
- [x] Review 15200 F2: The round count reads names only. A failed edit of an executable document under `measure/` is not counted as a fix round, but `card-type` calls the file code. — 27e640f
  - Evidence: reproduced on `2e66b65`. The round count now reads the file mode. `test_a_fix_of_an_executable_document_counts_as_a_round` was red. Merged `d233800`, installed 2026-12-23 18:37.
- [x] Review 15200 F8b: `track-scope` prints an accepted name with a line break on two lines. The check reads the first part as a track path and can reject a later commit of another track. — 920fcb2b
  - Evidence: obsolete on `2e66b65` for the default path, which reads names from git with `-z`. An unrelated later path passes with a line-break name in scope. A later change of that name still fails. Only a tool that `MEASURE_TRACK_SCOPE` names gives line output, and no file in this repository sets it.
- [x] Review 15200 F12: With `--exclude`, two forms still give the excluded file to the runner, and the gate passes: a glob with a quoted folder name that holds a space, and a glob through a symbolic link. — 27e640f
  - Evidence: reproduced on `2e66b65`, then refused: the quoted folder with a space, and the glob through a symbolic link. Red `5652b2a`. A `**` in a glob through a link is read one folder deep. Merged `d233800`, installed 2026-12-23 18:37.

Redesign of these four: branch `measure/gate_redesign_20261222` (`f7b9a2e`), not merged. Review run 15211 failed it (`measure/runs/measure_gate_review_repairs_20261222/review-a-f7b9a2e.json`). No fix round follows.

- [x] Review 15211 (a): A failed `git diff` counts as a fix round. A carry can then pass without three fixes. Live `472592b` refuses that case, so the branch must not merge as it is. — 920fcb2b
  - Evidence: a fault of the unmerged branch only. On `2e66b65`, with the tree of the record commit removed, the carried line is refused.
- [x] Review 15211 (c): A colon list of files still selects the excluded file. Live does the same. — 27e640f
  - Evidence: reproduced on `2e66b65` with a colon list and a comma list; both are refused now. `test:unit` stays a script name. Red `5652b2a`. Merged `d233800`, installed 2026-12-23 18:37.
- [x] Review 15211 (d): A `Phase 2` plan heading against a `Phase 1` test strategy splits the round count, and the check refuses the carry. — 920fcb2b
  - Evidence: no fault on `2e66b65`. The round limit counts per phase (`references/contracts.md`), so a new plan phase starts a new count. The split came from the plan heading of the unmerged branch.

Merge of the fixes: `d233800` (reviewed head `920fcb2`; Review A run 15782, Review B run 15784, and Review C run 15785 passed). Installed 2026-12-23 18:37. The results are in `measure/runs/measure_gate_review_followups_20261222/`.

Phase 2 holds F13, 15211 (b), and the follow-up items of these reviews.

## Phase 2: Open items [phase_base_sha: 8682105]

- [x] The tracks registry test accepts two `[~]` tracks and refuses three. — d354dae
  - Evidence: red `edf3a4b`: the two-active fixture and the real registry failed with `expected at most 1`. Three active tracks are refused. Merged `a15539c`, installed 2026-12-23 23:39.
- [x] `--exclude` does not detect a folder inside a colon or comma list, such as `--files=tests:other`. — 8a59f256
  - Evidence: closed, no code change. `0692ebc` added a rule, and Review A (run 16025, F1) showed that it refused a Node test name filter. The gate cannot tell which option takes paths, so `49620c6` went back to the installed rule. The follow-up card holds it (`spec.md`). Merged `a15539c`, installed 2026-12-23 23:39.
- [x] B1 (run 15784): `--exclude` reads a `**` in a glob through a symbolic link only one folder deep. — 49620c6
  - Evidence: fixed for `link/**/*.test.js`, at any depth (red `1ef2a0f`: it passed the gate two folders below the link). A glob with mixed parts after the link stays open: `link/**/unit/**/x.test.js` can still select an excluded file, and `link/*/unit/**/x.test.js` can wrongly block one. The card measure_final_review_followups_20261224 holds it. Merged `a15539c`, installed 2026-12-23 23:39.
- [x] F13 (review run 15171): A relative `RA_TMP_FALLBACK` is made under the folder of the caller, and the gate runs in `--repo`. — 0692ebc
  - Evidence: fixed. The path is absolute from the folder of the caller. Red `1ef2a0f`: the command got `rel-tmp`. Merged `a15539c`, installed 2026-12-23 23:39.
- [x] Review 15211 (b): A name that is not UTF-8 and is already in scope gives a traceback and no verdict. — 0692ebc
  - Evidence: fixed. The last line is `PREREQ FAIL: not UTF-8: ...` with exit code 2. Red `1ef2a0f`: exit code 1 and a traceback. The role gate still stops with an error. Merged `a15539c`, installed 2026-12-23 23:39.
- [x] B3 (run 15784): The `mods/measure-guard` tests need their own harness. They did not run in the review. — 0692ebc
  - Evidence: fixed. The harness is `claude plugin test mods/measure-guard`. One file imported `bun:test` and did not load there; it now loads and passes (54 tests). The other 12 files passed before the change. Merged `a15539c`, installed 2026-12-23 23:39.
- [x] A1 (run 15782): The review binding reads file modes only at the two ends of a range. A document under `measure/` that is executable only between them keeps an older review valid. `card-type` counts a mode at any commit. — b27a633f
  - Evidence: closed, no code change. At HEAD the document is plain and cannot run. A fix needs a history walk for each saved result and asks for a new review of a state that does not ship (`spec.md`). Merged `a15539c`, installed 2026-12-23 23:39.
- [x] B2 (run 15784): A `..` in a glob word of a gate command makes the `--exclude` check list folders outside the repository. No verdict changes. — b27a633f
  - Evidence: closed, no code change. The check lists names only and runs nothing. Skipping `..` globs would accept `../<repo>/tests/*.js`, which is refused today (`spec.md`). Merged `a15539c`, installed 2026-12-23 23:39.
- [x] Review A (run 16025) fix round: F1 and F3. — 49620c6
  - Evidence: F1: a list in a Node test name filter passes again. F3: `bridge/jump/../*.test.js` through a link is refused; the installed code passed it. F2 keeps the installed rule. Red `99b7c7b`: 4 of 25 tests failed. F4, F5, and Review B (run 16027) N1 to N4 are on the card `measure_gate_list_followups_20261223`. Merged `a15539c`, installed 2026-12-23 23:39.

## Phase 3: Closeout

- [x] Merge and install after the reviews of the lane pass. — a15539c
  - Evidence: merge `a15539c` of the reviewed head `8a59f25`. Review A run 16041 passed on `8a59f25`; Review B run 16027 passed on `b27a633`. Installed 2026-12-23 23:39; `--check` printed `No differences`. The results are in `measure/runs/measure_gate_review_followups_20261222/`.
- [x] The gate reads a `~/` glob through a link, and a `..` in the temporary fallback folder, as the shell does. — 98fb163
  - Evidence: the new tests in `test_role_gate_heavy_run.py` failed before the fix and pass after it.
- [x] The registry test counts a linked list line as an active track, as the status parser does. — afc0094
  - Evidence: the new fixture in `tests/dsh/test-registry.sh` was accepted before the fix and is refused after it.
- [x] Final acceptance, then close. — b5cbb8f
  - Evidence: final acceptance passed at b5cbb8f (run 16405); CI run 51505458046 success on the same commit; closeout run 16522.
  - The PM lifted the date hold on 2026-12-24. The green CI result counts for the full suites.

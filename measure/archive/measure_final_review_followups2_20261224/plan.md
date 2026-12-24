# Plan: Follow-ups of the final reviews, second card

Status: done 2026-12-25, created 2026-12-24, started 2026-12-24. [Spec](./spec.md)

- Paths: skills/measure-orchestrator/scripts/measure_interphase_checks.py, skills/measure-orchestrator/scripts/measure_lanes.py, skills/measure-orchestrator/scripts/measure_prereq.py, tests/spec_review_gate/test_role_gate_heavy_run.py, tests/spec_review_gate/test_prereq.py, tests/spec_review_gate/test_project_tests_reuse.py, tests/spec_review_gate/test_lanes.py

Source: the review and Green notes of `measure_final_review_followups_20261224`, and its cleanup task. Spec review of the first setup at `f234aca7` added F1 to F8.

## Phase 1: Follow-ups

- [x] X1: The exclude check (`measure_interphase_checks.py`) reads some globs wrong. 30e4db39
  - Review B follow-up: The brace reader now collapses nested single braces in one pass. All 349,525 comparison inputs matched the previous results. The 64 exclude tests passed. b0e8f7d9
  - Files: skills/measure-orchestrator/scripts/measure_interphase_checks.py, tests/spec_review_gate/test_role_gate_heavy_run.py.
  - Open Review F1: merged main `9af8d566` refuses the safe nested list `tests/unit/a/{keep,{other,third}}.test.js` with `--exclude tests/unit/a/drop.test.js`. `bash` selects no excluded file. Restore the pass and keep the dangerous nested lists refused. Probe at `9af8d566`: refused with `would still pick up the file`; `bash` expands to keep, other, and third. Criterion X1.1.
  - Open Review A F10 and Review F4: with no link, a glob with two recursive parts is accepted. `tests/**/unit/**/drop.test.js` passes at `9af8d566` and `bash` selects the excluded file. `target/**/**/?/**` passes with `--exclude target/long/x/drop.test.js` and `bash` selects it. The gate refuses `target/x/control.test.js`. One fix covers both forms. Criterion X1.2.
  - Open Review A F12 and Review F8: a brace list in a folder position keeps the bound of 256 readings with no link. `packages/{400 names}/src/*.test.js` is refused at `9af8d566` with a `through a link` message. Keep the bound; correct the message and the test names `test_brace_lists_with_no_link_have_no_bound` and `test_brace_lists_above_the_bound_through_a_link_are_refused`. Criterion X1.3.
  - Open Review A F6: the fallback mask removes a `**` inside a name. At `9af8d566`, with `alias` linked to `tests`, `alias/a**/drop.test.js` is refused with `--exclude tests/adrop.test.js`, and `bash` selects no excluded file. Criterion X1.4.
  - Closed nested brace list with the excluded file: merged main `9af8d566` refuses `tests/unit/a/{keep,{drop,x}}.test.js` with `--exclude tests/unit/a/drop.test.js`. Probe: `would still pick up the file`. Reason: fixed by merged main with `f11bb8ca`. The safe nested list is open at Review F1.
  - Closed Review B F4: a `**` glob under a link to itself selects nothing, and the reason says that it picks up the file. Probe at `9af8d566`: `loop/self/**/drop.test.js` is refused with `would still pick up the file`. Reason: not worth a fix. The verdict is fail-closed, the glob selects nothing, and only the reason text is wrong on a pathological loop. No gate passes unearned and no record is lost. Stays accepted.
  - Closed note 1: a flat recursive brace above the repository. Probe at `9af8d566`: `../{**,zz}/g_b.test.js` with `--exclude tests/g_b.test.js` passes and `bash` selects the excluded file; the nested form `../{zz,{**,q}}/g_b.test.js` is refused. Reason: close as scoped. The flat form needs a parent folder, a flat brace list, and a recursive part together; the nested fix covers the nested form. This card accepts the flat form as scoped.
  - Closed note 2: repeated `**` parts under `..`. Probe at `9af8d566`: `../**/**/**/g_b.test.js` is refused with `would still pick up the file`; `../**/**/**/*.spec.js` passes. The gate reads the parent folder to find a link that selects the excluded file. Reason: close as scoped. The repeated `**` parts are redundant; a no-read rule conflicts with the link check. No separate code changes.
- [x] D1: The dirty-tree check and the close record. 30e4db39
  - Files: skills/measure-orchestrator/scripts/measure_interphase_checks.py, skills/measure-orchestrator/scripts/measure_prereq.py, tests/spec_review_gate/test_prereq.py, tests/spec_review_gate/test_project_tests_reuse.py.
  - Open Review B F3 and Review F3: `untracked_record` reads a whole untracked executable into memory for its hash. Define `CLOSE_RESULT_SIZE_LIMIT = 1_048_576` bytes in one constant. The reader returns false above the limit before hashing. `record_close_result` refuses data above the limit and leaves the record unchanged. `write_closed` removes a result above the limit and returns the record failure. A close result at or below the limit records as today. Probe at `9af8d566`: a 32 MiB sparse executable used about 32 MiB of traced memory. Criterion D1.1.
  - Open Review C F3: the "pass not recorded" line gives the wrong cause for an untracked entry. Probe at `9af8d566`: an untracked executable under `measure/runs/x/run.sh` prints `HEAD moved or a path outside the measure/ records is not committed`. Criterion D1.2.
  - Closed D1.3 worktree name reuse: a worktree that is removed and added again under the same name gets the same git folder name, and a copied old executable close result reads clean there. Reason: close as scoped. The case needs a recreated worktree and an explicit copy with the same path, the same bytes, and the execute bit. The record survives `git worktree move`, and a copy into another worktree reads dirty. No separate code changes.
  - Closed Review A F11: the dirty-refusal test in `test_prereq.py` leaves its fixture after a failed subtest. Reason: not worth a fix. The test cleanup removes the temp folder, the first failure is clear, and no gate verdict or record changes.
- [x] S1: Lane rules and records. 30e4db39
  - [x] Review B F1: Scan incomplete cookie objects once. Test fc434231 exceeded 10 seconds before the fix. The 840 KB probe took 0.22 seconds after the fix. All 93 lane tests passed. d562a9de
  - Files: skills/measure-orchestrator/scripts/measure_lanes.py, tests/spec_review_gate/test_lanes.py.
  - Open Review A F5 and Review F7: `measure_lanes.py` misses a cookie top-level `name:` that comes after a nested object. Probe at `9af8d566`: `content_reason` returned None and the lane was standard. The rule reads only the top-level `name`; a nested `name: "session"` with top-level `name: "theme"` stays standard. Include a session cookie with a preceding object spread. Criterion S1.1.
  - Open `(await cookies()).delete("session")` does not match the deletion rule. Probe at `9af8d566`: `content_reason` returned None and the lane was standard. Criterion S1.2.
  - Closed Review A F7: the plan of the source card states test counts that later tests make stale. Reason: not worth a fix. The plan is archived, no gate reads the counts, and `measure/runs/measure_final_review_followups_20261224/green-b806fa0.log` holds the counts and later counts.
  - Red evidence (phase_base_sha 4ab258da2a5fc06dbbe12383af67f05dc5d62c4f, MEASURE_LANE_STATE=/tmp/opencode/lanes.json):
    - `bash tests/spec_review_gate/run.sh test_role_gate_heavy_run.py` -> FAIL (64 tests, 6 failures): X1.1 safe nested list refused; X1.2 mixed recursive glob accepted (two patterns + target form); X1.3 no-link folder bound message still says "through a link"; X1.4 `alias/a**/drop.test.js` wrongly refused. Keep-passing cases in new tests passed.
    - `bash tests/spec_review_gate/run.sh test_project_tests_reuse.py` -> FAIL (23 tests, 4 failures): missing `CLOSE_RESULT_SIZE_LIMIT`; over-limit executable read whole file; record_close_result did not refuse over-limit data; pass-not-recorded line named HEAD moved instead of untracked entry. At-limit recorded executable case passed.
    - `bash tests/spec_review_gate/run.sh test_prereq.py` -> FAIL (115 tests, 1 failure): write_closed kept an over-limit result that needed the record.
    - `bash tests/spec_review_gate/run.sh test_lanes.py` -> FAIL (92 tests, 3 failures): session cookie name after nested object returned None (2 cases); `(await cookies()).delete("session")` returned None. Spread case and negative cases passed.
  - Green evidence: The 22 test files passed individually before and after the merge of `cb614df4` at `a1411bca`.
    The four targeted files passed 64 exclude tests, 23 reuse tests, 115 prerequisite tests, and 92 lane tests.
    The comparison with `a039b8fe` covered 3,024 generated cases. All 108 changed verdicts agreed with the recursive file matches.
C1 moved to the light card `measure_worktree_cleanup_20261225` (`measure/tracks/measure_worktree_cleanup_20261225/plan.md`). This card does not run C1.

## Closeout

Merge `0c7886b2` went live at 2026-12-25 01:52:07 +07.
Final acceptance run 17234 and CI run 51647382927 passed at that merge.

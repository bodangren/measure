# Spec: Follow-ups of the final reviews, second card

## Overview

This card checks the notes of `measure_final_review_followups_20261224`.
The checks ran at `main` `9af8d566` on 2026-12-24 with small Python probes.
The review of the first setup at `f234aca7` added findings F1 to F8.
This revision addresses F1 to F8.

Each open item below has one testable criterion.
The closed items have a reason and the probe result.

C1 is the cleanup task with its named list.
C1 is not code.
This card keeps C1 as its own task and does not run it.

## Overlap with `measure/gate_exclude_split_args_20261224`

Main `9af8d566` now holds the exclude card and its fixes.
It holds `c9ee13f1` and `f11bb8ca`.
Those commits change `measure_interphase_checks.py` in `brace_stars`,
`brace_values`, and `unproven_recursive`.
They add tests to `tests/spec_review_gate/test_role_gate_heavy_run.py`.

X1 works on the same brace and recursive glob functions and the same test file.
The merged code refuses a dangerous nested list with the excluded file.
It also refuses a safe nested list that cannot select the excluded file.
Review F1 opens a task in X1 for the safe nested list.
The merged code also refuses the nested form `../{zz,{**,q}}/g_b.test.js`.
It accepts the flat form `../{**,zz}/g_b.test.js`; X1 closes that flat form as scoped.
X1 closes the repeated-star parent read as scoped.
D1 and S1 do not touch files of the merged exclude card.
D1 uses `measure_prereq.py`, `test_prereq.py`, and `test_project_tests_reuse.py`.

## X1: The exclude check

Files:
- `skills/measure-orchestrator/scripts/measure_interphase_checks.py`
- `tests/spec_review_gate/test_role_gate_heavy_run.py`

### X1.1 Review F1: a safe nested list after the merge

Merged main `9af8d566` refuses `tests/unit/a/{keep,{other,third}}.test.js`
with `--exclude tests/unit/a/drop.test.js`.
`bash` expands that pattern to `keep.test.js`, `other.test.js`, and `third.test.js`.
`bash` does not select `drop.test.js`.
The gate must restore that user step.

Criterion:
With `--exclude tests/unit/a/drop.test.js`, a command with
`tests/unit/a/{keep,{other,third}}.test.js` exits 0.
The wrapper command keeps the pattern as written.
The log holds no `drop.test.js` after the direct excluded word is removed.
These nested lists stay refused with `would still pick up the file`:
`tests/unit/a/{keep,{drop,x}}.test.js`, `tests/unit/{b,{a,c}}/drop.test.js`,
`tests/unit/a/{{drop,x},keep}.test.js`, and `tests/unit/a/{keep,drop}.test.js`.
`src/{a,{b,c}}/*.test.js` stays accepted and unchanged.

### X1.2 Review A F10 and Review F4: mixed recursive globs

At `9af8d566`, `tests/**/unit/**/drop.test.js` passes the gate.
`bash` with globstar selects `tests/unit/a/drop.test.js`.
At `9af8d566`, `target/**/**/?/**` also passes the gate with the exclusion
`target/long/x/drop.test.js`.
`bash` selects the excluded file for both forms.
The gate refuses `target/x/control.test.js`; the same fix must cover the accepted form.

Criterion:
With `--exclude tests/unit/a/drop.test.js`, a command with
`tests/**/unit/**/drop.test.js` exits 1.
The output holds `would still pick up the file`.
The wrapper does not run.
With `--exclude target/long/x/drop.test.js`, a command with
`target/**/**/?/**` exits 1 with the same message and no wrapper run.
One fix covers both forms; the target form gets no separate special case.
A recursive glob that cannot select the excluded file, such as
`src/**/*.test.js` or `tests/other/**/*.test.js`, stays accepted and unchanged.

### X1.3 Review A F12 and Review F8: brace bound, message, and test names

The brace bound stays 256.
At `9af8d566`, `packages/{400 names}/src/*.test.js` with no link is refused with
`a word takes more than 256 brace readings to check through a link`.
No link exists there.

Criterion:
The message for `packages/{400 names}/src/*.test.js` names the 256-reading bound.
The message does not say `through a link`.
The test `test_brace_lists_above_the_bound_through_a_link_are_refused` is renamed to
`test_brace_lists_above_the_bound_are_refused`.
The test `test_brace_lists_with_no_link_have_no_bound` is renamed to
`test_brace_lists_with_no_link_have_no_bound_outside_folders`.
The renamed tests cover the link form and the no-link folder form.
A brace list within the bound, with no link, stays accepted and unchanged.
The 400-name non-folder list `src/{400 names}.test.js` stays accepted.
The refusal above 256 readings stays fail-closed.

### X1.4 Review A F6: a `**` inside a name in the fallback mask

At `9af8d566`, with `alias` linked to `tests`, the gate refuses
`alias/a**/drop.test.js` with `--exclude tests/adrop.test.js`.
`bash` does not select `tests/adrop.test.js` for that pattern.
The fallback mask turns `alias/a**/drop.test.js` into `alias/adrop.test.js`.

Criterion:
The gate accepts `alias/a**/drop.test.js` with `--exclude tests/adrop.test.js`.
The command keeps `alias/a**/drop.test.js` as written.
The wrapper log holds `tests/keep.test.js` and no `tests/adrop.test.js`.
Only a whole `**/` path component is removed from the fallback mask.
A whole-component glob, such as `alias/**/drop.test.js` with
`--exclude tests/a/drop.test.js`, stays refused with `would still pick up the file`.
The existing link and brace cases stay as today.

## D1: The dirty-tree check and the close record

Files:
- `skills/measure-orchestrator/scripts/measure_interphase_checks.py`
- `skills/measure-orchestrator/scripts/measure_prereq.py`
- `tests/spec_review_gate/test_prereq.py`
- `tests/spec_review_gate/test_project_tests_reuse.py`

### D1.1 Review B F3 and Review F3: bounded read of an untracked executable

`untracked_record` calls `path.read_bytes()` on an untracked executable.
A 32 MiB sparse executable used about 32 MiB of traced memory.
A test cannot find the boundary of an undefined "small" limit.
`write_closed` can write a close result of variable length.

Criterion:
The code defines `CLOSE_RESULT_SIZE_LIMIT = 1_048_576` bytes.
The reader and the writer use that one constant.

`untracked_record` reads no file above the limit.
It returns false when the file size is above the limit, before a hash calculation.
It hashes a file at or below the limit as today.
A recorded executable close result at or below the limit stays clean.
A test with an executable of limit + 1 bytes proves the whole file is not read.

`record_close_result` refuses data above the limit.
It returns a failure message that names the limit.
The record file stays unchanged.

`write_closed` passes its result bytes through that same limit.
When a result needs the record and its bytes are above the limit,
`write_closed` removes the result and returns the record failure as its problem.
A close result at or below the limit records as today.

### D1.2 Review C F3: cause of a pass that is not recorded

An untracked executable under `measure/runs/` blocks reuse and recording.
At `9af8d566`, the line says `HEAD moved or a path outside the measure/ records is not committed`.

Criterion:
With an untracked executable under `measure/runs/`, the line names that untracked entry.
The line does not say `HEAD moved` for that cause.
With a moved HEAD, the line still names HEAD.
The tests run and pass as before.

## S1: Lane rules

Files:
- `skills/measure-orchestrator/scripts/measure_lanes.py`
- `tests/spec_review_gate/test_lanes.py`

### S1.1 Review A F5 and Review F7: a cookie name after a nested object

At `9af8d566`, `content_reason` returns None for a session cookie whose top-level `name:`
follows a nested object.
The rule must read only the top-level `name`.
A nested `name` of another object must not give the file a review.

Criterion:
`content_reason` returns `sign-in code` for these top-level session names:
`cookies().set({ value: token, options: { httpOnly: true }, name: "session" })`,
`cookieStore.set({ value: token, opts: { secure: true, nested: { a: 1 } }, name: "session_id" })`,
and `cookieStore.set({ ...defaults, name: "session", value: token })`.
The lane for these files is full.

`content_reason` returns None and the lane stays standard for:
`cookieStore.set({ opts: { name: "session" }, name: "theme", value: token })`,
`cookieStore.set({ opts: { name: "session" }, value: token })`, and
a non-session top-level name after a nested object.
The existing cookie shapes stay as today.

### S1.2 A cookie delete with `await`

At `9af8d566`, `(await cookies()).delete("session")` gives no deletion reason and lane standard.

Criterion:
`content_reason` returns `code that deletes data` for `(await cookies()).delete("session")`.
The lane for the file is full.
A non-session `(await cookies()).delete("theme")` stays standard.
The existing sign-out shapes stay as today.

## Closed items

### X1 nested brace list with the excluded file: fixed in merged main

Main `9af8d566` refuses `tests/unit/a/{keep,{drop,x}}.test.js` with
`--exclude tests/unit/a/drop.test.js`.
The probe shows `would still pick up the file`.
Reason: fixed by merged main `9af8d566` with `f11bb8ca`.
Review F1 opens the safe nested list case at X1.1.

### X1 Review B F4: self-loop link reason

Probe at `2ffc3fd5` and `9af8d566`: `loop/self/**/drop.test.js` with `loop/self` linked to `.`
gives `would still pick up the file`, and `bash` selects nothing.
Reason: not worth a fix.
The verdict is fail-closed, the glob selects nothing, and only the reason text is wrong on a pathological loop.
No gate passes unearned and no record is lost.
Stays accepted: the glob stays refused with the generic reason.

### X1 note 1: a flat recursive brace above the repository

At `9af8d566`, `../{**,zz}/g_b.test.js` with `--exclude tests/g_b.test.js`
passes the gate, and `bash` selects the excluded file.
The nested form `../{zz,{**,q}}/g_b.test.js` is refused at `9af8d566`.

Reason: close as scoped.
The flat form needs a parent folder, a flat brace list, and a recursive part together.
The merged nested fix covers the nested form.
A rule for the flat form adds a rare-form rule and new refusals.
This card accepts the flat form as scoped.
Stays accepted: the flat brace form may pass; the nested form stays refused.

### X1 note 2: repeated `**` parts under `..`

At `9af8d566`, `../**/**/**/g_b.test.js` is refused with `would still pick up the file`.
`../**/**/**/*.spec.js` passes.
The gate reads the parent folder to find a link that selects the excluded file.

Reason: close as scoped.
The repeated `**` parts are redundant.
A no-read rule for every head above the repository conflicts with the link check.
The gate needs the read to refuse a parent link that selects the excluded file.
No separate code changes.

### D1 Review A F11: fixture of the dirty-refusal test

The test `test_the_dirty_refusal_names_the_untracked_entry_and_a_step_that_works`
renames its fixture only after the asserts of a subtest.

Reason: not worth a fix.
A failed subtest keeps its fixture until the test cleanup removes the temp folder.
The test fails clear in the first subtest.
No gate verdict, product code, or record changes.

### D1.3 A worktree with a reused name and a copied close result

Probe: a linked worktree stays clean after `git worktree move`.
Git gives a removed and re-added worktree the same administrative name.
An explicitly copied executable with the old bytes then reads clean.

Reason: close as scoped.
The case needs a recreated worktree and an explicit copy with the same path,
the same bytes, and the execute bit.
The record binds to the worktree git folder and survives a move.
A copy into another worktree reads dirty.
This card accepts the copied record case as scoped.

### S1 Review A F7: test counts of the source plan

`measure/archive/measure_final_review_followups_20261224/plan.md` line 20 holds counts 48, 89, 17, and 105.
The Green log `measure/runs/measure_final_review_followups_20261224/green-b806fa0.log`
holds the same counts and the later counts.

Reason: not worth a fix.
The plan is an archived record.
No gate reads these counts.
The Green log is the source for the test run numbers.
Stays accepted: the archived plan stays unchanged.

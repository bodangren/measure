# Spec: Follow-ups of the final reviews, second card

## Overview

This card checks the notes of `measure_final_review_followups_20261224`.
The checks ran at `main` `2ffc3fd5` on 2026-12-24 with small Python probes.
Each open item below has one testable criterion.
The closed items have a reason and the probe result.

C1 is the cleanup task with its named list.
C1 is not code.
This card keeps C1 as its own task and does not run it.

## Overlap with `measure/gate_exclude_split_args_20261224`

The branch `measure/gate_exclude_split_args_20261224` is not merged into `main`.
Its code commit `c9ee13f1` changes `measure_interphase_checks.py` in `brace_stars`,
`brace_values`, and `unproven_recursive`.
It adds tests to `tests/spec_review_gate/test_role_gate_heavy_run.py`.

X1 overlaps that branch in the same brace and recursive glob functions.
X1 also changes tests in the same file.
`c9ee13f1` fixes the nested brace item and B1 of that branch.
X1 note 1 (`**` inside a brace list) is still open at `c9ee13f1`.
X1 note 2 is refused at `c9ee13f1` for a matching last part, but the gate still reads the parent folder.

Review A F1 of that branch reports a new refusal of `tests/unit/a/{keep,{other}}.test.js`.
X1 must not add a refusal of that safe nested list.
D1, S1, and C1 do not touch files of that branch.

## X1: The exclude check

### X1.1 Review A F10: mixed recursive parts with no link

`tests/**/unit/**/drop.test.js` can select `tests/unit/a/drop.test.js` with `bash` globstar.
The gate accepts it today at `2ffc3fd5`.
The probe also tested `target/**/**/?/**`.
`bash` selects the excluded file for it, and the gate refuses it at `2ffc3fd5`.
That form is not an open gate pass.

Criterion:
With `--exclude tests/unit/a/drop.test.js`, the gate exits 1 for a command that holds
`tests/**/unit/**/drop.test.js`.
The output holds `would still pick up the file`.
The wrapper does not run.
A `**` pattern that cannot select the excluded file stays accepted and unchanged.

### X1.2 Review A F12: bound and message of a folder brace list

With no link, `packages/{400 names}/src/*.test.js` is refused today at `2ffc3fd5`.
The message says `through a link`, although no link exists.
The test `test_brace_lists_with_no_link_have_no_bound` claims no bound.

Criterion:
The gate refuses `packages/{400 names}/src/*.test.js` with the 256-reading bound in the message.
The message does not say `through a link`.
The test name no longer claims an unconditional no bound in a folder position.
A brace list within the bound, with no link, stays accepted and unchanged.

Stays accepted:
The fail-closed refusal above 256 readings stays.

### X1.3 Review A F6: a `**` inside a name in the fallback mask

The fallback mask removes `**/` inside the name `a**`.
The gate refuses `alias/a**/drop.test.js` with `--exclude alias/adrop.test.js`.
`bash` does not select `alias/adrop.test.js` for that pattern.

Criterion:
The gate accepts `alias/a**/drop.test.js` with `--exclude alias/adrop.test.js`.
The command keeps `alias/a**/drop.test.js` as written.
Only a whole `**/` path component is removed from the fallback mask.
A glob with a whole `**/` component still refuses the excluded file.

### X1.4 Note: `**` inside a brace list

At `2ffc3fd5`, with the repository under a parent folder and `--exclude tests/g_b.test.js`,
the gate accepts `../{**,zz}/g_b.test.js`.
`bash` with globstar selects `../<repo>/tests/g_b.test.js`.
The same result holds at `c9ee13f1`.

Criterion:
The gate exits 1 for a command with `../{**,zz}/g_b.test.js` and that exclude.
The output holds `would still pick up the file`.
The wrapper does not run.
A brace list that cannot select the excluded file stays accepted and unchanged.

### X1.5 Note: a glob with `..` and three or more `**` parts

The literal head `..` makes the gate read the whole parent folder.
At `2ffc3fd5`, `../**/**/**/g_b.test.js` passes the gate, and `bash` selects the excluded file.
The probe saw 168 `os.scandir` calls under the parent folder for that word.
`../**/**/**/*.spec.js` passes with 173 calls under the parent folder.
At `c9ee13f1`, the matching word is refused, but the gate still reads the parent folder.

Criterion:
For a word with a literal head above the repository, the gate reads no folder above the repository.
With `--exclude tests/g_b.test.js`, `../**/**/**/g_b.test.js` is refused with
`would still pick up the file`.
With that same exclude, `../**/**/**/*.spec.js` stays accepted and unchanged.
Both words return a verdict without a read of the parent tree.

## D1: The dirty-tree check and the close record

### D1.1 Review B F3: read bound of an untracked executable

`untracked_record` calls `path.read_bytes()` on an untracked executable.
A 200 MB sparse executable took 210 MB of traced memory in the probe.

Criterion:
`untracked_record` and `clean_outside_measure` read at most a fixed small bound of an untracked executable.
An executable over the bound reads as dirty.
The read does not load the whole file.
A recorded close result with its small bytes stays clean.

### D1.2 Review C F3: cause of a pass that is not recorded

An untracked executable under `measure/runs/` blocks reuse and recording.
The line says `HEAD moved or a path outside the measure/ records is not committed`.

Criterion:
With an untracked executable under `measure/runs/`, the line names that untracked entry.
The line does not say `HEAD moved` for that cause.
With a moved HEAD, the line still names HEAD.
The tests run and pass as before.

### D1.3 A worktree with a reused name

Remove a worktree and add it again at the same path.
Git gives it the same folder name under the common git folder.
A copied old executable close result then reads clean in the new worktree.

Criterion:
After remove and re-add under the same name, a copied old executable close result reads dirty.
`clean_outside_measure` returns false for the new worktree.
A worktree moved with `git worktree move` keeps its record and reads clean.
The record stays in the git common folder.

## S1: Lane rules

### S1.1 Review A F5: a cookie name after a nested object

At `2ffc3fd5`, `content_reason` returns None for a session cookie whose `name:` follows a nested object.

Criterion:
`content_reason` returns `sign-in code` for
`cookies().set({ value: token, options: { httpOnly: true }, name: "session" })` and
`cookieStore.set({ value: token, opts: { secure: true, nested: { a: 1 } }, name: "session_id" })`.
The lane for these files is full.
A non-session `name:` after a nested object stays without sign-in code.
The existing cookie shapes stay as today.

### S1.2 A cookie delete with `await`

At `2ffc3fd5`, `(await cookies()).delete("session")` gives no deletion reason and lane standard.

Criterion:
`content_reason` returns `code that deletes data` for `(await cookies()).delete("session")`.
The lane for the file is full.
A non-session `(await cookies()).delete("theme")` stays standard.
The existing sign-out shapes stay as today.

## Closed items

### X1 nested brace list: fixed on the pending branch

Main `2ffc3fd5` accepts `tests/unit/a/{keep,{drop,x}}.test.js` with `--exclude tests/unit/a/drop.test.js`.
Branch `measure/gate_exclude_split_args_20261224` at `c9ee13f1` refuses it with
`would still pick up the file`.

Reason: the open branch fixes this item.
The code overlaps the same functions as X1.
This card does not duplicate that fix.
Main stays open until that branch merges.

### X1 Review B F4: self-loop link reason

Probe at `2ffc3fd5`: `loop/self/**/drop.test.js` with `loop/self` linked to `.`
gives `would still pick up the file`, and `bash` selects nothing.

Reason: not worth a fix.
The verdict is fail-closed.
The glob selects nothing.
Only the reason text is wrong on a pathological link loop.
No gate passes unearned and no record is lost.

Stays accepted:
The glob stays refused with the generic reason.

### D1 Review A F11: fixture of the dirty-refusal test

The test `test_the_dirty_refusal_names_the_untracked_entry_and_a_step_that_works`
renames its fixture only after the asserts of a subtest.

Reason: not worth a fix.
A failed subtest keeps its fixture until the test cleanup removes the temp folder.
The test fails clear in the first subtest.
No gate verdict, product code, or record changes.

### S1 Review A F7: test counts of the source plan

`measure/archive/measure_final_review_followups_20261224/plan.md` line 20 holds counts 48, 89, 17, and 105.
The Green log `measure/runs/measure_final_review_followups_20261224/green-b806fa0.log`
holds the same counts and the later counts.

Reason: not worth a fix.
The plan is an archived record.
No gate reads these counts.
The Green log is the source for the test run numbers.

Stays accepted:
The archived plan stays unchanged.

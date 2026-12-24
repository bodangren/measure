# Spec: Follow-ups of the gate exclude check

## Overview

Close the eight open findings of the gate follow-up reviews (Review A run 16025 and Review B run 16027 of `b27a633`). Each finding gets a fix, or a close with its reason. When the gate cannot prove that a command leaves the excluded file out, it refuses the command. It accepts each command that a rule below names as accepted.

L1 is the link finding. It has no ID in the reviews. It comes from the "Out of scope" list of the gate review card.

The reproducers below ran on `d872b55` on 2026-12-24.

## Requirements

| Item | What must be true | Proof |
|---|---|---|
| F2 | `--exclude` refuses a list item that names a folder that holds the excluded file. The rules are in "Folder lists". | New tests in `test_role_gate_heavy_run.py` that fail before the fix. Today the gate passes `--files=tests:other`, `--files tests:other`, `tests,other`, and `--files=https://example.invalid,tests`. |
| L1, the `..` part | With `bridge/jump` linked to `../tests/unit`, `--exclude tests/drop.test.js` refuses `bridg*/jump/../*.test.js`. A glob without `**` that has a `..` and does not reach the excluded file still passes. | A new test that fails before the fix. Today the gate passes the command, and `sh` and `bash` expand it to `bridge/jump/../drop.test.js`. |
| L1, the `**` part | The gate does not follow links to read a `**`. It refuses a `**` glob that it cannot prove. The rules are in "Recursive globs". | New tests that fail before the fix. Today the gate passes `al*/**/far.test.js` with `alias` linked to `tests`, and `bash` with `globstar` selects the excluded file. With `--exclude tests/a/b/unit/drop.test.js`, it also passes `al*/**/unit`, which selects the folder of that file. |
| F4 | The test of a name that is not UTF-8 fails when stderr holds a traceback. | `test_prereq.py` reads stderr. The test fails with a temporary handler that prints a traceback. |
| F5 | The comments in `mods/measure-guard/tests/heavy-run.test.ts` do not say that `heavyRunDecision` is absent. | A search of the comments, and `claude plugin test mods/measure-guard` for that file. |
| N3 | The `not UTF-8` verdict prints no byte of a bad file. It still shows a bad name that git lists. Its `Fix:` text names both causes: a name and file content. The last line starts with `PREREQ FAIL:`, and the exit code is 2. | A new test in `test_prereq.py` with a bad byte and a marker word in `measure/gates.json`. The marker is not in stdout or stderr. The name test still passes. |
| N4 | `tests/dsh/test-registry.sh` starts no `basename` process in its loops and ends in less than 60 s. It prints the same result lines. | The time of one run and its output, before and after the fix. One run on `25a04b9` took 680 s. |

## Folder lists

A list is a value that `:` or `,` splits into items. An item names a folder in the same way as a whole value. Remove a test id (`::name`) or a line number first. An empty item names nothing.

In two cases the items name files only, as today:

- The value of a name option. The name options are `--test-name-pattern`, `--test-skip-pattern`, `--testNamePattern`, `--grep`, `--grep-invert`, and `--fgrep`. Both `--name=value` and `--name value` count.
- A script name, such as `test:unit`. It is a word with `:` and no `,`. It does not start with `-`, and it does not follow an option that has no `=`.

The gate refuses some commands that it accepts today. Examples are a short name option such as `-g unit,tests`, and `npm run --silent test:unit` when `test/` holds the excluded file. The person then names each test file, or writes the long option or `npm run test:unit`.

A script name that follows no option stays accepted also when a runner reads it as a path list. The test `test_a_script_name_with_a_colon_names_no_folder` requires this.

## Recursive globs

These rules apply to a glob with `**` that the current match does not refuse. The literal head is the part before the first wildcard. The gate reads each folder under the literal head and does not follow a link during that read.

The gate refuses the glob in each of these cases:

- A link leads to the excluded file, or to a folder that holds it, and the last part of the glob can match a name on the path from that link to the file. The link name, each folder name below it, and the file name are such names. So a glob that selects a folder that holds the file is refused, such as `al*/**/unit`.
- A link leads to a folder that holds a second link. The gate does not follow it.
- A `..` follows the first wildcard.
- The gate cannot read a folder that it must read.

A `**` glob with no such case still passes, such as `src/**/*.test.js` with no link under `src`. A `**` glob from the root of a repository with linked packages can be refused. The person then starts the glob in a folder, or names each test file.

## Closed without a code change

- N1, the disk search outside the repository: the search lists names only. It reads no file content, runs nothing, and changes no verdict. The word comes from the gate command of the person who runs the gate. A rule that stops at the repository edge passes `../<repo>/tests/*.test.js`, which the gate refuses today. The gate review card closed the `..` case (B2) for the same reason.
- N2, `RA_TMP_FALLBACK=.`: the value names the folder of the caller, and the gate does what it says. The gate review card requires this for each relative value (F13). A refusal of `.` refuses a value that the installed code accepts. The gate deletes nothing in that folder. Proof: `test_a_relative_tmpdir_fallback_is_under_the_folder_of_the_caller`.

## Out of scope

- A glob with mixed parts through a symbolic link in its literal head. The card `measure_final_review_followups_20261224` holds it.
- A verdict line in the role gate for a name or a file that is not UTF-8.

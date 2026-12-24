# Spec: Follow-ups of the gate exclude check

## Overview

Close the eight open findings of the gate follow-up reviews (Review A run 16025 and Review B run 16027 of `b27a633`). Each finding gets a fix, or a close with its reason. A fix must not refuse a command that the installed code accepts, unless that command can give the excluded file to the runner.

L1 is the link finding. It has no ID in the reviews. It comes from the "Out of scope" list of the gate review card.

The reproducers below ran on `d872b55` on 2026-12-24.

## Requirements

| Item | What must be true | Proof |
|---|---|---|
| L1, the `..` part | With `bridge/jump` linked to `../tests/unit`, `--exclude tests/drop.test.js` refuses `bridg*/jump/../*.test.js`. A glob with a `..` that does not reach the excluded file still passes. | A new test in `test_role_gate_heavy_run.py` that fails before the fix. Today the gate passes the command, and `sh` and `bash` expand it to `bridge/jump/../drop.test.js`. |
| F4 | The test of a name that is not UTF-8 fails when stderr holds a traceback. | `test_prereq.py` reads stderr. The test fails with a temporary handler that prints a traceback. Today the test drops stderr. |
| F5 | The comments in `mods/measure-guard/tests/heavy-run.test.ts` do not say that `heavyRunDecision` is absent. | A search of the comments, and `claude plugin test mods/measure-guard` for that file. |
| N3 | The `not UTF-8` verdict is true for a name and for file content. Its `Fix:` text names both causes. The last line starts with `PREREQ FAIL:`, and the exit code is 2. | A new test in `test_prereq.py` with such a byte in `measure/gates.json`. Today the `Fix:` text asks only for a UTF-8 name. |
| N4 | `tests/dsh/test-registry.sh` starts no `basename` process in its loops and ends in less than 60 s. It prints the same result lines. | The time of one run before and after the fix, and the output of both runs. |

## Closed without a code change

- F2, a folder inside a colon or comma list: the gate cannot tell which option takes paths. `--test-name-pattern=unit:tests` holds test names. A rule that refuses a folder in a list refuses that command, which the installed code accepts. A rule for a list with a URL has the same fault. So `--files=tests:other` and `--files=https://example.invalid,tests` still pass the gate. Proof: `test_a_list_in_a_node_name_filter_names_no_folder` holds the accepted command.
- L1, the `**` part: the gate reads a `**` one folder deep when the glob reaches the link after its first glob character. `sh` and `bash` without `globstar` read it in the same way. When nothing matches, the runner gets the word as written. `node --test` of Node 24.19.0 ran no test for `al*/**/far.test.js` through a link. Only a runner whose own glob follows links under `**` can select the file. A fix needs a walk through each link of the tree, and links can lead into large trees.
- N1, the disk search outside the repository: the search lists names only. It reads no file content, runs nothing, and changes no verdict. The word comes from the gate command of the person who runs the gate. A rule that stops at the repository edge passes `../<repo>/tests/*.test.js`, which the gate refuses today. The gate review card closed the `..` case (B2) for the same reason.
- N2, `RA_TMP_FALLBACK=.`: the value names the folder of the caller, and the gate does what it says. The gate review card requires this for each relative value (F13). A refusal of `.` refuses a value that the installed code accepts. The gate deletes nothing in that folder. Proof: `test_a_relative_tmpdir_fallback_is_under_the_folder_of_the_caller`.

## Out of scope

- A glob with mixed parts through a leading symbolic link. The card `measure_final_review_followups_20261224` holds it.
- A verdict line in the role gate for a name or a file that is not UTF-8.

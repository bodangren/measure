# Spec: Follow-ups of the final reviews

## Overview

Close three gaps in the check scripts, and remove the old worktrees. All three gaps are live at `9cf2e28`. The reproducers ran on that commit on 2026-12-24.

## Requirements

| Item | What must be true | Today at `9cf2e28` |
|---|---|---|
| G1 | A glob through a leading link matches one folder at a time. The rules are in "Link globs". | With `alias` linked to `tests`, the gate accepts `alias/**/unit/**/drop.test.js`, and `bash` selects `alias/unit/a/drop.test.js`. With `al2` linked to `target`, the gate refuses `al2/*/unit/**/drop.test.js`, and `bash` does not select `target/a/b/unit/c/drop.test.js`. |
| S1 | A bare sign-in call and a session cookie write give lane full. The rules are in "Sign-in shapes". | `login()` and `cookies().set("session", token)` read as no sign-in code. |
| D1 | An untracked executable, link, or folder under `measure/` is a dirty tree. The gate's own close result is the one exception. The rules are in "Untracked files under measure/". | `clean_outside_measure` is true with an untracked `measure/runs/x/run.sh` that has the execute bit. |
| C1 | The worktrees and merged branches that the plan names are gone. `git branch --contains 3be6e75` prints `kept/d-15584-b` before and after the removal. | No branch holds `3be6e75`. See the dry run in the plan. |

Each of G1, S1, and D1 has a test that fails before the fix.

## Link globs

A link glob is a glob whose literal first folders go through a symbolic link. `linked_match` reads it.

First, the gate expands each brace list that has a `,`, also a nested list and a list that holds `/`. It reads each result as its own glob, or as a path when the result has no wildcard. Other braces read as `*`, as today. After the link:

- A whole part `**` covers zero or more folders.
- Each other part covers exactly one name. A `*` does not cross `/`.

Refused, with the reason `would still pick up the file`:

- `alias/**/unit/**/drop.test.js` with `--exclude tests/unit/a/drop.test.js`.
- `al2/**/unit/{a/drop,b}.test.js` with `--exclude target/q/unit/a/drop.test.js`. The gate refuses it today.
- `al2/{x/plugi?,y/close*}.test.js` with `--exclude target/y/closeout.test.js`. `bash` selects the file, and the gate accepts it today.
- `alias/{zz,{unit/a,yy}}/drop.test.js` with `--exclude tests/unit/a/drop.test.js`. `bash` selects the file, and the gate accepts it today.

Accepted:

- `al2/*/unit/**/drop.test.js` with `--exclude target/a/b/unit/c/drop.test.js`. The command names the excluded file and a second test file.
- `al2/{x/plugi?,y/goa?}.test.js` with `--exclude target/y/closeout.test.js`. `bash` selects only `plugin.test.js` and `goal.test.js`. The gate accepts it today.
- A link glob that does not reach the excluded file, such as a one-level `link/*.test.js` and a deep file.
- Each command that the tests of `test_role_gate_heavy_run.py` accept today.
- Each command without `--exclude`. This code does not run for it, so the commands of `measure/gates.json` stay as they are.

## Sign-in shapes

`measure_lanes.py` reads these as sign-in code, so the file gives lane full:

- A bare call `login(` or `logIn(`. No `.`, letter, digit, `_`, or `$` stands before the name.
- A `set` on `cookies`, `cookies()`, `(await cookies())`, or `cookieStore` whose cookie name holds `session`, `token`, or `auth`. The name is a string, a constant such as `SESSION_COOKIE`, or the `name:` of an object.

These stay as today, with no sign-in code:

- `client.login()`, `onLogin()`, `handleLogin()`, and `const login = 1`.
- `cookies().set("theme", "dark")` and `params.set("session", id)`.

The rules for documents, test files, and this rules file do not change.

## Untracked files under measure/

`clean_outside_measure` is false when `git status` shows one of these untracked entries under `measure/`:

- A regular file with an execute bit on disk. `core.fileMode` does not change this rule, because a gate command selects a file by that bit.
- A symbolic link.
- A folder, such as a nested repository. The gate cannot see the files in it.

A tracked executable or link already counts as code.

With a false result, the machine checks and close-on-green refuse a dirty tree. The `PROJECT_TESTS` pass is not reused or recorded. So after a recorded pass, a new untracked executable under `measure/runs/` makes the tests run again, also with `core.fileMode` false.

Accepted as a clean tree:

- An untracked plain record file with no execute bit, such as a result `.json`, `.log`, or `.md` file.
- A tracked and unchanged executable or link under `measure/`, such as the scripts in `measure/archive/`.
- An ignored file.

### The gate's own close result

Some file systems show the close result as executable. It stays clean there in each command that reads the tree, and only that file:

- `write_close_result` records the path and a hash of the bytes in the git common folder, as the `PROJECT_TESTS` records do.
- `clean_outside_measure` accepts an untracked regular file when its path and its bytes match a record.
- A changed close result, a link at its path, and a file that the gate did not write stay dirty, also with the name of a close result.
- When the record cannot be written, the file stays dirty, and the gate removes it as for a changed tree.

A test gives the close result the execute bit. The next acceptance command at the same HEAD reads a clean tree. A changed close result and a second executable read as dirty.

On such a file system, commit the other records before the gate runs.

## Overlap

The branch of `measure_machine_checks_followups_20261223` also changes `measure_interphase_checks.py`, in `project_tests_feedback` only. It does not change `linked_match`, `clean_outside_measure`, or `measure_lanes.py`. D1 also changes `write_close_result` in `measure_prereq.py`. That branch changes other functions of the file. It changes `test_prereq.py` and `test_project_tests_reuse.py`. Merge `main` into this branch after that merge, and run both files again.

## Out of scope

- `(await cookies()).delete("session")`, the sign-out form of the same cookie API.
- Brace lists in a glob that goes through no link. They read as today.

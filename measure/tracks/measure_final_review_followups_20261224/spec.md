# Spec: Follow-ups of the final reviews

## Overview

Close three gaps in the check scripts, and remove the old worktrees. All three gaps are live at `9cf2e28`. The reproducers ran on that commit on 2026-12-24.

## Requirements

| Item | What must be true | Today at `9cf2e28` |
|---|---|---|
| G1 | A glob through a leading link matches one folder at a time. The rules are in "Link globs". | With `alias` linked to `tests`, the gate accepts `alias/**/unit/**/drop.test.js`, and `bash` selects `alias/unit/a/drop.test.js`. With `al2` linked to `target`, the gate refuses `al2/*/unit/**/drop.test.js`, and `bash` does not select `target/a/b/unit/c/drop.test.js`. |
| S1 | A bare sign-in call and a session cookie write give lane full. The rules are in "Sign-in shapes". | `login()` and `cookies().set("session", token)` read as no sign-in code. |
| D1 | An untracked executable or link under `measure/` is a dirty tree. The rules are in "Untracked files under measure/". | `clean_outside_measure` is true with an untracked `measure/runs/x/run.sh` that has the execute bit. |
| C1 | The worktrees and merged branches that the plan names are gone. | See the dry run in the plan. |

Each of G1, S1, and D1 has a test that fails before the fix.

## Link globs

A link glob is a glob whose literal first folders go through a symbolic link. `linked_match` reads it. After the link:

- A whole part `**` covers zero or more folders.
- Each other part covers exactly one name. A `*` does not cross `/`.

Refused, with the reason `would still pick up the file`:

- `alias/**/unit/**/drop.test.js` with `--exclude tests/unit/a/drop.test.js`.
- A link glob with a brace group that holds `/`, such as `al2/**/unit/{a/drop,b}.test.js`. The gate cannot read such a list one folder at a time.

Accepted:

- `al2/*/unit/**/drop.test.js` with `--exclude target/a/b/unit/c/drop.test.js`. The command names the excluded file and a second test file.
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

`clean_outside_measure` is false for an untracked file under `measure/` in two cases. The file is a regular file with the owner execute bit, or the file is a symbolic link. A tracked file of these two kinds already counts as code.

With a false result, the machine checks and close-on-green refuse a dirty tree. The `PROJECT_TESTS` pass is not reused or recorded.

Accepted as a clean tree:

- An untracked plain record file, such as a result `.json`, `.log`, or `.md` file.
- The close result that the gate writes, with mode 0644.
- A tracked and unchanged executable or link under `measure/`, such as the scripts in `measure/archive/`.
- An ignored file.
- An untracked executable in a repository with `core.fileMode` false. The execute bit has no meaning there.
- An untracked folder entry, such as a nested repository. It stays as today.

## Overlap

The branch of `measure_machine_checks_followups_20261223` also changes `measure_interphase_checks.py`, in `project_tests_feedback` only. It does not change `linked_match`, `clean_outside_measure`, or `measure_lanes.py`. It changes `test_prereq.py` and `test_project_tests_reuse.py`. Merge `main` into this branch after that merge, and run both files again.

## Out of scope

- `(await cookies()).delete("session")`, the sign-out form of the same cookie API.
- A brace group with `/` in a glob that goes through no link.

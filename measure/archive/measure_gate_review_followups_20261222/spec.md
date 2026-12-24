# Spec: Follow-ups of the gate review

## Overview

Close the open findings of the gate review (PM order, 2026-12-23). Each item is a fix, or a close with the reason why a fix costs more than it returns. None loses data or breaks a user step today.

## Requirements

| Item | Requirement | Proof |
|---|---|---|
| Registry | The tracks registry test accepts two `[~]` tracks and refuses three (PM board rule). | `tests/dsh/test-registry.sh` |
| B1 | `--exclude` refuses a glob that selects the file through a symbolic link before its first glob character. A `**` goes to any depth, a `*` stays in one name, and a `..` follows the link as the shell does. | `test_role_gate_heavy_run.py` |
| B3 | `claude plugin test mods/measure-guard` loads and passes each test file of the mod. | The command, one test file per run |
| F13 | A relative `RA_TMP_FALLBACK` names a folder under the folder of the caller, and the gate command gets its absolute path. | `test_role_gate_heavy_run.py` |
| 15211 (b) | A name that is not UTF-8 stops the prerequisite check with a `PREREQ FAIL:` last line and exit code 2, with no traceback. | `test_prereq.py` |

## Closed without a code change

- A folder inside a colon or comma list, such as `--files=tests:other`: the gate cannot tell which option takes paths. `--test-name-pattern=unit:tests` holds test names, and each runner has its own options. A list of option names would be a guess. The installed rule stays: a list item selects a file, and no folder. So `--files=tests:other` and `--files=https://example.invalid,tests` still pass the gate.
- A1: the review binding reads file modes at the two ends of its range, and `card-type` reads each commit. The two answer different questions. `card-type` asks if the code suite must run. The binding asks if the result still describes the files at HEAD. At HEAD the document is plain and cannot run. A fix needs a history walk for each saved result, and it asks for a new review of a state that does not ship.
- B2: a `..` glob word only lists folder names. It reads no file content, runs nothing, and changes no verdict. The word comes from the gate command of the person who runs the gate. A rule that skips `..` globs would accept `../<repo>/tests/*.js`, which the check refuses today.

## Out of scope

- A link that a glob reaches only after its first glob character keeps the installed rule: `**` reads one folder deep, and a `..` is removed as text.
- A test run of the mod in CI. CI has no Claude Code.
- A verdict line in the role gate for a name that is not UTF-8. It stops with an error today.
- Final acceptance: after the merge. Full suites: the green CI result counts for them (PM, 2026-12-24).

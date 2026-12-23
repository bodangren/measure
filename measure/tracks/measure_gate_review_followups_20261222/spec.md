# Spec: Follow-ups of the gate review

## Overview

Close the open findings of the gate review (PM order, 2026-12-23). Each item is a fix, or a close with the reason why a fix costs more than it returns. None loses data or breaks a user step today.

## Requirements

| Item | Requirement | Proof |
|---|---|---|
| Registry | The tracks registry test accepts two `[~]` tracks and refuses three (PM board rule). | `tests/dsh/test-registry.sh` |
| Lists | `--exclude` refuses a word that selects a folder of the excluded file inside a colon or comma list. A list is an option value, holds a comma, or the item holds a `/`. A bare `name:name` script name still names no folder. A URL names no folder. | `test_role_gate_heavy_run.py` |
| B1 | `--exclude` refuses a glob whose literal first folders pass through a symbolic link, at any depth below the link. | `test_role_gate_heavy_run.py` |
| B3 | `claude plugin test mods/measure-guard` loads and passes each test file of the mod. | The command, one test file per run |
| F13 | A relative `RA_TMP_FALLBACK` names a folder under the folder of the caller, and the gate command gets its absolute path. | `test_role_gate_heavy_run.py` |
| 15211 (b) | A name that is not UTF-8 stops the prerequisite check with a `PREREQ FAIL:` last line and exit code 2, with no traceback. | `test_prereq.py` |

## Closed without a code change

- A1: the review binding reads file modes at the two ends of its range, and `card-type` reads each commit. The two answer different questions. `card-type` asks if the code suite must run. The binding asks if the result still describes the files at HEAD. At HEAD the document is plain and cannot run. A fix needs a history walk for each saved result, and it asks for a new review of a state that does not ship.
- B2: a `..` glob word only lists folder names. It reads no file content, runs nothing, and changes no verdict. The word comes from the gate command of the person who runs the gate. A rule that skips `..` globs would accept `../<repo>/tests/*.js`, which the check refuses today.

## Out of scope

- A list after an option in the next word, as `--files tests:other`, when no item holds a `/`. It looks the same as a script name such as `test:unit`.
- A glob that meets a symbolic link only after its first glob character: `**` still reads one folder deep there.
- A test run of the mod in CI. CI has no Claude Code.
- A verdict line in the role gate for a name that is not UTF-8. It stops with an error today.
- Final acceptance: not before 4 January. Full suites: CI runs them on each push.

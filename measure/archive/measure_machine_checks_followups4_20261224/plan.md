# Plan: Follow-ups of the machine checks, fourth card

Status: done, created 2026-12-24, closed 2026-12-24.

- Paths: skills/measure-orchestrator, tests

Source: split of `measure_machine_checks_followups2_20261224` (PM item,
2026-12-24), and Task 1.3 (review notes of the third card). See
[spec.md](./spec.md). 14 items were checked against main `105c163`: 1 open task
holds 3 items, and 11 items are closed.

## Phase 1: Follow-ups [phase_base_sha: 234189f]

- [x] Task 1.1: A broken result file of a counted head stops the gate, and a file that is not UTF-8 is a broken file (spec C1 to C7). (7811ca3, ec37e3c)
  - Review B F1 (at `27943b0`). Reproduced: a truncated `review-b` file that names the product head refuses the gate at that head. After a records-only commit, the gate gives `PREREQ PASS` and exit 0 with one warning.
  - Review B round 2 N5 and round 1 N8. Reproduced: a side file that is not UTF-8 gives `PREREQ FAIL: not UTF-8` with no file name. `lane` and `closeout` end with `UnicodeDecodeError`, which names no file. The fix is to catch `ValueError` in `load_results`.
  - Review B round 2 N6, the docstring part only (C7).
  - Red evidence (2026-12-24, at `7040694`: the red test file with the production code of `234189f`): `MEASURE_LANE_STATE=/tmp/opencode/mcf4-lanes-red.json bash tests/spec_review_gate/run.sh test_unread_head_prereq.py` -> `Ran 21 tests`, `FAILED (failures=7)`. The 7 failing tests are `test_broken_review_at_counted_head_after_records_commit`, `test_broken_review_at_counted_head_with_other_card_commits`, `test_final_broken_files_at_counted_head_beside_close_record`, `test_invalid_encoding_keeps_its_verdict`, `test_non_utf8_side_file_gives_no_traceback_in_lane_and_closeout`, `test_non_utf8_side_file_keeps_readable_pass`, and `test_unread_results_docstring_states_no_json_object`. The must-stay tests `test_broken_file_at_uncounted_head_does_not_refuse`, `test_acceptance_list_still_blocks_close_on_green`, and `test_non_utf8_final_acceptance_file_keeps_closeout_traceback` pass. No production file changed.
  - Green evidence (2026-12-24, at `ec37e3c`): `bash tests/spec_review_gate/run.sh test_unread_head_prereq.py` -> `Ran 24 tests`, `OK`. Two faults at final acceptance had a failing test at `d554250` first: another card's commit hid a broken file of a counted head, and a standard phase took the lane of the card. The check now uses the phase base and `new_tests` of each phase, as `check_role` does. This replaces "`phase_base` (None at final)" in `test-strategy.md`.

- [x] Merge into main and go live. 9550552
  - Evidence: merge commit 9550552 merges the branch at e7e0623 into main. Live: 2026-12-24 20:23:18 +07.
- [x] Final acceptance, then close. 9550552
  - Evidence: final acceptance passed at 9550552 (run 17016), with PREREQ PASS at the same commit. CI run 51593951146 on 9550552 passed. Closeout run 17031.
  - The green CI result counts for the full suites; no local full suite ran.

## Closed at planning (2026-12-24, checked at `105c163`)

"Reproduced" means a probe in a temporary repository.

- Review B round 2 N6, the refusal: not worth a fix.
  - Reproduced: a list file named `phase-acceptance-findings.json` refuses `--close-on-green`. The line names the file and the fix.
  - None of the 316 role result files in this repository's `measure/runs/` is a list. The refusal fails closed.
- Review A round 2 N1: not worth a fix.
  - `check_role` still returns for `standing` before the warning. No record is lost, and Task 1.1 refuses each broken file of a counted head.
- Review B round 1 N7: not worth a fix.
  - `record_flake` still skips a row with a wrong cell count. The line is advisory, and no gate state changes.
- Review B round 1 N9: fixed for the verdict line.
  - `main` escapes CR and LF in the last line, and the JSON report escapes each name. Other line separators are Review B F3 below.
- Role edits, review B F1 and review A F3, the list size: not worth a fix.
  - No file states the size. The script prints the list, and the role passes the line exactly. No gate reads a size.
- Role edits, review A F2, `subagent_fork`: not worth a fix.
  - `references/dsh.md` still describes the tool and when to use it. The removed words were a test note. No gate reads them.
- Role edits, review A F4, the reason for `--tag`: not worth a fix.
  - `agents/measure-orchestrator.md` still tells the orchestrator to pass `--tag` on each pick and record. Only the reason is absent.
- Role edits, review A F5, the catalog naming scheme: not reproducible.
  - `skills/measure-orchestrator/references/anti-pattern-catalog.md`, "How projects extend this catalog", step 2 states it: "Use a unique A-number (continue from the highest existing entry)".
- Review A N3 (at `d3b529f`), a name that is not UTF-8: not worth a fix.
  - Reproduced: a duel side b name that is not UTF-8 gives exit 2. The line names the file and the fix, and a rename clears it.
  - A narrower rule carries the raw name into more output. The spec states the wider rule.
- Review A N4 (at `d3b529f`), the uncaught `RepoError`: not worth a fix.
  - Reproduced: `lane` and `closeout` end with a traceback and exit 1. The last line names the file and the fix. No pass results.
- Review B F3 (at `27943b0`), other line separators: not worth a fix, because only a deliberate file name hits it.
  - Reproduced: a U+2028 in a name starts a new line for a reader that uses `splitlines`. The exit code stays 1.

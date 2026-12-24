# Plan: Follow-ups of the machine checks, third card

Status: done, created 2026-12-24, closed 2026-12-24.

- Paths: skills/measure-orchestrator, tests

Source: split of `measure_machine_checks_followups2_20261224` (PM item, 2026-12-24),
and Task 1.3 (review A F2 at `797c2ae`). See [spec.md](./spec.md). 11 items were
checked against main `524565b`: 1 open task, 10 items closed.

## Phase 1: Follow-ups [phase_base_sha: 6b799b0]

- [x] Task 1.1: A broken result file that names HEAD stops the gate (spec C1 to C5). 5d11821
  - Red at `6b799b0`: `bash tests/spec_review_gate/run.sh test_unread_head_prereq.py` exited 1. The runner ran 12 tests.
  - Eleven cases returned `PREREQ PASS` and exit 0 instead of a refusal. They cover required, optional, standing, final, and close-on-green paths.
  - All four control tests passed. Green must also check the comment in C5.
  - Green at `5d11821`: `bash tests/spec_review_gate/run.sh test_unread_head_prereq.py` exited 0 (12 tests). `test_prereq.py` exited 0 (107 tests). `test_close_on_green.py` exited 0 (35 tests). `test_git_names.py` exited 0 (3 tests). `test_lanes.py` exited 0 (88 tests). The comment in `check_role` (C5) names the unreadable files that stay in the warning.
  - Review fixes at `b9e9fb7`: Review A F1 uses the C5 comment text. Review B F4 gives a `PREREQ FAIL` line with exit 2 for a non-UTF-8 result file name. `test_unread_head_name.py` exited 0 (1 test). `test_unread_head_prereq.py` exited 0 (12 tests). `test_prereq.py` exited 0 (107 tests). `test_close_on_green.py` exited 0 (35 tests).
  - Review B round 2 N1. Reproduced at `524565b`: a truncated `review-b` file with `status: fail` that names HEAD, beside a readable pass, gives `PREREQ PASS` with one warning in the JSON.
  - Review B round 2 N3, the part that names HEAD. Reproduced at `524565b`: the same file beside a `standing` pass gives `PREREQ PASS` with no warning.

- [x] Merge into main and go live. 415faf0
  - Evidence: merge commit 415faf0 merges the branch at 9ec5265 into main. Live: 2026-12-24 18:33:34 +07.
- [x] Final acceptance, then close. 415faf0
  - Evidence: final acceptance passed at 415faf0 (run 16916), with PREREQ PASS at the same commit. CI run 51576259275 on 415faf0 passed. Closeout run 16923.
  - The green CI result counts for the full suites; no local full suite ran.

## Closed at planning (2026-12-24, checked at `524565b`)

Functions are in `skills/measure-orchestrator/scripts/`. "Reproduced" means a probe in a temporary repository.

- Close-on-green limit, closeout: not worth a fix, because a fix refuses valid past records.
  - `final_acceptance_feedback` still accepts each passing `final-acceptance-*.json` without its commit.
  - The tried check refused 33 of 107 past closeouts. After the archive, no path runs the final acceptance again.
  - The role text holds the check: `agents/measure-closeout.md` tells closeout to confirm that `audited_head_sha` equals the HEAD before closeout.
- Close-on-green limit, exclusions: not worth a fix, because only a deliberate edit hits it.
  - `left_out` still compares each command with `measure/gates.json`, and reads `PYTEST_ADDOPTS` and `NODE_OPTIONS`.
  - A person must write the exclusion into another variable, or cut a gate that only the environment gives. `gate_run_paths` counts a changed wrapper script as a gate setting.
- Close-on-green limit, gate scripts: not worth a fix, because only a deliberate edit hits it.
  - `gate_run_paths` still does not see a name that a variable or a glob builds.
  - The unearned close needs a repair that weakens such a script, and an acceptor that names it as a repair file.
- Close-on-green limit, findings: not worth a fix.
  - Reproduced: a second finding that is no gate failure, but names `PROJECT_TESTS`, closes on green.
  - The acceptor must also write `criteria_all_pass: true`, which contradicts that finding. `agents/measure-final-acceptance.md` permits the form only when each criterion passes.
  - The script cannot read the meaning of a finding. A form rule refuses honest findings, and one line with two faults still passes it.
- Flake rule reach: not worth a fix.
  - `cmd_role_gate` still has no flake rule. The gate then fails and gives no unearned pass.
  - The role gate is a script: a second run costs no model run. After the flake rule of the prerequisite check, `project_tests_feedback` reuses the recorded pass while only `measure/` changes.
- Item 15, Close-on-green N2, and Review B round 2 N4 (one fault): not worth a fix, because only a deliberate edit hits it.
  - Reproduced: a dead link at a result name ends `load_results` with `FileNotFoundError` and exit 1. No gate passes.
  - A person must make the link. The reader of closeout (`final_acceptance_feedback`) needs the same change, as round 2 showed.
- Review B round 2 N2: not worth a fix.
  - The script prints the whole JSON, which holds `warnings`. After Task 1.1, no warning is about a file that names HEAD.
- Review B round 2 N3, the part for a different head: not worth a fix.
  - Such a file decides nothing for the head under check. Spec C5 corrects the comment.
- Task 1.3 (review A F2 at `797c2ae`): not worth a fix, because the refusal is correct.
  - Reproduced: two branches close one phase acceptance each, and after the merge `--close-on-green` refuses.
  - No acceptance read the merged code. One acceptance run completes the step.

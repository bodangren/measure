# Plan: Follow-ups of the gate exclude check

Status: done, created 2026-12-23, closed 2026-12-24.

- Paths: skills/measure-orchestrator/scripts/measure_interphase_checks.py, skills/measure-orchestrator/scripts/measure_prereq.py, tests/spec_review_gate/test_role_gate_heavy_run.py, tests/spec_review_gate/test_prereq.py, tests/dsh/test-registry.sh, mods/measure-guard/tests/heavy-run.test.ts, measure/tracks.md, measure/tracks/measure_gate_list_followups_20261223

Source: Review A run 16025 and Review B run 16027 of `b27a633`. `spec.md` states what must be true for each finding, and its proof.

The folder case of the recursive-glob rule was added after the second spec review (run 16652, F4). No third spec review runs: Review A and final acceptance check it.

## Phase 1: Follow-ups [phase_base_sha: 9e89373]

- Carried review-a at 32f81f4: measure_gate_exclude_split_args_20261224 (no access, data, or user-step fault)
- Carried review-b at 8a6d7a6: measure_gate_exclude_split_args_20261224 (no access, data, or user-step fault)
- [x] F2: `--exclude` refuses a list item that names a folder that holds the excluded file. Name filters and script names stay accepted (`spec.md`, "Folder lists"). Write the failing tests first. (8a4e89b)
  - Red: new tests in `tests/spec_review_gate/test_role_gate_heavy_run.py`. The gate accepts the six folder-list forms and `npm run --silent test:unit` today. The name-option, script-name, and empty-item acceptance tests pass.
  - Green: 8a4e89b. `python3 tests/spec_review_gate/test_role_gate_heavy_run.py` exits 0 with 42 tests.
  - Review A 63228cb, F1 to F3: febbf1e. An option and a list mean what they mean in the arguments of the command that runs. `test_role_gate_heavy_run.py` exits 0 with 45 tests.
- [x] L1: `--exclude` reads a `..` after a glob part as the shell does, and refuses a `**` glob that it cannot prove, also one that can select a folder that holds the excluded file (`spec.md`, "Recursive globs"). Write the failing tests first. (8a4e89b)
  - Red: `python3 tests/spec_review_gate/test_role_gate_heavy_run.py` exits 1 with 13 failures. Six L1 refusal tests fail: `bridg*/jump/../*.test.js`, `al*/**/far.test.js`, `al*/**/unit`, `bridge/*/../**/*.test.js`, the second link, and the unreadable folder. The safe recursive glob and non-reaching `..` tests pass.
  - Green: 8a4e89b. The same command exits 0 with 42 tests.
  - Review A 63228cb, F4: febbf1e. The unreadable-folder test uses a name that is too long, so it does not depend on permission bits.
- [x] F4, F5, and N3: the UTF-8 test reads stderr, the test comments are true, and the `not UTF-8` verdict prints no byte of a bad file. (8a4e89b)
  - Red: `python3 tests/spec_review_gate/test_prereq.py` exits 1 with 5 failures in 102 tests. The name `Fix:` omits content, the invalid `measure/gates.json` leaks `BAD_CONTENT_MARKER_7319`, and the stale heavy-run comments claim the matcher is absent.
  - F4 breakage proof: a temporary traceback handler makes the name test fail on stderr; without the traceback it passes. `claude plugin test mods/measure-guard` exits 0 with 193 passes.
  - Green: 8a4e89b. `python3 tests/spec_review_gate/test_prereq.py` exits 0 with 102 tests. `claude plugin test mods/measure-guard` exits 0 with 193 passes.
- [x] N4: `tests/dsh/test-registry.sh` starts no `basename` process in its loops and ends in less than 60 s. (8a4e89b)
  - Red: `bash tests/dsh/test-registry.sh` exits 1 in 2 s. The fixture lines pass and the check reports 328 `basename` processes. The baseline copy with the real registry timed out at 60 s (exit 124, elapsed 60 s).
  - Green: 8a4e89b. `bash tests/dsh/test-registry.sh` exits 0 in 18 s. Before the fix (`9e89373` copy, same registry) it exits 0 in 621 s. The output of the two runs is the same.
- [x] N1 and N2: close with no code change. (25a04b9)
  - Evidence: `spec.md`, section "Closed without a code change".
- [x] Merge into main and go live. — 8a6d7a6
  - Evidence: merge commit 8a6d7a6; live on 2026-12-24 16:00:58 +07.
- [x] Final acceptance, then close. — 9cf2e28
  - Evidence: final acceptance passed at 9cf2e28 (run 16755); CI run 51555422152 success on the same commit; closeout run 16761.
  - The green CI result counts for the full suites; no local full suite ran.

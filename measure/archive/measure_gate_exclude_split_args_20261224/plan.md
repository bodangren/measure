# Plan: Split command arguments in the gate exclude check

Status: done, started 2026-12-24, closed 2026-12-24.

- Paths: skills/measure-orchestrator/scripts/measure_interphase_checks.py, tests/spec_review_gate/test_role_gate_heavy_run.py

Source: Review A of `32f81f4` (F5) and Review B of `8a6d7a6` (B1, N1), carried from `measure_gate_list_followups_20261223` after its round limit.

F5 and N1 closed without a code change on 2026-12-24. `spec.md` holds the reasons and the evidence.

## Phase 1: Follow-ups [phase_base_sha: 600bd38e8b4bf0c3b08f7ab46855cb475f579789]

- [x] Nested braces: `--exclude` gives a nested brace list the same verdict as a flat list (`spec.md`, item 1). Write the failing test first. f11bb8ca
  - Fix (f11bb8ca): Keep recursive globs and earlier refusals. All 59 tests passed. Of 2,880 generated words, 306 lost refusals before the fix and none after.
  - Red: `MEASURE_LANE_STATE=/tmp/opencode/red-exsplit-lanes.json bash tests/spec_review_gate/run.sh test_role_gate_heavy_run.py` exited 1. `test_nested_brace_list_that_selects_the_file_is_refused` failed for `tests/unit/a/{keep,{drop,x}}.test.js`, `tests/unit/{b,{a,c}}/drop.test.js`, and `tests/unit/a/{{drop,x},keep}.test.js`: the gate returned exit 0 and `PASS: jr-green gate passed` where refusal `would still pick up the file` is required. Flat `tests/unit/a/{keep,drop}.test.js` stayed refused; `src/{a,{b,c}}/*.test.js` stayed as written.
  - Green: `brace_stars` reads a nested list as one `*`, in one pass. A nest with no `,`, such as `{{.Name}}`, reads as before.
- [x] B1: `--exclude` refuses a `**` glob whose head holds the repository when it can select the excluded file (`spec.md`, item 2). Write the failing test first. f11bb8ca
  - Red: the same command exited 1. `test_recursive_glob_with_literal_head_outside_repo_is_refused` failed for `../**/*.test.js`, `../**/g_b.test.js`, `tests/../../**/*.test.js`, and `<parent>/**/*.test.js`: the gate returned exit 0 and `PASS: jr-green gate passed` where refusal `would still pick up the file` is required. `src/**/*.test.js`, `<repo>/src/**/*.test.js`, `../shared/**/*.test.js`, and `../**/*.spec.js` passed.
  - Green: `unproven_recursive` applies the name rule to a head above the repository, with no folder read.
  - Evidence: `test_role_gate_heavy_run.py` ran 58 tests, OK. The 24 test files that name the checker each exited 0, before and after the merge of `main` at `59f0f2e` (merge `18ab7d6`).

## Closeout

- Merges: `1c080f9a` (split args branch `67ee243` into `main`), `9af8d566` (nested glob regression fix `ed158d7` into `main`).
- Live time: 2026-12-24 23:45:51 +07.
- Final acceptance runs: `17161` failed on a regression, `17179` passed at `9af8d566`.
- CI: run `51627728183`, success, on `9af8d566`.
- Acceptance note N1: `plan.md` recorded 2,880 generated words and 306 lost refusals before the fix with no stored generator or output in `measure/runs/`. The substantive claims hold: 59 tests pass, and run 17179 found 0 lost refusals from `600bd38` to `9af8d566` over 6,638 generated words while `1c080f9` lost 13 on the same set.
- Acceptance note N2: the Green line said `brace_stars` reads a nested list as one `*`. The fix at `f11bb8ca` keeps `**` when a nested list contains it. The prose is stale, not false about the earlier commit `c9ee13f`.

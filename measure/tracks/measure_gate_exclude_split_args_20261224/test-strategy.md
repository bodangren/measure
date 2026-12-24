# Test Strategy: Split command arguments in the gate exclude check

Status: current revision, Phase 1 only. Risk: medium (gate verdict change; fail-closed boundary).
Write scope: `skills/measure-orchestrator/scripts/measure_interphase_checks.py`, `tests/spec_review_gate/test_role_gate_heavy_run.py`.

## Existing tests and commands

- Existing file: `tests/spec_review_gate/test_role_gate_heavy_run.py` (unittest; temp git repo, fake wrapper, real checker subprocess).
- One file: `cd <worktree> && bash tests/spec_review_gate/run.sh test_role_gate_heavy_run.py`
- One case: `cd <worktree> && python3 -m unittest discover -s tests/spec_review_gate -p test_role_gate_heavy_run.py -k <test_name>`
- Ordinary commands that must keep passing: `test_one_exclude_leaves_the_file_out`, `test_a_name_option_value_is_not_removed`, `test_text_inside_an_argument_is_not_a_command`, `test_a_recursive_glob_with_no_link_under_its_literal_head_still_passes`, `test_realistic_brace_lists_still_pass`, `test_exclude_keeps_every_other_word_as_written`.
- No full suites on this machine. Run only the one file or one case; never the aggregate `tests/spec_review_gate` run.

## Phase 1: Follow-ups

- Red F5: new case `test_name_option_inside_a_split_argument_is_not_refused`. `env -S 'node --test --test-name-pattern unit,tests' tests/keep.test.js tests/drop.test.js` and quoted `make` `NODE_TEST_ARGS="--test-name-pattern unit,tests"` must pass with `--exclude tests/drop.test.js`; wrapper log proves only the kept file. Literal lists (`--files="other --grep near,tests"`, `-c "other,test group"`) stay refused.
- Red B1: new case `test_recursive_glob_with_literal_head_outside_repo_is_refused`. With `--exclude tests/g_b.test.js`, refuse `../**/*.test.js`, `../**/g_b.test.js`, `tests/../../**/*.test.js`, and `<parent-abs>/**/*.test.js`; `src/**/*.test.js` still passes.
- Red N1: new timing case on a 20,000-item `:`/`,` argument with **labeled integer milliseconds** from live subprocess; threshold 500 ms. Green lowers time, or records measured ms and why accepted.
- Red nested braces: new case `test_nested_brace_list_that_selects_the_file_is_refused`. With `--exclude tests/unit/a/drop.test.js`, refuse `tests/unit/a/{keep,{drop,x}}.test.js`; flat `{keep,drop}.test.js` stays refused; non-selecting nested lists may follow parity.
- Falsifier for each red case: current checker must return exit 0 where refusal is required, or 20k timing must exceed 500 ms. A test that cannot fail before the fix is rejected; assert exit code, exact refusal/pass text, no Traceback, and wrapper `-c` log.
- Green gate: targeted file exits 0, including all pre-existing cases; `git diff` touches only the two write-scope files.
- Closeout gate: rerun targeted file after final commit; N1 threshold or recorded acceptance is in plan evidence; plan and log have no unproven claims.

## Fixtures, contracts, and gates

- Fixtures: temp repo with `tests/g_a.test.js`, `tests/g_b.test.js`, `keep`/`drop` files, plus absolute parent fixture for B1. Real checker subprocess is live behavior; no mock of the checker. Wrapper log is required to prove the rewritten command.
- Live-behavior proof: subprocess exit code, stdout verdict, and wrapper log. Spec/plan/strategy text is artifact only and is not behavior proof.
- Guardrails: no other argument becomes a command; literal lists stay refused; safe `src/**/*.test.js` passes; no new folder reads; command words remain unchanged except the excluded file. Changed-contract risk: refusal message and preserved command string.
- Intentionally-red aggregate handling: new cases fail during Red while old cases pass. Do not run, weaken, or claim the aggregate suite; use one-file or `-k` until Green.
- Reviews: security review yes (fail-closed gate boundary); UX/API review no (CLI only); adversarial testing yes (crafted split args, globs, braces, timing); browser review no.
- `phase_base_sha`: after committing this strategy file, orchestrator captures `git rev-parse HEAD` in the worktree as the immutable `phase_base_sha`. No pre-strategy SHA is embedded here.
- Anti-pattern coverage (Phase 1): A2 N/A (no publish/consent surface); A3 labeled-integer parse for N1 ms; A4 pass requires real exit 0 plus wrapper log or refusal text; A5/A6 cite only actual command results; A7 no English-word filter; A9 archive-first track path resolution if cited; A10/A11 no generated/doc claims changed; A1/A8 retired.

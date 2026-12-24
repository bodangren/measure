# Spec: Split command arguments in the gate exclude check

## Overview

The card carries four items from `measure_gate_list_followups_20261223`. Each item was run against `main` at `d935a3df` on 2026-12-24, with `sh`, `bash`, and Node 24.

Two items stay open. In each one the gate accepts `--exclude`, keeps a pattern that selects the excluded file, and Node runs that file. Two items close without a code change.

The script is `skills/measure-orchestrator/scripts/measure_interphase_checks.py`. The tests are in `tests/spec_review_gate/test_role_gate_heavy_run.py`.

## Item 1: nested braces

With no symbolic link, `brace_values` reads only the inner brace of a nested list as `*`. The matcher reads the outer brace as text.

`--exclude tests/unit/a/drop.test.js` passes today with these patterns, and Node runs the excluded file:

- `tests/unit/a/{keep,{drop,x}}.test.js`
- `tests/unit/{b,{a,c}}/drop.test.js`

### What must be true

A nested brace list with no link gets the same verdict as a flat list.

| Command also names the excluded file, plus | Verdict |
|---|---|
| `tests/unit/a/{keep,{drop,x}}.test.js` | refused: `would still pick up the file` |
| `tests/unit/{b,{a,c}}/drop.test.js` | refused |
| `tests/unit/a/{{drop,x},keep}.test.js` | refused |
| `src/{a,{b,c}}/*.test.js` | passes, and the pattern stays as written |

The test `test_brace_lists_with_no_link_have_no_bound` and the test `test_realistic_brace_lists_still_pass` still pass.

## Item 2: a `**` glob whose head holds the repository (B1)

The literal head of a glob is the part before the first wildcard. A head can leave the repository through `..` or an absolute path and name a folder that holds the repository.

`--exclude tests/g_b.test.js` passes today with these patterns, and Node runs the excluded file:

- `../**/*.test.js`
- `../**/g_b.test.js`
- `tests/../../**/*.test.js`
- `<absolute path of the parent of the repository>/**/*.test.js`

### What must be true

The gate refuses a `**` glob when both of these are true:

- The real folder of the literal head is above the repository.
- The last part of the glob can match a name on the path from that folder to the excluded file.

This is the name rule that the gate applies to a link today.

These commands stay accepted:

| Pattern | Reason |
|---|---|
| `src/**/*.test.js` | the head is in the repository |
| `<absolute path of the repository>/src/**/*.test.js` | the head is in the repository |
| `../shared/**/*.test.js`, a sibling folder with no link | the head does not hold the repository |
| `../**/*.spec.js`, when the excluded file is `.test.js` | the last part matches no name on the path |

The gate reads no more folders than it reads today.

## Closed without a code change

### F5: a name option inside a split argument

Reproduced. The gate refuses `env -S 'node --test --test-name-pattern unit,tests' ...` with `--exclude tests/drop.test.js`. A quoted `make` variable gives the same verdict.

Not worth a fix:

- The gate refuses, so no gate passes unearned and no record is lost.
- The fault needs three things together. The name option is inside a quoted argument, its value is a `:` or `,` list, and an item names a folder that holds the excluded file. The same command with `--test-name-pattern unit` passes.
- The same command without `env -S` passes, so the person has a direct way round.
- A fix makes the gate read text inside an argument as a command. The rule of the gate is that it does not, and `test_text_inside_an_argument_is_not_a_command` protects that rule. A wrong reading there lets an excluded file run.

### N1: time of a long list

Measured on 2026-12-24 on a loaded computer (load 11, 12 CPUs). A list with `,` or `:` took these times:

| Items | Time |
|---|---|
| 1,000 | 0.11 s to 0.12 s |
| 5,000 | 0.57 s to 0.72 s |
| 20,000 | 2.47 s to 2.69 s |

The time is accepted. A gate command does not hold thousands of list items, the verdict is correct, and a test suite takes longer than this check.

## Out of scope

- A new reading of quoted command text (see F5).
- A change to the guard adapters. No item here touches a file of `measure_machine_checks_followups5_20261224`.

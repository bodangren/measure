# Spec: Split command arguments in the gate exclude check

## Overview

Carried finding F5 [Blocker] of Review A at `32f81f4`, from `measure_gate_list_followups_20261223` after its round limit. `env -S` splits one quoted argument into a command and its options. The exclude check reads that argument as one argument, so it does not see the name option inside it.

The finding holds no access, data, or user-step fault. The gate refuses on the safe side, and the same command without `env -S` passes.

## The command

```
env -S 'node --test --test-name-pattern unit,tests' tests/keep.test.js tests/drop.test.js
```

The gate runs it with `--exclude tests/drop.test.js`.

| Gate | Behavior |
|---|---|
| Installed (also `63228cb`) | It passes, and it runs only `tests/keep.test.js`. |
| New (`32f81f4`) | It exits 1 before the wrapper starts: `a word of the command would still pick up the file`. |

A quoted `make` variable is the same class: `NODE_TEST_ARGS="--test-name-pattern unit,tests"`. The installed gate runs only the retained test, and the new gate refuses it.

## Unmet criterion

`measure/archive/measure_gate_list_followups_20261223/spec.md`, "Folder lists": the value of a name option names files only, and both `--name=value` and `--name value` count. The gate does not keep this for a name option inside a `-S` or `--split-string` argument of `env`, or inside a quoted `make` variable.

## What must stay

The gate reads no other argument as a command. It still refuses `--files="other --grep near,tests"` and `-c "other,test group"`.

## B1: a recursive glob whose head leaves the repository

Carried finding B1 of Review B at `8a6d7a6`, from `measure_gate_list_followups_20261223` after its round limit. It is a gap in the `--exclude` check.

The literal head of a `**` glob can leave the repository through `..` or an absolute path. The gate then accepts the glob, and the runner can run the excluded test. Examples, with `--exclude tests/g_b.test.js`:

- `../**/*.test.js`
- `../**/g_b.test.js`
- `tests/../../**/*.test.js`
- an absolute path of the parent folder, followed by `/**/*.test.js`

The behavior is the same before `measure_gate_list_followups_20261223`: the gate script of `9e89373` also passes each example.

Unmet part of `measure/archive/measure_gate_list_followups_20261223/spec.md`, "Recursive globs": the gate refuses a `**` glob that it cannot prove. The listed cases do not cover a literal head that holds the repository, so the gate does not refuse these globs.

What must be true: the gate refuses such a glob, or proves that it leaves the excluded file out. A safe `src/**/*.test.js` still passes.

## N1: time of a long list

Nit N1 of the same review. The gate checks each `:` or `,` item of an argument. An argument with 20,000 items took 3.2 s, and one with 5,000 items took 0.38 s. The gate gives no wrong verdict.

What must be true: a long list takes less time, or the card records why the time is accepted.

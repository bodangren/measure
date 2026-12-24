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

`measure/tracks/measure_gate_list_followups_20261223/spec.md`, "Folder lists": the value of a name option names files only, and both `--name=value` and `--name value` count. The gate does not keep this for a name option inside a `-S` or `--split-string` argument of `env`, or inside a quoted `make` variable.

## What must stay

The gate reads no other argument as a command. It still refuses `--files="other --grep near,tests"` and `-c "other,test group"`.

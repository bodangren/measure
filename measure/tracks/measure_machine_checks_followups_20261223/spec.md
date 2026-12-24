# Follow-ups of the machine checks

Source: PM item of 2026-12-23. The grouped findings of the held branch
`measure/machine_checks_20261222`, F8, F10, and F11 of the core reviews, and the
findings that the later merges left open.

## Goal

Close the open findings of the machine checks and the close-on-green rule, or
record why an item is no longer a fault.

## Criteria

1. Each open item of the plan has one verdict: LIVE with a reproducer, OBSOLETE
   or fixed with evidence, or not worth a fix with the reason.
2. A fixed item has a test that failed before the fix and passes after it.
3. A gate keeps refusing a result that it refuses today. A fix never grants a
   pass or a lane.
4. The skill and the `measure-*` role files hold at most 25126 words.
5. Every test file that reads a changed file passes.

## Out of scope

- The lane file rules that need a new span or side-line rule: they stay open on
  this card.
- The hourly install timer: it lives outside this repository.

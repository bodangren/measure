# Spec: Fewer model runs from the lane rules

## Goal

Lower the model runs for each accepted card. The PM target for a standard card is 14 runs or less.

## Result

The card has no code work. A test closed the one proposed change, and planning closed the three carried items.

## Task 1.1, closed by its test: a strategy run only in lane full

The proposal removed the `measure-strategy` run from lane standard. It removes work, so it needed a test result first.

The decision rule was fixed before the test:

- Keep the task when no Red test and no finding depended on a line that only a strategy holds.
- Close the task when one did.

A test or a finding depends on such a line when it checks or cites a case, a rule, or a proof method that `spec.md` and `plan.md` do not hold.

### Cards with a strategy and results

| Card | What only `test-strategy.md` holds | Red test that depended | Later finding that depended |
|---|---|---|---|
| `measure_machine_checks_followups3_20261224` | The case of a final acceptance close record: it must not skip the new refusal. The name of the test file | Yes. `test_final_with_close_record` (`75ddb92`) | None |
| `measure_gate_list_followups_20261223` | The proof method: a `basename` stub on `PATH` counts the process starts | Yes, the method only. `tests/dsh/test-registry.sh` (`a7d6f94`) | None |
| `measure_final_review_followups_20261224` | Proof methods, anti-pattern lines, and falsification lines | No. Each Red check states a requirement of the spec | None |
| `measure_fast_check_order_20261222`, Phase 3 (no `spec.md`) | The path rule and the state table of 22 inputs | Yes. The Red tests of `2a90cc6` follow the table | None found |
| `measure_gate_review_repairs_20261222` (no `spec.md`) | The design and the test cases for four findings | Yes. The Red tests of `a460acc` use the names of the strategy | None found |
| A product card of another repository | The names of the panel marks that a test reads. A tap on a real phone as live proof | Yes. The loop test reads the marks | Yes. A final acceptance failed on the real phone tap (blocker FA-1) |

The first card decides alone. Its case is a new scenario, not a proof method. A mutation of `5d11821` shows its effect:

- The mutant skips the new refusal when a final close record exists.
- `test_final_with_close_record` fails on the mutant.
- Each other test of `test_unread_head_prereq.py` passes on it.

Without the strategy line, that fault gives an unearned pass with green tests.

A strategy-only line also has a cost. The real phone tap caused a second final acceptance, and an emulated tap then replaced it.

### Standard cards without a strategy

The check read the blocking findings of 13 cards. It selected the findings with test or proof words, and found three.

- Two cite a missing proof that the spec or the plan already asked for.
- One is an input class that a reviewer found with a probe.

No finding shows that a strategy would have prevented it. The data cannot prove that no strategy would have.

### No narrower rule

A narrower rule must keep each strategy run that a test or a finding depended on. No card property in the data does that.

| Rule | Why it fails |
|---|---|
| No strategy for a phase with one task | The first card has one task |
| No strategy when `spec.md` exists | The first card has a spec |
| No strategy after a passed spec review | The first card passed its spec review |
| No strategy when no gate script changes | The product card changes no gate script |

Only one card had no dependency. One card cannot support a rule.

### Limits of the test

- The cards are the ones with a standard lane record, and one card that reads standard now.
- Older cards with no lane record were not searched. More cards cannot reverse the result.
- One standard card ran a strategy and holds no `test-strategy.md`, so the test cannot judge it.
- One standard card holds a strategy and no result yet.

## Merge and archive

Test criterion: `main` holds these records, and the card folder is in `measure/archive/` with its registry entry.

## Closed without a code change

The three carried items. The check used `main` at `415faf0` on 2026-12-24. It read the tracked product program files of 16 local repositories and their run records.

### A `.delete()` with no argument, such as `cache.delete()` (98847e8 N2)

It saves no run.

- The scan read 11,777 files. Two files read Full only because of this shape.
- One file deletes a stored file, so Full is correct. The other file holds the shape in a message string.
- No file calls `.delete()` on a cache object.
- A rule that reads the name of the object misses a delete of stored data.

### A `role` field of a text record reads as an access check

It costs runs, but a narrow rule lets a permission check pass without its gates.

- 68 files read as an access check only because of a role compare.
- 64 of them compare a signed-in person or a member. 4 of them compare a text record.
- The 4 files are in one card of another repository. They are the only Full readings of that card.
- A variable that holds a signed-in person can have any name. A compare of the value cannot tell a person from a text record.
- A list of text files that a person writes can lower a lane. The rules permit only a raise.

The repository that owns the 4 files can rename its field. That change needs no lane rule.

### A phase gate reads the files of later phases (98847e8 N3)

It saves almost no run, and an end at the next phase base can drop a fix from its own gate.

- 303 cards have more than one phase.
- The scan compared 19 phase results that are newer than the next phase base. 2 of them had no phase base to compare.
- The required gates differ in 4 results, all on one card, from before the lanes went live.
- A late fix after the next phase base leaves the gate of its own phase. A `[goes_live]` phase can then go live before a gate reads the fix.
- No data says which phase a commit belongs to. A new commit convention is a larger change.

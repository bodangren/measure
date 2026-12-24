# Spec: Fewer model runs from the lane rules

## Goal

Lower the model runs for each accepted card. The PM target for a standard card is 14 runs or less.

## The problem

A standard card can run `measure-strategy`, and no gate of lane standard reads its result.

- `skills/measure-orchestrator/SKILL.md` removes the strategy run in lane light only.
- The `lane` command does not say if a strategy run applies.
- `required_roles` in `measure_prereq.py` reads `test-strategy.md` in lane full only.
- `cmd_role_gate` reads the strategy file for the `strategy` role only.

The lane proof of 2026-12-24 and the run ledger show the cost. Each of the three standard follow-up cards of the gate work ran one strategy (runs 16656, 16765, and 16820). One of the two accepted standard cards of the proof also ran one.

The plan and the spec already hold the test cases that Red needs. The spec review standard requires named normal and edge test cases for each phase.

## Requirements

### Task 1.1: A strategy run only in lane full

- R1. `lane` prints exactly one line `STRATEGY: yes` or `STRATEGY: no`. The line follows the `ACCEPTANCE:` line.
- R2. The line is `STRATEGY: yes` only when the `LANE:` line of the same answer is `full`.
- R3. With `--phase`, the answer is for that phase. Without `--phase`, the answer is for the card.
- R4. A raise by `metadata.json` or by `--lane full` gives `STRATEGY: yes`.
- R5. No review list, acceptance, or exit code changes.
- R6. `SKILL.md` states that `measure-strategy` runs only after `STRATEGY: yes`.
- R7. `SKILL.md` states that the orchestrator takes `phase_base_sha` at HEAD before Red when no strategy runs.
- R8. `agents/measure-orchestrator.md` states the rule of R6 in its role order.
- R9. `agents/measure-mid-red.md` and `agents/measure-jr-green.md` read `test-strategy.md` only when it exists.

Test criterion: new tests in `tests/spec_review_gate/test_lanes.py` fail before the change. They cover these cases:

- A light card and a standard card print `STRATEGY: no`.
- A full card prints `STRATEGY: yes`.
- A standard card that `metadata.json` raises to full prints `STRATEGY: yes`. So does `--lane full`.
- A card with one standard phase and one full phase prints `no` for the first and `yes` for the second.
- The same card without `--phase` prints `STRATEGY: yes`.

These commands exit 0 after the change:

- `bash tests/spec_review_gate/run.sh test_lanes.py`
- `bash tests/spec_review_gate/test_s2_role_docs.sh`
- `bash tests/spec_review_gate/test_s4_doc_drift.sh`

### Merge into main and go live

Test criterion: `main` holds a merge commit of this branch, and `test_lanes.py` exits 0 on that commit. The task records the sha and the time.

### Final acceptance, then close

Test criterion: `measure_prereq.py --for final-acceptance` ends in `PREREQ PASS`. A passing `final-acceptance-*.json` names the same HEAD. CI passes on that commit.

## Not in this card

- A change of the spec review.
- A change of the lane sample.
- A change of the review rounds.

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

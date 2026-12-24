# Follow-ups of the machine checks, third card

Source: the split of `measure_machine_checks_followups2_20261224` (PM item,
2026-12-24), and review A F2 at `797c2ae`.

## Goal

Stop the one pass that a gate gives without proof. Close each other item with a
reason and evidence. Lower the model runs for each accepted card. Add no
refusal for a narrow edge case.

## Criterion

One item stays open: a result file that is not valid JSON, and whose name holds
the short sha of HEAD, does not stop a readable pass.

Terms:

- A review file is a file in `measure/runs/<track>/` whose name starts with a
  review role (`canon_role` gives a name of `ROLES`).
- A file names HEAD when its name holds the first 7 characters of the head
  under check.
- A broken file is a file whose content is not valid JSON. It holds no readable
  phase, so the phase does not matter.

C1. `--for phase-acceptance`: a broken review file that names HEAD gives
`PREREQ FAIL` and exit 1. This also applies to a role that the lane does not
require, because a readable `fail` would make it required. It applies with and
without `--close-on-green`. The line names the
file. The fix tells the orchestrator to ask the role to correct its file. No
project gate runs.

C2. The same refusal applies when the role passes as `standing`.

C3. `--for final-acceptance`: the same refusal applies to a broken review file
and to a broken `phase-acceptance` file that names HEAD. It applies when a
phase acceptance covers the phase, and when reviews cover it.

C4. A test for C1, C2, and C3 fails before the fix and passes after it.

C5. The comment at the `unread` warning in `check_role` states which unreadable
files no line names. It no longer says "never a silent drop" for each file.

## What stays accepted

- A broken file that names no head, or a different head.
- A file that is valid JSON but not an object, such as a list of findings, also
  when it names HEAD.
- A duel side b file, and a file whose name starts with no role.
- A broken `phase-acceptance` file at `--for phase-acceptance`. That run is
  there to dispatch the phase acceptance.
- A file that is not UTF-8, and a dead link: the behavior does not change. The
  fourth card holds the UTF-8 items.
- The `--close-on-green` refusal for an unreadable acceptance file does not
  change.

## Limits

- No new refusal of a past record. On 2026-12-24, none of the 295 role result
  files in the local `measure/runs/` was broken.
- No new option, result field, or role rule. The skill and the `measure-*` role
  files do not grow.
- Each test file that reads a changed file passes.

## Overlap

The branch `measure/final_review_followups_20261224` changes `write_closed` in
`measure_prereq.py`, and the tree-clean check (`clean_outside_measure`,
`untracked_record`) in `measure_interphase_checks.py`. This card changes the
unreadable-result handling (`check_role`, `check_final` or `run`). No function
is common to both. The branch also adds tests to
`tests/spec_review_gate/test_prereq.py`. Put the new tests in their own class or
file to prevent a text conflict.

The fourth card holds review B N6 (round 2), which also reads `unread_results`.
This card does not change what `unread_results` returns.

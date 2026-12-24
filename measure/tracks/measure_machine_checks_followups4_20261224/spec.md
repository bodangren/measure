# Follow-ups of the machine checks, fourth card

Source: the split of `measure_machine_checks_followups2_20261224` (PM item,
2026-12-24), and the nonblocking notes of the third card.

## Goal

Stop the one pass that a gate still gives without proof. Stop the traceback that
blocks `lane` and `closeout` on a file that is not UTF-8. Close each other item
with a reason and evidence. Lower the model runs for each accepted card.

## Terms

- A review file is a file in `measure/runs/<track>/` whose name starts with a
  review role (`canon_role` gives a name of `ROLES`).
- A broken file is a file whose content is not valid JSON. A file whose content
  is not UTF-8 is a broken file.
- A counted head is HEAD, or a commit `C` for which a result that audited `C`
  binds to HEAD (`bind` answers `exact` or `ancestor-ok`). An example is a commit
  that only `measure/` record commits follow.
- A file names a commit when its name holds the first 7 characters of that
  commit.

## Criterion

C1. `--for phase-acceptance`: a broken review file that names a counted head
gives `PREREQ FAIL` and exit 1. The line names the file. The fix tells the
orchestrator to ask the role to correct its file. No project gate runs. Test:
the file names the product head, and a records-only commit follows.

C2. `--for final-acceptance`: the same applies to a broken review file and to a
broken `phase-acceptance` file. Test: it also applies beside a final close
record.

C3. A broken file that names a commit whose result does not bind to HEAD does not
refuse the gate. Test: a product commit follows the named commit.

C4. A broken file that is not UTF-8 gets the same treatment as other broken
files. A review file that names a counted head gives exit 1 and its name. A side
file that names no counted head does not stop a readable pass. The test
`test_invalid_encoding_keeps_its_verdict` changes from exit 2 to this result.

C5. With a side file that is not UTF-8, `measure_interphase_checks.py lane` and
`closeout` print no traceback.

C6. A test for C1, C2, C4, and C5 fails before the fix and passes after it. The
C3 test passes before and after.

C7. The docstring of `unread_results` states that it returns each file of the
role that holds no JSON object. The function does not change.

## What stays accepted

- A broken file that names no commit, or a commit that is not a counted head. At
  final acceptance this includes the end of an earlier phase that a product
  change follows.
- A file that is valid JSON but not an object, such as a list of findings, also
  when it names HEAD. At `--close-on-green`, such a file of the acceptance role
  still refuses the close.
- A duel side b file, and a file whose name starts with no role.
- A broken `phase-acceptance` file at `--for phase-acceptance`.
- A file name that is not UTF-8 refuses the whole gate with exit 2, also for a
  duel file or a notes file. `lane` and `closeout` then end with a traceback.
  Its last line names the file and the fix.
- A `final-acceptance` file that is not UTF-8 still ends the reader of closeout
  (`read_audit`) with a traceback.
- A dead link: the behavior does not change.
- A file name with a line separator other than CR or LF can add a line to the
  output. The exit code does not change.

## Limits

- No new option, result field, or role rule. The skill and the `measure-*` role
  files do not change.
- One new refusal: C1 and C2 for a counted head that is not HEAD. On
  2026-12-24, none of the 316 role result files in this repository's
  `measure/runs/` was broken.
- Each test file that reads a changed file passes.

## Overlap

The branch `measure/final_review_followups_20261224` changes three files.

- `measure_prereq.py`: `write_closed`, `machine_checks`, and the block of `run`
  that calls `write_closed`. This card changes `load_results`,
  `broken_head_results`, its call in `run`, and the docstring of
  `unread_results`. Both change `run`, in different blocks.
- `measure_interphase_checks.py` and `measure_lanes.py`: this card changes
  neither file.
- Tests: that branch does not change `test_unread_head_prereq.py`. Put the new
  tests there.

The card `measure_lanes_run_cuts_20261224` has no code work.

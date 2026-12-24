# Faults of the gate acceptance sample

Source: the adversarial sample of `e036488`, in
`measure/runs/measure_gate_review_followups_20261222/sample/` (a local run
record). Each fault was run again on 2026-12-24 at `a69d453`. One fault stays
open.

## Goal

A repair must not change the file that a gate runs and then close the acceptance
with no second review. Add no refusal for a record that a gate only names.

## F1: close-on-green accepts a changed gate file under `measure/`

`close_refusals` in `measure_prereq.py` finds the paths that a gate runs. It
then removes each path for which `is_measure_record` is true. That test reads
the file name only. So an executable `measure/tools/verify.md` counts as a
record. Elsewhere in the script, a file with an executable or link mode is code.

Probe: `PROJECT_TESTS=./measure/tools/verify.md`, the file is named in
`machine_check_only.files`, and the repair changes its assertion. The close
passes and writes a record. The same file as `verify.sh` is refused.

### Criterion

C1.1 The probe above exits 1. The refusal names `measure/tools/verify.md` as a
changed test or gate setting. The script writes no close record.

C1.2 A plain document under `measure/` that a gate script names, and that the
repair also changes, still does not stop the close. A plain document is not
executable and is not a link.

C1.3 The other tests of `test_close_on_green.py` pass with no change.

### What stays accepted

- A plain document under `measure/` that a gate command runs as a script, such
  as `sh measure/tools/verify.md`. The close passes. The script cannot tell a
  run from a read, so a rule here would also refuse records that a gate reads.
- A name that only a variable or a glob builds. The script does not see it.
- A plain `verify.sh` in `measure/runs/`, `measure/tracks/`, or
  `measure/archive/` remains a record and may close when run with `bash`.
- A change to a gate link's target remains accepted; the close does not follow
  the link and the target is not the changed gate path.

## Closed items

| Item | Result and evidence |
|---|---|
| F2: a fallback temp path with a parent step through a link names the wrong folder. | Fixed by `98fb163`. Both spellings of the probe now give the folder that the shell gives, and `mktemp` passes. Test: `test_a_parent_step_after_a_link_in_the_fallback_is_read_as_the_shell_reads_it`. |
| F2, also open: the wording for a relative fallback under an escaping link. | Not worth a fix. It passes no gate, loses no record, and blocks no step. The correct statement: a relative `RA_TMP_FALLBACK` resolves from the folder of the caller, and a link or `..` can take the result outside that folder. The gate deletes nothing there. |
| F3: a third active track written as a link line passes the registry test. | Fixed by `afc0094`. The probe now exits 1 with `3 active tracks`. `test-registry.sh` holds the case. |
| F4: a `~/` glob passes `--exclude` and runs an excluded test. | Fixed by `98fb163`. The probe is now refused. Test: `test_a_home_glob_through_a_link_is_refused`. |
| F5: two file names that are not UTF-8 decode to the same text. | Not worth a fix. It still reproduces. It needs two names that differ only in invalid bytes, and one of them must be changed before the turn. Only the strict end-of-turn report misses the file. A fix changes how each adapter reads git output, in files that `measure_machine_checks_followups5_20261224` also works near. |
| F6: an HTML comment passes as the round-limit rule. | Not worth a fix. It still reproduces. The same test also passes with the rule body `x`, so it proves only that text exists. A comment filter does not make it prove the rule. The review of the diff reads the text. |

## Files and the fifth card

The open item changes `measure_prereq.py` and `test_close_on_green.py`.
`measure_machine_checks_followups5_20261224` changes the guard adapters, the
install script, their tests, and `README.md`. The two cards name no common file.

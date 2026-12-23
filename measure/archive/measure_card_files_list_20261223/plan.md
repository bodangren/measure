# Plan: The prerequisite files list leaves out product files of a card, so a lane can read too low

Status: done, created 2026-12-23, completed 2026-12-24.

Source: PM fault report of 2026-12-23. This card goes before the follow-ups of the lanes.

## Phase 1: Files list

- [x] Reproduce, fix with a test, and list the cards of the last 7 days that got a lower lane. 07e831d
  - This repository is public. Record no name or card id of another repository.
  - Evidence: Review A passed at 1f42240 (run 15639); merged in 07e831d; live 2026-12-23 14:17:02 +07; list sent to the PM.
  - 47 test files that read a changed file pass on 0326f95, with the registry test, and CI passed.
  - No card of the last 7 days had a lower lane or review list under the earlier scripts.
  - The second fix is not used: duel/d-15584-b, last commit 3be6e75. The branch is deleted.
- [x] Check that the longer file lists hold only the card's own files. e76dac5
  - Found 2026-12-23: two lists held files of other work. A tag without the date moved a base back to an older card of the same short name. The span rule takes commits that other cards record.
  - The merged fix holds the base fix only. Review A (run 15703) failed e30309d: a claim rule let the plan of another card remove a file of this card. The rule is removed.
  - Evidence: Review A passed at 47abbef (run 15731); merged in e76dac5; live 2026-12-23 17:09:05 +07.
  - 47 test files that read a changed file pass on 47abbef, with the registry test. No card of the last 7 days got a different lane or review list.
  - The installed `lane` command on the large card: 657 files, 573 outside measure/, lane full.
  - The span rule and the limits of the name rule are items on measure_machine_checks_followups_20261223.
- [x] Final acceptance, then close. 2140271
  - Owner order of 2026-12-24: the green CI run counts for the full suites. No full suite ran on the local computer.
  - Evidence: final acceptance passed at 2140271 (run 16274); CI run 51448758377 passed on that commit; test_lanes.py 79 tests pass.

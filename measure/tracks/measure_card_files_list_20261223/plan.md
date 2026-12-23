# Plan: The prerequisite files list leaves out product files of a card, so a lane can read too low

Status: in progress, created 2026-12-23.

Source: PM fault report of 2026-12-23. This card goes before the follow-ups of the lanes.

## Phase 1: Files list

- [x] Reproduce, fix with a test, and list the cards of the last 7 days that got a lower lane. 07e831d
  - This repository is public. Record no name or card id of another repository.
  - Evidence: Review A passed at 1f42240 (run 15639); merged in 07e831d; live 2026-12-23 14:17:02 +07; list sent to the PM.
  - 47 test files that read a changed file pass on 0326f95, with the registry test, and CI passed.
  - No card of the last 7 days had a lower lane or review list under the earlier scripts.
  - The second fix is not used: duel/d-15584-b, last commit 3be6e75. The branch is deleted.
- [~] Check that the longer file lists hold only the card's own files.
  - Found 2026-12-23: two lists held files of other work. A tag without the date moved a base back to an older card of the same short name. The span rule took commits that another card records.
  - Fix on branch measure/track_card_files_narrow_20261223 at e30309d, not merged and not installed. One review runs first.
  - Evidence: red tests in 051ec62; 47 test files that read a changed file pass; no card of the last 7 days gets a lower lane or review list.
  - Limits: a commit that no card records stays in the span. A card folder that was committed after the work claims nothing. A card with a short name such as `chore` can still take each `chore:` subject.
- [ ] Final acceptance, then close.

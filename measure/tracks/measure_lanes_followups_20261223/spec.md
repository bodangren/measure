# Follow-ups of the lanes

Source: PM order of 2026-12-23 and of 2026-12-24.

## Goal

Lower the number of model runs for each accepted card. A card must not read a higher lane, or need more reviews, than its change asks.

No change of this card narrows a match, so this card does not lower the number of runs. The items that would do that are open.

## Rules

1. A change that narrows a match adds no missed permission check and no missed deletion of data.
2. When a narrow change cannot keep rule 1, the item stays open with the reason.
3. Each change has a failing test first. Each narrowed match has test cases that still read full.

## Changes

- A Stripe service name matches by prefix.
- A `.service` unit with a sign-in or migration word in its path reads full.
- A program under `measure/` with a deletion word in its path, which calls `rmtree(`, reads full. A call through another name is not read.
- With more than one phase, a phase acceptance that names no phase serves no phase. A pass of this kind moves no phase end.

## Not in this card

- A new convention that ties a commit to a phase.
- A rule that leaves out a delete or a role compare because of a name. Such a rule misses stored data and permission checks.

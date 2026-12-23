# Follow-ups of the lanes

Source: PM order of 2026-12-23 and of 2026-12-24.

## Goal

Lower the number of model runs for each accepted card. A card must not read a higher lane, or need more reviews, than its change asks.

## Rules

1. A change that narrows a match adds no missed permission check and no missed deletion of data.
2. When a narrow change cannot keep rule 1, the item stays open with the reason.
3. Each change has a failing test first. Each narrowed match has test cases that still read full.

## Changes

- A `.delete()` with no argument on a cache is no deletion of data. The name says cache, and the file shows a cache.
- A speaker role on a line of text is no access check. The name is `line`, `turn`, or `utterance`, and the file holds that list. Review B still reads the file.
- A Stripe service name matches by prefix.
- A `.service` unit with a sign-in or migration word in its path reads full.
- A program under `measure/` with a deletion word in its path, which calls `rmtree`, reads full.
- With more than one phase, a phase acceptance that names no phase serves no phase.

## Not in this card

- A new convention that ties a commit to a phase.

# Plan: Fewer repeated gate runs and review rounds

Status: in_progress, created 2026-12-22. Light card: no spec, no review, no gates.

Source: PM order of 2026-12-22. The order of work is step 3, 1, 2, 4. Each step is a small change with its own test. It goes live when its tests pass.

## Phase 1

- [~] Step 3: No second full suite when nothing changed. `PROJECT_TESTS` accepts an earlier pass when the diff since that commit touches only `measure/`, and the work tree is clean outside `measure/`.
- [ ] Step 1: A reviewer that passed does not run again. Only the role that failed reviews the fix, and it reads only the fix. Exception: when the fix changes sign-in, access rights, student data, payments, or a database migration, Review B also runs again.
- [ ] Step 2: The round limit counts for the phase, not for each component. After two failed fix rounds: one redesign step, then the rest becomes follow-up cards. Only an open access or data fault may hold the phase longer.
- [ ] Step 4: Final acceptance of an art, text, or document card runs no code suite. It checks the assets and the evidence.

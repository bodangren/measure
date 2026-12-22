# Plan: Repair the gate review findings

Status: in_progress, created 2026-12-22. Light card: no spec, no review, no gates.

Source: review run 15124 of `2a13520` (`measure/runs/measure_gate_run_cuts_20261222/review-a-2a13520.json`) and the PM decisions of 2026-12-22. Each repair is small and has its test first.

## Phase 1

- [~] F1: Review B is required when a fix after its pass changes sensitive paths, or with `--sensitive-fix`, also when the strategy marks it not applicable.
- [ ] F2: A test-only fix or redesign counts as a fix round.
- [ ] F3: The reuse key of `PROJECT_TESTS` includes the runner.
- [ ] F4: A tracked file that git hides (assume-unchanged or skip-worktree) stops the reuse and the record.
- [ ] F5: A file with an executable mode is never an asset.
- [ ] F6: `.rst` and `.adoc` files are documents.
- [ ] F7: `track-scope` of advantage-pr reads the `Paths` line from the plan at the head of the range.
- [ ] F8: The final-acceptance prerequisite check uses the scope of `track-scope`, fails with no track base, and sees an edit inside a merge.

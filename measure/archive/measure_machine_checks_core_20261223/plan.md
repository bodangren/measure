# Plan: Machine checks core for the prerequisite check

Status: in_progress, created 2026-12-23. Light card: no spec, no review, no gates.

Source: PM item of 2026-12-23. Build the core fresh from main. Held branch measure/machine_checks_20261222 (fe0ceb0) is unmerged. Its two Review A findings are the open defects of that branch. Reviews: `measure/runs/measure_fast_check_order_20261222/review-a-fe0ceb0.json` (F4 to F13) and `review-a-duel-fe0ceb0.json` (P1, P2) in the held worktree.

## Phase 1: Core from main

- [x] Task 1.1: Build the prerequisite machine checks from main. For phase acceptance and final acceptance, after the record checks pass, run the set PROJECT_LINT, PROJECT_CHECKS, and PROJECT_TESTS gates at the checked-out HEAD through the heavy-run runner. Refuse a foreign `--head` or a tree dirty outside `measure/`. Run no gates when none are set or on an asset card. Add the short phase-acceptance text change. Commit on the branch; no merge or install before one review. Review A passed e4984b4 (run 15299). Merged in 5b24bcd. — e4984b4

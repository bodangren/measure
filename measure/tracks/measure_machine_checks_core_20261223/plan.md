# Plan: Machine checks core for the prerequisite check

Status: in_progress, created 2026-12-23. Light card: no spec, no review, no gates.

Source: PM item of 2026-12-23. Build the core fresh from main. Held branch measure/machine_checks_20261222 (fe0ceb0) is unmerged. Its two Review A findings are the open defects of that branch. Reviews: `measure/runs/measure_fast_check_order_20261222/review-a-fe0ceb0.json` (F4 to F13) and `review-a-duel-fe0ceb0.json` (P1, P2) in the held worktree.

## Phase 1: Core from main

- [~] Task 1.1: Build the prerequisite machine checks from main. For phase acceptance and final acceptance, after the record checks pass, run the set PROJECT_LINT, PROJECT_CHECKS, and PROJECT_TESTS gates at the checked-out HEAD through the heavy-run runner. Refuse a foreign `--head` or a tree dirty outside `measure/`. Run no gates when none are set or on an asset card. Add the short phase-acceptance text change. Commit on the branch; no merge or install before one review.

## Follow-up findings of branch measure/machine_checks_20261222

- [ ] Flake rule: F4 (data fault in unmerged code) deletes an open tech-debt registry row when a row has escaped pipes or the word `unresolved`.
- [ ] Machine-check receipt reuse: F5 reuses a cached pass for an old gate command over a new red gate at the same head; F6 `--head` writes a passing receipt for a commit other than the checkout.
- [ ] Final-acceptance coverage (T6.9): F7 an evidence sentence with `acceptance` and `superseded by` waives the required acceptance result; F9 a tagged merge of main attributes another track's code to the current track; F10 `history_files` reports files that did not change after the role baseline; F12 a later receipt whose baseline is not an ancestor of its audited head covers an unaudited change.
- [ ] Track base fallbacks: F8 and P1 the fallback matches the track id as a substring, so it misses the prefix-tag form and can pass unearned; P2 a body mention of the track id picks a foreign commit as the oldest track commit; N1 plan wording says oldest track commit where the code uses its parent.
- [ ] Close-on-green: F11 rejects an acceptance that failed only a machine check because it demands `status: pass` before checking `criteria_all_pass` and `machine_check_only`.
- [ ] Plan record: F13 the historical six-failure Red SHA in `measure_fast_check_order_20261222/plan.md` is 2a90cc6, not 6e34a26.

## Follow-up findings of this card

- [ ] F8 (review run 15284, `review-a-10a084e.json`): The prerequisite check discards the failure details from the gate helpers. Show the command, exit code, and final output for a failed machine gate.

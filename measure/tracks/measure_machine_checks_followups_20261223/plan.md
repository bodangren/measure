# Plan: Follow-ups of the machine checks

Status: in progress, created 2026-12-23. The lane command gives standard for a code change: Review A, Review B, and final acceptance.

Source: PM item of 2026-12-23. Follow-up findings moved from measure_machine_checks_core_20261223 and the review of the held branch measure/machine_checks_20261222.

## Phase 1: Follow-ups

- [x] Flake rule: F4 (data fault in unmerged code) deletes an open tech-debt registry row when a row has escaped pipes or the word `unresolved` (review-a-fe0ceb0). d850718
  - Evidence: Review A passed at 2066774; merged in d850718; installed live 2026-12-23 09:27:57 +07, and `bin/install-measure-skill --check` prints "No differences".
  - 38 test files that read a changed file pass, with test_flake_rule.py (10 tests). The merge trimmed three words of the new skill line to keep the word limit.
- [ ] Machine-check receipt reuse: F5 reuses a cached pass for an old gate command over a new red gate at the same head; F6 `--head` writes a passing receipt for a commit other than the checkout (review-a-fe0ceb0).
- [ ] Final-acceptance coverage (T6.9): F7 an evidence sentence with `acceptance` and `superseded by` waives the required acceptance result; F9 a tagged merge of main attributes another track's code to the current track; F10 `history_files` reports files that did not change after the role baseline; F12 a later receipt whose baseline is not an ancestor of its audited head covers an unaudited change (review-a-fe0ceb0).
- [ ] Track base fallbacks: F8 and P1 the fallback matches the track id as a substring, so it misses the prefix-tag form and can pass unearned; P2 a body mention of the track id picks a foreign commit as the oldest track commit; N1 plan wording says oldest track commit where the code uses its parent (review-a-fe0ceb0, review-a-duel-fe0ceb0).
- [~] Close-on-green: F11 rejects an acceptance that failed only a machine check because it demands `status: pass` before checking `criteria_all_pass` and `machine_check_only` (review-a-fe0ceb0).
- [ ] Plan record: F13 the historical six-failure Red SHA in `measure_fast_check_order_20261222/plan.md` is 2a90cc6, not 6e34a26 (review-a-fe0ceb0).
- [ ] F8 (review run 15284, `review-a-10a084e.json`): The prerequisite check discards the failure details from the gate helpers. Show the command, exit code, and final output for a failed machine gate.
- [ ] F10 (review run 15291, `review-a-9efba21.json`): The prerequisite check records a gate state before its state check. A gate that changes tracked source reports pass plus a dirty-tree failure. Report the gate as invalid when its state check fails.
- [ ] F11 (review run 15299, `review-a-e4984b4.json`): `agents/measure-phase-acceptance.md` says reuse comes from an earlier commit. A second run at the same HEAD also reports reuse and names that commit. Use "the commit where the gate ran".
- [ ] Flake rule F4 (review run 15409, `review-a-9ef049e.json`): A test name in any registry cell counts as an existing flake row. Match the Item cell only.
- [ ] Flake rule reach: The adversarial role gate and the final-acceptance lint and checks reruns have no flake rule.
- [ ] Flake rule reuse read: The reuse path reads `measure/tech-debt.md` without an `OSError` guard (`measure_interphase_checks.py:1464` at 2066774). An unreadable registry stops the second run with no `PREREQ` line. It fails closed.

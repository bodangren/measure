# Plan: Follow-ups of the machine checks

Status: in progress, created 2026-12-23. The lane command gives standard for a code change: Review A, Review B, and final acceptance.

Source: PM item of 2026-12-23. Follow-up findings moved from measure_machine_checks_core_20261223 and the review of the held branch measure/machine_checks_20261222.

## Phase 1: Follow-ups

- [~] Triage the open items: LIVE with a reproducer, OBSOLETE or fixed with evidence, or not worth a fix with the reason. Items that also sit on another follow-up card are named there once.
- [x] Flake rule: F4 (data fault in unmerged code) deletes an open tech-debt registry row when a row has escaped pipes or the word `unresolved` (review-a-fe0ceb0). d850718
  - Evidence: Review A passed at 2066774; merged in d850718; installed live 2026-12-23 09:27:57 +07, and `bin/install-measure-skill --check` prints "No differences".
  - 38 test files that read a changed file pass, with test_flake_rule.py (10 tests). The merge trimmed three words of the new skill line to keep the word limit.
- [ ] Machine-check receipt reuse: F5 reuses a cached pass for an old gate command over a new red gate at the same head; F6 `--head` writes a passing receipt for a commit other than the checkout (review-a-fe0ceb0).
- [ ] Final-acceptance coverage (T6.9): F7 an evidence sentence with `acceptance` and `superseded by` waives the required acceptance result; F9 a tagged merge of main attributes another track's code to the current track; F10 `history_files` reports files that did not change after the role baseline; F12 a later receipt whose baseline is not an ancestor of its audited head covers an unaudited change (review-a-fe0ceb0).
- [x] Track base fallbacks: F8 and P1 the fallback matches the track id as a substring, so it misses the prefix-tag form and can pass unearned; P2 a body mention of the track id picks a foreign commit as the oldest track commit; N1 plan wording says oldest track commit where the code uses its parent (review-a-fe0ceb0, review-a-duel-fe0ceb0). 0326f95
  - Evidence: Review A passed at 9ed0ebe (run 15589) and Review B passed at e59b55d (run 15635); merged in 0326f95; live 2026-12-23 14:17:02 +07.
  - 47 test files that read a changed file pass on 0326f95, with the registry test, and CI passed. The N1 plan wording is a separate open item below.
- [x] Close-on-green: F11 rejects an acceptance that failed only a machine check because it demands `status: pass` before checking `criteria_all_pass` and `machine_check_only` (review-a-fe0ceb0). 7bf6277
  - Evidence: the second round of Review A (run 15551) and Review B (run 15552) passed at 7514f49; merged in 7bf6277; installed live 2026-12-23 11:50:52 +07; CI run 51250455425 on 7bf6277 passed.
  - 47 test files pass on the merge, with the registry test; test_close_on_green.py has 28 tests.
  - `bin/install-measure-skill --check` lists only the two live edits of measure-jr-green.md and measure-ux-browser-review.md; both files are byte-identical before and after the install.
  - Installed script on a fixture: a machine-only failure ends `PREREQ PASS (no phase acceptance: closed on green, ...)`; a test file in the repair ends `PREREQ FAIL: close-on-green: ... the repair changes a test or a gate setting, or the spec: tests/test_app.py. Fix: run the acceptance again`.
- [ ] Plan record: F13 the historical six-failure Red SHA in `measure_fast_check_order_20261222/plan.md` is 2a90cc6, not 6e34a26 (review-a-fe0ceb0).
- [ ] F8 (review run 15284, `review-a-10a084e.json`): The prerequisite check discards the failure details from the gate helpers. Show the command, exit code, and final output for a failed machine gate.
- [ ] F10 (review run 15291, `review-a-9efba21.json`): The prerequisite check records a gate state before its state check. A gate that changes tracked source reports pass plus a dirty-tree failure. Report the gate as invalid when its state check fails.
- [ ] F11 (review run 15299, `review-a-e4984b4.json`): `agents/measure-phase-acceptance.md` says reuse comes from an earlier commit. A second run at the same HEAD also reports reuse and names that commit. Use "the commit where the gate ran".
- [ ] Flake rule F4 (review run 15409, `review-a-9ef049e.json`): A test name in any registry cell counts as an existing flake row. Match the Item cell only.
- [ ] Flake rule reach: The adversarial role gate and the final-acceptance lint and checks reruns have no flake rule.
- [ ] Flake rule reuse read: The reuse path reads `measure/tech-debt.md` without an `OSError` guard (`measure_interphase_checks.py:1464` at 2066774). An unreadable registry stops the second run with no `PREREQ` line. It fails closed.
- [ ] Close-on-green N1 (review B at 7514f49): `gate_run_paths` reads a shell script with no `OSError` guard. An unreadable script ends with a traceback and no `PREREQ` line. It fails closed.
- [ ] Close-on-green N2 (review B at 7514f49): `load_results` calls `path.stat()` with no `OSError` guard. A dangling link at a result name ends with a traceback. It fails closed.
- [ ] Close-on-green N3 (review B at 7514f49): a second `--close-on-green` run at one head reads its own close record as a failed acceptance. Skip a record that holds `closed_on_green`.
- [ ] Close-on-green limit, exclusions: an exclusion inside a wrapper script, through another variable, or cut by hand from a gate that only the environment gives is not seen.
- [ ] Close-on-green limit, gate scripts: a script name that a variable or a glob builds is not seen.
- [ ] Close-on-green limit, closeout: closeout accepts any passing final-acceptance record and does not check the commit that it covers.
- [ ] Close-on-green limit, findings: a blocking finding that only names a listed gate counts as a machine check.
- [x] Installed role edits: fold the live edits of `measure-jr-green.md` and `measure-ux-browser-review.md` into source and keep the skill plus the `measure-*` roles under the word limit. Until then, later source changes to these two files do not reach the installed copies. c3ec19c
  - Evidence: Review A (run 15875) and Review B (run 15876) passed at 9220918; merged in c3ec19c; live 2026-12-23 19:56:41 +07, and `bin/install-measure-skill --check` prints "No differences".
  - 33 test files that read a changed file pass on c3ec19c, with the registry test. The skill plus the `measure-*` roles hold 25108 words.
- [ ] Role edits, review A F1 (run 15875, Major): restore the quota stop values in the quota line of `agents/measure-orchestrator.md`. The word cut removed them, and no source file states them. Keep the word limit.
- [ ] Role edits, review A F6 (run 15875): `agents/measure-ux-browser-review.md` says "Daniel's link" and gives no link. Give the link or remove the words.
- [ ] Role edits, review B F1 (run 15876), also review A F3: no file states the typical size of the exclusion list.
- [ ] Role edits, review A F2: `references/dsh.md` no longer says that `subagent_fork` is untested.
- [ ] Role edits, review A F4: the orchestrator prompt no longer says that the PM report counts accepted tasks by `--tag`.
- [ ] Role edits, review A F5: no text states the naming scheme of the anti-pattern catalog entries.
- [ ] Role edits, review A F7: "Each one is nonblocking, unless it stops a user" can disagree with the Blocker rule of the UX role. Say when a listed fault blocks.
- [ ] Role edits, review B handoff: "Change the sister pages also" in `agents/measure-jr-green.md` can make the Green scope larger than the changed page. Decide on the sentence.
- [ ] Before closeout: the copied review B result of the role-edit fold under `measure/runs/` (git-ignored) holds names that must not be published; remove them before any force-add.
- [ ] Lane files: an untagged commit after the last commit or record of a card counts for no card.
- [ ] Lane files: there is no walk of the side line without a main or master ref, or after a squash, rebase, or fast-forward.
- [ ] `measure_exclusions.py` does not check the form of `--track`, as the prerequisite script does (review B N1).
- [ ] Review B at e59b55d, N2: the exclusions script stops with `ERROR:` when a commit that mentions the card shares no history with the base. Report no base commit.
- [ ] Review B at e59b55d, N4: the `history_base` docstring says an exact base takes a commit with no parent; the track base refuses it. Correct the docstring.
- [ ] Review B at e59b55d, N5: a first work commit with no card id, before the commit that adds the card folder, stays outside each range.
- [ ] N1 of the earlier fallback review: the plan of measure_fast_check_order_20261222 says oldest track commit, and the code uses its parent.
- [ ] Tests and reviewers must never write the live lane state file (it happened twice). Each run sets `MEASURE_LANE_STATE`.
- [ ] The hourly install job installs local `main`, so a merge with no test result and no push can go live (2026-12-23 14:17). Test a merge in a worktree before `main` moves, or install pushed commits only.
- [ ] Lane files: the span rule takes commits that other cards record, so a list can be wide and a passed result can go stale. Fix it with no rule that lets the text of another card remove a file (review A at e30309d).
- [ ] Lane files: with an older card of the same short name, the own dateless tag of a card drops when its folder is committed after that work (review A at e30309d, probe P3).
- [ ] Lane files: a card with a short name such as `chore` can still take each `chore:` subject.

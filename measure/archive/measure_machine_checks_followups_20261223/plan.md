# Plan: Follow-ups of the machine checks

Status: done, created 2026-12-23, closed 2026-12-24. The lane command gives standard for a code change: Review A, Review B, and final acceptance.

Source: PM item of 2026-12-23. Follow-up findings moved from measure_machine_checks_core_20261223 and the review of the held branch measure/machine_checks_20261222.

## Phase 1: Follow-ups [phase_base_sha: 98847e8bb3d7cae8f44e0ddfcd7e77722f0f6c37]

- Carried review-a at 797c2ae: measure_machine_checks_followups3_20261224 (no access, data, or user-step fault)

- Paths: skills/measure-orchestrator, agents, tests, measure/tracks/measure_machine_checks_followups_20261223

- [x] Final acceptance, then close. 82d776c
  - Merge: 524565b merges the branch at 323766c into main. Live: 2026-12-24 17:08:59 +07.
  - Final acceptance passed at 82d776c (run 16826), with PREREQ PASS at the same commit. CI run 51567982668 on 82d776c passed.

- [x] Merge origin/main 8a6d7a6 into the branch, keeping both sides of measure_prereq.py and measure_interphase_checks.py, and put the triage commit sha on the five OBSOLETE task lines. b38677d
  - Merge commit b38677d, parents 11101d1 and 8a6d7a6. No conflict: the only automatic merges were measure_prereq.py and test_prereq.py, and both sides keep their behaviour. Main adds the UTF-8 name and file-byte verdict plus the --exclude proof; the branch keeps the F1 close filter, the side-file warning, the flake reuse OSError guard, and the stale-final-acceptance removal.
  - test_prereq.py `Ran 107 tests`, test_role_gate_heavy_run.py `Ran 45 tests`: both new main files. Every changed-file suite exited 0: 19 Python files (17, 56, 35, 9, 3, 9, 7, 19, 7, 3, 15, 88, 6, 107, 15, 19, 6, 45, 6 tests); test_audit_role_gate_allow.sh 88, test_s2_adversarial.sh 94, test_s2_role_docs.sh 90, test_s3_adversarial.sh 107, test_s6_fast_check_order.sh 26 checks, all FAIL=0; test-closeout-registry.sh 4 PASS 0 FAIL; tests/dsh/test-registry.sh 16 PASS, 0 FAIL.
  - mods/measure-guard/tests/heavy-run.test.ts was not run: its runner module `claude-code/testing` is not installed in this worktree. The main branch states the command as `claude plugin test mods/measure-guard`.

- [x] Review A F1 of `64ec7d8`: close-on-green drops a failed result that holds `closed_on_green`, so it writes a passing receipt. Test first, then skip the close attempt only when `closed_result` proves a valid receipt. Correct the stale count line (N2) and the follow-ups 3 note (N3). 5764cad
  - The red test is test_close_on_green.py test_a_failed_result_with_a_close_marker_is_no_receipt: a gate-only failure and a marked failure at one audited head. It exited 0 with a written receipt before the fix. The fix drops only the file that `closed_result` proves, so a bare marker stays in the check: test_close_on_green.py `Ran 35 tests`, `OK`.
  - Files that read measure_prereq.py ran alone: test_prereq.py `Ran 105 tests`, test_lanes.py `Ran 88 tests`, test_git_names.py `Ran 3 tests`; test_s2_role_docs.sh 90 checks PASS=90 FAIL=0; test_s6_fast_check_order.sh 26 checks PASS=26 FAIL=0. Records changed: tests/dsh/test-registry.sh 16 PASS, 0 FAIL. All exited 0.
  - N2: the count line is now labeled historical and names item 15 as reverted and moved. N3: the follow-ups 3 note N4 records the revert as the present state.

- [x] Triage the open items: LIVE with a reproducer, OBSOLETE or fixed with evidence, or not worth a fix with the reason. Items that also sit on another follow-up card are named there once. 5e13647
  - The table below is the result. Items fixed, obsolete, or moved follow.

### Triage of the open items, 2026-12-24

Each item was read in the code of main 016763f. A LIVE item has a reproducer. A fix follows only for a LIVE item whose wrong result costs something.

| # | Item | Verdict | Evidence |
|---|---|---|---|
| 1 | F5 a cached pass over a new red gate at one head | OBSOLETE | A new red gate command at the same head reruns and fails. The record is keyed on the command. |
| 2 | F6 `--head` writes a pass for another commit | OBSOLETE | `machine_checks` refuses a head that is not the checked-out HEAD. A probe wrote no record. |
| 3 | F7 an `acceptance` + `superseded by` sentence waives the result | OBSOLETE | The waiver code exists only on the unmerged branch fad3b69. Main has no such text. |
| 4 | F9 a tagged merge of main takes another card's code | OBSOLETE | A probe failed the final acceptance and named the merged file. |
| 5 | F10 `history_files` reports unchanged files | OBSOLETE | A probe returned only the file that the range changed. |
| 6 | F12 a receipt whose baseline is not an ancestor covers a change | OBSOLETE | `history_base` drops a baseline that shares no history with HEAD. `check_acceptance` refuses a base that is no ancestor. |
| 7 | F13 the wrong Red SHA in the fast-check plan | OBSOLETE | Neither 2a90cc6 nor 6e34a26 is in that plan. |
| 8 | F8 the gate details are discarded | OBSOLETE | `gate_command` returns the command, the exit code, and the last 30 lines. `test_a_failing_check_prints_its_last_thirty_lines` passes. |
| 9 | F10 a gate state is recorded before its state check | LIVE | A gate that appends to `src/app.py` shows `PROJECT_LINT: pass` in `machine_checks.gates` while the run fails on the dirty tree. |
| 10 | F11 the doc says reuse comes from an earlier commit | LIVE | At one commit, the reuse line names that same commit. The doc says "an earlier commit". |
| 11 | Flake F4 a name in any cell counts as an open row | LIVE | A name in the Notes cell of another row prints "already has an open row for <name>". |
| 12 | Flake rule reach | LIVE, keep open | The adversarial gate and the lint and checks reruns have no flake rule. It is a feature. A flaky gate stays red, so it fails closed. |
| 13 | Flake reuse read, no `OSError` guard | LIVE | An unreadable `measure/tech-debt.md` raises `PermissionError` out of the reuse path. No PREREQ line follows. |
| 14 | Close-on-green N1, no `OSError` guard on a script | LIVE | An unreadable `ci/inner.sh` raises `PermissionError` out of `gate_run_paths`. |
| 15 | Close-on-green N2, `load_results` `path.stat()` | LIVE, moved | A dangling result link ends with `FileNotFoundError`, as installed. A verdict line was tried and reverted; it is item 2 of measure_machine_checks_followups3_20261224. |
| 16 | Close-on-green N3, a second close run reads its own record | LIVE | A second `--close-on-green` run at one head fails: "has status 'pass', not 'fail'". |
| 17 | Close-on-green limit, exclusions in a wrapper | LIVE, keep open | The rule cannot read a wrapper, a variable, or a hand cut. A fix needs shell parsing. |
| 18 | Close-on-green limit, a built gate script name | LIVE, keep open | Same class as 17. A fix needs shell parsing. |
| 19 | Close-on-green limit, closeout takes any passing record | LIVE, moved | `final_acceptance_feedback` returns no fault after late code. A check was tried and removed on 2026-12-24; it is item 1 of measure_machine_checks_followups3_20261224. |
| 20 | Close-on-green limit, a finding that names a gate | LIVE, keep open | The test reads a word of the finding. A fix needs to tell a gate failure from a real fault. |
| 21 | Role edits A F1, the quota stop values | LIVE | The line lost "Claude and Codex stop at 95 %, Ark by its daily budget". No other file states them. |
| 22 | Role edits A F6, "Daniel's link" | LIVE | The words stay, and no link follows. |
| 23 | Role edits B F1 and A F3, the list size | LIVE, keep open | No file states the typical size. It is guidance only. The word limit holds 18 words. |
| 24 | Role edits A F2, `subagent_fork` untested | LIVE, keep open | The words are gone. No gate reads this text. The word limit holds 18 words. |
| 25 | Role edits A F4, the PM report counts by `--tag` | LIVE, keep open | Same reason as 24. |
| 26 | Role edits A F5, the catalog naming scheme | LIVE, keep open | Same reason as 24. |
| 27 | Role edits A F7, "nonblocking, unless it stops a user" | LIVE | A listed fault that breaks an acceptance criterion but stops no user reads as nonblocking. The Blocker rule calls it a Blocker. |
| 28 | Role edits B handoff, "the sister pages also" | LIVE | The sentence can enlarge the Green scope past the changed page. |
| 29 | Before closeout, names in the copied review B result | LIVE, no action now | `measure/runs/` is git-ignored, so nothing is published. The file holds a route name. Keep it out of any force-add. |
| 30 | Lane files, an untagged commit after the last record | LIVE, keep open | A lane can read too low. A fix needs a new edge rule in the span graph. |
| 31 | Lane files, no walk of the side line without main | LIVE, keep open | Same graph as 30. `side_lines` returns nothing without a mainline ref. |
| 32 | `measure_exclusions.py` does not check the form of `--track` | LIVE | `--track ../etc` gives "no base commit" and no usage error. |
| 33 | Exclusions script stops with `ERROR:` and no base | OBSOLETE | The script prints "no base commit for track <id>" and exits 2. |
| 34 | `history_base` docstring on a parentless commit | LIVE, keep open | The text is a docstring. No gate reads it. A wrong result does not follow. |
| 35 | N5 a first work commit before the card folder | LIVE, keep open | The range can miss a file. A fix needs a new edge rule in the span graph. |
| 36 | N1 the plan says oldest track commit | OBSOLETE | The fast-check plan no longer holds the words. |
| 37 | Tests must never write the live lane state file | OBSOLETE | Each test that runs the scripts sets `MEASURE_LANE_STATE`. The live file has its mtime of 01:07 after these runs. |
| 38 | The hourly install job installs local `main` | LIVE, keep open | The timer lives outside this repository. A PM decision is needed. |
| 39 | Lane files, the span rule takes other cards' commits | LIVE, keep open | One rule must not let another card's text remove a file. Large. |
| 40 | Lane files, the dateless tag drops for an older card | LIVE, keep open | Probe P3. Large. |
| 41 | Lane files, a short name such as `chore` | LIVE, keep open | The name rule of the PM holds this limit. |

Counts at the triage (historical): 41 items. 12 LIVE and fixed: 9, 10, 11, 13, 14, 15, 16, 21, 22, 27, 28, 32. 18 LIVE and kept open with a reason: 12, 17, 18, 19, 20, 23, 24, 25, 26, 29, 30, 31, 34, 35, 38, 39, 40, 41. 11 OBSOLETE or already fixed: 1, 2, 3, 4, 5, 6, 7, 8, 33, 36, 37. Item 15 was reverted in round 3 and moved to measure_machine_checks_followups3_20261224, so the fixed list is now 11 items.

Items 30, 31, 35, 39, 40, and 41 also sit on measure_card_files_list_20261223, which names them as items of this card. They stay here once.

- [x] Flake rule: F4 (data fault in unmerged code) deletes an open tech-debt registry row when a row has escaped pipes or the word `unresolved` (review-a-fe0ceb0). d850718
  - Evidence: Review A passed at 2066774; merged in d850718; installed live 2026-12-23 09:27:57 +07, and `bin/install-measure-skill --check` prints "No differences".
  - 38 test files that read a changed file pass, with test_flake_rule.py (10 tests). The merge trimmed three words of the new skill line to keep the word limit.
- [x] Machine-check receipt reuse: F5 reuses a cached pass for an old gate command over a new red gate at the same head; F6 `--head` writes a passing receipt for a commit other than the checkout (review-a-fe0ceb0). OBSOLETE (no code change) 5e13647
  - Evidence: a new red gate at the same head reruns and fails; a `--head` that is not the checkout is refused and writes no record (probes of 2026-12-24).
- [x] Final-acceptance coverage (T6.9): F7 an evidence sentence with `acceptance` and `superseded by` waives the required acceptance result; F9 a tagged merge of main attributes another track's code to the current track; F10 `history_files` reports files that did not change after the role baseline; F12 a later receipt whose baseline is not an ancestor of its audited head covers an unaudited change (review-a-fe0ceb0). OBSOLETE (no code change) 5e13647
  - Evidence: a tagged merge of main fails the final acceptance and names the merged file; `history_files` returns only the changed file; a receipt whose baseline is not an ancestor fails (probes of 2026-12-24). The F7 waiver lives only on the unmerged branch fad3b69.
- [x] Track base fallbacks: F8 and P1 the fallback matches the track id as a substring, so it misses the prefix-tag form and can pass unearned; P2 a body mention of the track id picks a foreign commit as the oldest track commit; N1 plan wording says oldest track commit where the code uses its parent (review-a-fe0ceb0, review-a-duel-fe0ceb0). 0326f95
  - Evidence: Review A passed at 9ed0ebe (run 15589) and Review B passed at e59b55d (run 15635); merged in 0326f95; live 2026-12-23 14:17:02 +07.
  - 47 test files that read a changed file pass on 0326f95, with the registry test, and CI passed. The N1 plan wording is a separate open item below.
- [x] Close-on-green: F11 rejects an acceptance that failed only a machine check because it demands `status: pass` before checking `criteria_all_pass` and `machine_check_only` (review-a-fe0ceb0). 7bf6277
  - Evidence: the second round of Review A (run 15551) and Review B (run 15552) passed at 7514f49; merged in 7bf6277; installed live 2026-12-23 11:50:52 +07; CI run 51250455425 on 7bf6277 passed.
  - 47 test files pass on the merge, with the registry test; test_close_on_green.py has 28 tests.
  - `bin/install-measure-skill --check` lists only the two live edits of measure-jr-green.md and measure-ux-browser-review.md; both files are byte-identical before and after the install.
  - Installed script on a fixture: a machine-only failure ends `PREREQ PASS (no phase acceptance: closed on green, ...)`; a test file in the repair ends `PREREQ FAIL: close-on-green: ... the repair changes a test or a gate setting, or the spec: tests/test_app.py. Fix: run the acceptance again`.
- [x] Plan record: F13 the historical six-failure Red SHA in `measure_fast_check_order_20261222/plan.md` is 2a90cc6, not 6e34a26 (review-a-fe0ceb0). OBSOLETE (no code change) 5e13647
  - Evidence: neither 2a90cc6 nor 6e34a26 is in measure_fast_check_order_20261222/plan.md.
- [x] F8 (review run 15284, `review-a-10a084e.json`): The prerequisite check discards the failure details from the gate helpers. Show the command, exit code, and final output for a failed machine gate. OBSOLETE (no code change) 5e13647
  - Evidence: `gate_command` returns the command, the exit code, and the last 30 lines; test_prereq.py test_a_failing_check_prints_its_last_thirty_lines passes.
- [x] F10 (review run 15291, `review-a-9efba21.json`): The prerequisite check records a gate state before its state check. A gate that changes tracked source reports pass plus a dirty-tree failure. Report the gate as invalid when its state check fails. 6ba161f
  - Evidence: test_prereq.py test_a_gate_that_changes_the_tree_is_no_pass passed at 6ba161f; the same test fails with that fix reverted, with `PROJECT_LINT: pass` while the run failed on the dirty tree.
- [x] F11 (review run 15299, `review-a-e4984b4.json`): `agents/measure-phase-acceptance.md` says reuse comes from an earlier commit. A second run at the same HEAD also reports reuse and names that commit. Use "the commit where the gate ran". 6ba161f
- [x] Flake rule F4 (review run 15409, `review-a-9ef049e.json`): A test name in any registry cell counts as an existing flake row. Match the Item cell only. 6ba161f
  - Evidence: test_flake_rule.py test_a_name_in_another_cell_is_no_open_row passed at 6ba161f; the same test fails with that fix reverted, with "already has an open row".
  - [x] Flake rule reach: The adversarial role gate and the final-acceptance lint and checks reruns have no flake rule. → moved to measure_machine_checks_followups3_20261224 2d09055
- [x] Flake rule reuse read: The reuse path reads `measure/tech-debt.md` without an `OSError` guard (`measure_interphase_checks.py:1464` at 2066774). An unreadable registry stops the second run with no `PREREQ` line. It fails closed. 6ba161f
  - Evidence: test_project_tests_reuse.py test_a_reuse_with_an_unreadable_registry_still_prints_its_row passed at 6ba161f; the same test fails with that fix reverted, with a traceback.
- [x] Close-on-green N1 (review B at 7514f49): `gate_run_paths` reads a shell script with no `OSError` guard. An unreadable script ends with a traceback and no `PREREQ` line. It fails closed. 6ba161f
  - Evidence: test_close_on_green.py test_an_unreadable_gate_script_refuses passed at 6ba161f; the same test fails with that fix reverted, with no message. The run refuses; it never passes.
- [x] Close-on-green N2 (review B at 7514f49): `load_results` calls `path.stat()` with no `OSError` guard. A dangling link at a result name ends with a traceback. It fails closed. → moved to measure_machine_checks_followups3_20261224 2d09055
  - Reverted 2026-12-24 (item 15): the round-2 verdict line was removed, so a dead link stops the run as the installed code does. `lost_result_links` is gone with it. A verdict line needs every reader of the result files to agree.
- [x] Close-on-green N3 (review B at 7514f49): a second `--close-on-green` run at one head reads its own close record as a failed acceptance. Skip a record that holds `closed_on_green`. 6ba161f
  - Evidence: test_close_on_green.py test_a_second_close_run_at_one_head_passes passed at 6ba161f; the same test fails with that fix reverted, with "has status 'pass', not 'fail'".
  - [x] Close-on-green limit, exclusions: an exclusion inside a wrapper script, through another variable, or cut by hand from a gate that only the environment gives is not seen. → moved to measure_machine_checks_followups3_20261224 2d09055
  - [x] Close-on-green limit, gate scripts: a script name that a variable or a glob builds is not seen. → moved to measure_machine_checks_followups3_20261224 2d09055
  - [x] Close-on-green limit, closeout: closeout accepts any passing final-acceptance record and does not check the commit that it covers. → moved to measure_machine_checks_followups3_20261224 2d09055
  - Kept open, 2026-12-24: the one fix read every second path, because `raw_changes` reads pairs and the call added `--name-only`. With correct parsing it still refused many past closeouts: the generated folder, other cards' files on main, and the archive move. After the archive, `run the final acceptance again` has no path, because measure_prereq.py reads only measure/tracks/<track>. The check was removed and the installed behaviour is restored.
  - [x] Close-on-green limit, findings: a blocking finding that only names a listed gate counts as a machine check. → moved to measure_machine_checks_followups3_20261224 2d09055
- [x] Installed role edits: fold the live edits of `measure-jr-green.md` and `measure-ux-browser-review.md` into source and keep the skill plus the `measure-*` roles under the word limit. Until then, later source changes to these two files do not reach the installed copies. c3ec19c
  - Evidence: Review A (run 15875) and Review B (run 15876) passed at 9220918; merged in c3ec19c; live 2026-12-23 19:56:41 +07, and `bin/install-measure-skill --check` prints "No differences".
  - 33 test files that read a changed file pass on c3ec19c, with the registry test. The skill plus the `measure-*` roles hold 25108 words.
- [x] Role edits, review A F1 (run 15875, Major): restore the quota stop values in the quota line of `agents/measure-orchestrator.md`. The word cut removed them, and no source file states them. Keep the word limit. 6ba161f
  - Evidence: test_role_facts.py test_the_orchestrator_states_the_quota_stops passed at 6ba161f. The line reads "Claude and Codex stop at 95 %, Daniel 2026-11-29; Ark by its daily budget". Other words of the same file paid 5 words, so the count stays at 25125.
- [x] Role edits, review A F6 (run 15875): `agents/measure-ux-browser-review.md` says "Daniel's link" and gives no link. Give the link or remove the words. 6ba161f
  - Evidence: test_role_facts.py test_the_ux_role_names_no_link_it_does_not_give passed at 6ba161f.
  - [x] Role edits, review B F1 (run 15876), also review A F3: no file states the typical size of the exclusion list. → moved to measure_machine_checks_followups4_20261224 2d09055
  - [x] Role edits, review A F2: `references/dsh.md` no longer says that `subagent_fork` is untested. → moved to measure_machine_checks_followups4_20261224 2d09055
  - [x] Role edits, review A F4: the orchestrator prompt no longer says that the PM report counts accepted tasks by `--tag`. → moved to measure_machine_checks_followups4_20261224 2d09055
  - [x] Role edits, review A F5: no text states the naming scheme of the anti-pattern catalog entries. → moved to measure_machine_checks_followups4_20261224 2d09055
- [x] Role edits, review A F7: "Each one is nonblocking, unless it stops a user" can disagree with the Blocker rule of the UX role. Say when a listed fault blocks. 6ba161f
  - Evidence: the line now reads "unless the Blocker rule below names it". test_role_facts.py test_a_listed_ux_fault_defers_to_the_blocker_rule passed at 6ba161f.
- [x] Role edits, review B handoff: "Change the sister pages also" in `agents/measure-jr-green.md` can make the Green scope larger than the changed page. Decide on the sentence. 6ba161f
  - Evidence: the line now reads "Change sister pages only when the task names them". test_role_facts.py test_the_green_scope_does_not_reach_past_the_task passed at 6ba161f.
  - [x] Before closeout: the copied review B result of the role-edit fold under `measure/runs/` (git-ignored) holds names that must not be published; remove them before any force-add. → moved to measure_machine_checks_followups5_20261224 2d09055
  - [x] Lane files: an untagged commit after the last commit or record of a card counts for no card. → moved to measure_machine_checks_followups5_20261224 2d09055
  - [x] Lane files: there is no walk of the side line without a main or master ref, or after a squash, rebase, or fast-forward. → moved to measure_machine_checks_followups5_20261224 2d09055
- [x] `measure_exclusions.py` does not check the form of `--track`, as the prerequisite script does (review B N1). 6ba161f
  - Evidence: test_exclusions.py test_a_track_that_is_not_an_id_is_a_usage_error passed at 6ba161f; the same test fails with that fix reverted, with "no base commit" for `../etc`.
- [x] Review B at e59b55d, N2: the exclusions script stops with `ERROR:` when a commit that mentions the card shares no history with the base. Report no base commit. OBSOLETE (no code change) 5e13647
  - Evidence: the script prints `no base commit for track <id>` and exits 2; no `ERROR:` line.
  - [x] Review B at e59b55d, N4: the `history_base` docstring says an exact base takes a commit with no parent; the track base refuses it. Correct the docstring. → moved to measure_machine_checks_followups5_20261224 2d09055
  - [x] Review B at e59b55d, N5: a first work commit with no card id, before the commit that adds the card folder, stays outside each range. → moved to measure_machine_checks_followups5_20261224 2d09055
- [x] N1 of the earlier fallback review: the plan of measure_fast_check_order_20261222 says oldest track commit, and the code uses its parent. OBSOLETE (no code change) 2d09055
  - Evidence: the fast-check plan no longer holds the words `oldest track commit`.
- [x] Tests and reviewers must never write the live lane state file (it happened twice). Each run sets `MEASURE_LANE_STATE`. OBSOLETE (no code change) 2d09055
  - Evidence: each test that runs the scripts sets MEASURE_LANE_STATE; the live file kept its mtime of 01:07 through these runs.
  - [x] The hourly install job installs local `main`, so a merge with no test result and no push can go live (2026-12-23 14:17). Test a merge in a worktree before `main` moves, or install pushed commits only. → moved to measure_machine_checks_followups5_20261224 2d09055
  - [x] Lane files: the span rule takes commits that other cards record, so a list can be wide and a passed result can go stale. Fix it with no rule that lets the text of another card remove a file (review A at e30309d). → moved to measure_machine_checks_followups5_20261224 2d09055
  - [x] Lane files: with an older card of the same short name, the own dateless tag of a card drops when its folder is committed after that work (review A at e30309d, probe P3). → moved to measure_machine_checks_followups5_20261224 2d09055
  - [x] Lane files: a card with a short name such as `chore` can still take each `chore:` subject. → moved to measure_machine_checks_followups5_20261224 2d09055

## Round 1 of the reviews, 2026-12-24

Fix commit 6ba161f; Review A run 16160 and Review B run 16161 both failed. One fix round follows on the same branch.

- [x] Round 1 of the reviews, answered. 4646330

  - [x] Review A F1 and F2, Review B F1 and F4: the stale-final-acceptance check read every second path and refused many past closeouts. The check is removed. Item 19 is moved to measure_machine_checks_followups3_20261224 with its reason. 4646330
  - [x] Review A F3 (also Review B N5, review A at 6b239ec): a side file in the runs folder must not refuse the gate. A list of findings and a truncated file of another phase do not refuse; they name nothing. A dangling link at a role result name does refuse, in the round-2 fix. Only a role with no readable result refuses. 4646330
  - Evidence: test_prereq.py test_a_side_file_in_the_runs_folder_does_not_refuse (3 forms) and test_an_unreadable_result_with_no_readable_pass_refuses. Round 2 closed the one gap: a truncated file is not named, as Review A round 2 N1 says.
  - The round-1 sentence said that a truncated file is always named as a warning. It was false in the standing return and for a role that is not required.
  - [x] Review A N1, Review B F3: the plan named 5e13647 as the fix commit, and 5e13647 holds only plan.md and spec.md. It now names the fix commit, and each test claim is one that ran there. 4646330
  - [x] Review A N2 and Review B N10: the counts line said 21, 14 and 8; it now says 12 fixed, 18 kept open and 11 obsolete, which its own lists hold. 4646330
  - [x] Review A N3: `stale_acceptance` returned no fault when git could not compare. The function is removed with item 19, so the item is obsolete. OBSOLETE
  - [x] Review A N4: the stale test cases passed by the number and order of the paths, so they did not show F1. The test file is removed with item 19. OBSOLETE
  - [x] Review A N5: spec criterion 5 was not met. It holds after this round, with the count lines in this report. 4646330
  - [x] Review B N1: a submodule pointer bump with `.gitmodules ignore=all` passed the stale check, and the base passed it also. The check is removed. OBSOLETE
  - [x] Review B N2: an older failing record could replace the stale reason, and the loop kept the last message. The stale reason is removed. OBSOLETE
  - [x] Review B N3: `stale_acceptance` returned a pass when the read, `rev-parse HEAD`, or the diff failed. The function is removed. OBSOLETE
  - [x] Review B N4: `stale_acceptance` read only `audited_head_sha`; `measure_prereq.py` also accepts `audited_head`. The function is removed. OBSOLETE
  - [x] Review B N6: `unread_results` held a dead first set, because `canon_role` got a path. The dead set is removed this round. 4646330
  - [x] Review B N7: `measure_flake.py` no longer prints "needs its own fix card" for a row with a wrong cell count. The line is advisory and no gate state changes. A fix needs a cell-count rule for three row forms. → moved to measure_machine_checks_followups4_20261224 2d09055
  - [x] Review B N8: `load_results` raises `UnicodeDecodeError` for a result that is not UTF-8. The base code did the same. The catch is `ValueError` wide. → moved to measure_machine_checks_followups4_20261224 2d09055
  - [x] Review B N9: the stale and gate-script messages printed file names raw, so a name with a line break can add an output line. The stale message is gone. The gate-script message stays and names a repository path. → moved to measure_machine_checks_followups4_20261224 2d09055

## The test files of this round, 2026-12-24

Each file ran on 4646330 alone, to the end, with `MEASURE_LANE_STATE` under `/var/tmp`. The count line is from that file's own output.

- 22 Python suites printed `OK`: test_prereq.py `Ran 98 tests`, test_close_on_green.py `Ran 32 tests`, test_lanes.py `Ran 79 tests`, test_checker.py `Ran 56 tests`, test_exclusions.py `Ran 30 tests`, test_role_gate_heavy_run.py `Ran 25 tests`, test_asset_card.py `Ran 17 tests`, test_gate_track_scope.py `Ran 19 tests`, test_red_track_scope.py `Ran 19 tests`, test_project_tests_reuse.py `Ran 15 tests`, test_green_gate_review_task.py `Ran 15 tests`, test_flake_rule.py `Ran 11 tests`, test_fixture_paths.py `Ran 9 tests`, test_closeout_deferred_generated.py `Ran 9 tests`, test_gap_closing_red.py `Ran 7 tests`, test_generated_gates_json.py `Ran 7 tests`, test_legacy_findings.py `Ran 6 tests`, test_result_block_form.py `Ran 6 tests`, test_role_facts.py `Ran 6 tests`, test_subbox_sha.py `Ran 6 tests`, test_disposition_ids.py `Ran 3 tests`, test_git_names.py `Ran 3 tests`.
- 17 shell suites printed `FAIL=0`: test_s3_adversarial.sh `107 checks`, test_s3_dispositions_docs.sh `98 checks`, test_s2_adversarial.sh `94 checks`, test_s2_role_docs.sh `90 checks`, test_audit_role_gate_allow.sh `88 checks`, test_s4_doc_drift.sh `34 checks`, test_trial-side-b-prompt-fixes.sh `32 checks`, test_trial-side-b-prompts.sh `28 checks`, test_s6_fast_check_order.sh `26 checks`, test_s5_late_finding_stop.sh `24 checks`, test-trial-side-b-install.sh `21 checks`, test-maker-pair-green-first.sh `16 checks`, test-maker-pair-green-first-adversarial.sh `10 checks`, test-install.sh 2 PASS, test-reference.sh 5 PASS, test-closeout-registry.sh 4 PASS, test-uninstall.sh 1 PASS.
- tests/dsh/test-registry.sh: 15 PASS, 0 FAIL.

## Round 2 of the reviews, 2026-12-24

Review A run 16224 failed 7b74d08 on F4. Review B passed. Same branch; no merge, push, or install.

- [x] Round 2 of the reviews, answered. 2d09055

  - [x] Review A F4: a link at a role result name that cannot be followed stopped the run with no PREREQ line. Round 2 gave it a line in `run()`. Round 3 showed that closeout reads the same folder and met the link with a traceback, so the line covered one reader only. Round 3 reverted it: a dead link now stops the run as the installed code does, and item 15 is moved to measure_machine_checks_followups3_20261224. 01648c3
  - Evidence at this HEAD: test_prereq.py test_a_dead_link_stops_the_run_as_the_installed_code_does (5 names) and test_a_dead_link_beside_a_standing_pass_stops_the_run; test_close_on_green.py test_a_dead_link_stops_the_closeout_as_the_installed_code_does (3 names) and test_a_dead_link_stops_the_light_closeout_role_check. Each asserts a non-zero exit, as the installed code gives. The round-2 tests are removed with the reverted line.
  - [x] Review A round 2 N2 and Review B round 2 N7: each finished or obsolete item now carries `[x]` and each kept-open item moved to the three split cards (measure_machine_checks_followups3_20261224, measure_machine_checks_followups4_20261224, measure_machine_checks_followups5_20261224); no open box stays on this card. 2d09055
  - [x] Review A round 2 N1: the sentence that a truncated file is always named as a warning is corrected. 2d09055
  - [x] Review B round 2 N1 to N7, and Review B round 1 N7 to N9: added as one line each on the three split cards (measure_machine_checks_followups3_20261224, measure_machine_checks_followups4_20261224, measure_machine_checks_followups5_20261224). 2d09055

## The test files of round 2, 2026-12-24

Each file ran on 141aa55 alone, to the end, with `MEASURE_LANE_STATE` under `/var/tmp`. The count line is from that file's own output. All 46 files exited 0.

- 22 Python suites printed `OK`: test_prereq.py `Ran 102 tests`, test_lanes.py `Ran 79 tests`, test_checker.py `Ran 56 tests`, test_close_on_green.py `Ran 32 tests`, test_exclusions.py `Ran 30 tests`, test_role_gate_heavy_run.py `Ran 25 tests`, test_asset_card.py `Ran 17 tests`, test_gate_track_scope.py `Ran 19 tests`, test_red_track_scope.py `Ran 19 tests`, test_project_tests_reuse.py `Ran 15 tests`, test_green_gate_review_task.py `Ran 15 tests`, test_flake_rule.py `Ran 11 tests`, test_fixture_paths.py `Ran 9 tests`, test_closeout_deferred_generated.py `Ran 9 tests`, test_gap_closing_red.py `Ran 7 tests`, test_generated_gates_json.py `Ran 7 tests`, test_legacy_findings.py `Ran 6 tests`, test_result_block_form.py `Ran 6 tests`, test_role_facts.py `Ran 6 tests`, test_subbox_sha.py `Ran 6 tests`, test_disposition_ids.py `Ran 3 tests`, test_git_names.py `Ran 3 tests`.
- 17 shell suites printed `FAIL=0`: test_s3_adversarial.sh `107 checks`, test_s3_dispositions_docs.sh `98 checks`, test_s2_adversarial.sh `94 checks`, test_s2_role_docs.sh `90 checks`, test_audit_role_gate_allow.sh `88 checks`, test_s4_doc_drift.sh `34 checks`, test_trial-side-b-prompt-fixes.sh `32 checks`, test-trial-side-b-prompts.sh `28 checks`, test_s6_fast_check_order.sh `26 checks`, test_s5_late_finding_stop.sh `24 checks`, test-trial-side-b-install.sh `21 checks`, test-maker-pair-green-first.sh `16 checks`, test-maker-pair-green-first-adversarial.sh `10 checks`, test-install.sh 2 PASS, test-reference.sh 5 PASS, test-closeout-registry.sh 4 PASS, test-uninstall.sh 1 PASS.
- tests/dsh/test-registry.sh: 15 PASS, 0 FAIL.

## Round 3 of the reviews, 2026-12-24

Review A run 16259 failed 01648c3 on F4, the closeout path. Two patch rounds were used, so no third patch follows. Same branch; no merge, push, or install.

- [x] Review A F4: the round-2 line covered `run()` only, so closeout met a dead link with a traceback. Reverted: a dead link now stops the run as the installed code does, `lost_result_links` is gone, and item 15 is moved to measure_machine_checks_followups3_20261224. d890434
  - Evidence at this HEAD: every dead-link case of the round-2 and round-3 tables exits non-zero, as the installed code does. test_prereq.py test_a_dead_link_stops_the_run_as_the_installed_code_does (review-a-rerun, ux-browser-review-x, phase-acceptance-zz, final-acceptance-zz, adversarial-testing) and test_a_dead_link_beside_a_standing_pass_stops_the_run; test_close_on_green.py test_a_dead_link_stops_the_closeout_as_the_installed_code_does (3 names) and test_a_dead_link_stops_the_light_closeout_role_check.
- [x] The truncated and list-form side files still do not refuse: test_prereq.py test_a_side_file_in_the_runs_folder_does_not_refuse (3 forms), and test_an_unreadable_result_with_no_readable_pass_refuses. d890434
- [x] Review A round 3 N1: a dangling link whose name does not start with a role passes, as installed; the naming contract is `<role>-<short-head>.json`. No change. d890434
- [x] Review A round 3 N2: the evidence line that named the removed test is corrected. d890434

## The test files of round 3, 2026-12-24

Each file ran alone, to the end, with `MEASURE_LANE_STATE` under `/var/tmp`. The count line is from that file's own output. All 39 files exited 0.

- 22 Python suites printed `OK`: test_prereq.py `Ran 99 tests`, test_lanes.py `Ran 79 tests`, test_checker.py `Ran 56 tests`, test_close_on_green.py `Ran 34 tests`, test_exclusions.py `Ran 30 tests`, test_role_gate_heavy_run.py `Ran 25 tests`, test_gate_track_scope.py `Ran 19 tests`, test_red_track_scope.py `Ran 19 tests`, test_asset_card.py `Ran 17 tests`, test_project_tests_reuse.py `Ran 15 tests`, test_green_gate_review_task.py `Ran 15 tests`, test_flake_rule.py `Ran 11 tests`, test_closeout_deferred_generated.py `Ran 9 tests`, test_fixture_paths.py `Ran 9 tests`, test_gap_closing_red.py `Ran 7 tests`, test_generated_gates_json.py `Ran 7 tests`, test_legacy_findings.py `Ran 6 tests`, test_result_block_form.py `Ran 6 tests`, test_role_facts.py `Ran 6 tests`, test_subbox_sha.py `Ran 6 tests`, test_disposition_ids.py `Ran 3 tests`, test_git_names.py `Ran 3 tests`.
- 17 shell suites printed `FAIL=0`: test_s3_adversarial.sh `107 checks`, test_s3_dispositions_docs.sh `98 checks`, test_s2_adversarial.sh `94 checks`, test_s2_role_docs.sh `90 checks`, test_audit_role_gate_allow.sh `88 checks`, test_s4_doc_drift.sh `34 checks`, test_trial-side-b-prompt-fixes.sh `32 checks`, test_trial-side-b-prompts.sh `28 checks`, test_s6_fast_check_order.sh `26 checks`, test_s5_late_finding_stop.sh `24 checks`, test-trial-side-b-install.sh `21 checks`, test-maker-pair-green-first.sh `16 checks`, test-maker-pair-green-first-adversarial.sh `10 checks`, test-install.sh 2 PASS, test-reference.sh 5 PASS, test-closeout-registry.sh 4 PASS, test-uninstall.sh 1 PASS.
- tests/dsh/test-registry.sh: 15 PASS, 0 FAIL.

## Merge of main and the card split, 2026-12-24

Merged origin/main a9ef103 into the branch with no conflict. Main changed measure_interphase_checks.py, measure_lanes.py, measure_exclusions.py, tests/dsh/test-registry.sh, SKILL.md and tests; both sides keep their behaviour. Trimmed the skill and role text to 25124 words after the merge.

The 29 open lines moved to measure_machine_checks_followups2_20261224 are split into three cards: measure_machine_checks_followups3_20261224 (10 items, 2 tasks), measure_machine_checks_followups4_20261224 (10 items, 2 tasks), and measure_machine_checks_followups5_20261224 (9 items, 3 tasks). Board lists them in that order.


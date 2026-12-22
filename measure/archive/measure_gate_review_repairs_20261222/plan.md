# Plan: Repair the gate review findings

Status: done 2026-12-22, created 2026-12-22. Light card: no spec, no review, no gates.

Source: review run 15124 of `2a13520` (`measure/runs/measure_gate_run_cuts_20261222/review-a-2a13520.json`) and the PM decisions of 2026-12-22. Each repair is small and has its test first.

## Phase 1

- [x] F1: Review B is required when a fix after its pass changes sensitive paths, or with `--sensitive-fix`, also when the strategy marks it not applicable. `bf515b0`
  - Evidence: test_sensitive_fix_requires_review_b_that_the_strategy_skips. The test failed before the change and passes after it.
- [x] F2: A test-only fix or redesign counts as a fix round. `bf515b0`
  - Evidence: test_a_test_only_fix_counts_as_a_fix_round. The test failed before the change and passes after it.
- [x] F3: The reuse key of `PROJECT_TESTS` includes the runner. `bf515b0`
  - Evidence: test_run_again_through_another_runner. Contested by the PM: a changed environment still reuses a pass. The test failed before the change and passes after it.
- [x] F4: A tracked file that git hides (assume-unchanged or skip-worktree) stops the reuse and the record. `bf515b0`
  - Evidence: test_a_file_that_git_hides_stops_the_reuse_and_the_record. The test failed before the change and passes after it.
- [x] F5: A file with an executable mode is never an asset. `bf515b0`
  - Evidence: test_an_executable_file_is_never_an_asset, test_a_removed_executable_file_is_a_code_change. The test failed before the change and passes after it.
- [x] F6: `.rst` and `.adoc` files are documents. `bf515b0`
  - Evidence: test_rst_and_adoc_files_are_documents. The test failed before the change and passes after it.
- [x] F7: `track-scope` of advantage-pr reads the `Paths` line from the plan at the head of the range. `7013f1412`
  - Evidence: test_the_paths_line_comes_from_the_plan_at_the_head_of_the_range (advantage-pr). The test failed before the change and passes after it.
- [x] F8: The final-acceptance prerequisite check uses the scope of `track-scope`, fails with no track base, and sees an edit inside a merge. `bf515b0`
  - Evidence: test_final_acceptance_uses_the_paths_of_track_scope, test_final_acceptance_with_no_track_base_fails, test_final_acceptance_sees_an_edit_inside_a_merge. The test failed before the change and passes after it.

Second fix round: review run 15171 of `2de80d2` failed (`measure/runs/measure_gate_review_repairs_20261222/review-a-2de80d2.json`). F3 is withdrawn. F4, F6 and F7 are closed. Each repair closes the class of the finding.

- [x] R2 F1: A change of a sensitive path after an audited head of the phase requires Review B, also when the strategy skipped it. `ec859fd`
  - Evidence: test_sensitive_fix_requires_review_b_that_the_strategy_skips, test_a_failed_result_with_no_audited_head_requires_review_b. Live 2026-12-22 22:22:28, merge `5bf75db`, CI run 51094665820 passed.
- [x] R2 F2: The round count and card-type use one definition of a record path. `ec859fd`
  - Evidence: test_a_test_only_fix_counts_as_a_fix_round, test_a_record_change_is_no_fix_round. Live 2026-12-22 22:22:28, merge `5bf75db`, CI run 51094665820 passed.
- [x] R2 F5: A file with an executable mode at any commit of the range is never an asset. `ec859fd`
  - Evidence: test_an_executable_mode_at_any_commit_of_the_range_is_code, test_an_executable_mode_on_a_merged_branch_is_code, test_a_symbolic_link_is_never_an_asset. Live 2026-12-22 22:22:28, merge `5bf75db`, CI run 51094665820 passed.
- [x] R2 F8a: The final-acceptance check compares the two endpoint trees only. `ec859fd`
  - Evidence: test_final_acceptance_compares_the_two_endpoint_trees, test_final_acceptance_sees_an_edit_inside_a_merge. Live 2026-12-22 22:22:28, merge `5bf75db`, CI run 51094665820 passed.
- [x] R2 F8b: A path name that the parser cannot carry fails the check, and no reader shortens a name. `ec859fd and 4da23f8`
  - Evidence: test_final_acceptance_refuses_a_path_that_a_line_cannot_carry, test_a_path_name_never_makes_a_last_line_of_its_own, test_a_path_name_never_adds_a_card_line, test_git_names.py. Live 2026-12-22 22:22:28, merge `5bf75db`, CI run 51094665820 passed.
- [x] R2 F12: With `--exclude`, a word that would still pick up an excluded file makes the gate refuse. `ec859fd and 4da23f8`
  - Evidence: test_a_glob_or_folder_that_still_picks_up_the_file_is_refused, test_two_overlapping_globs_are_refused, test_a_folder_glob_that_holds_the_file_is_refused, test_a_folder_is_no_exclusion, test_exclude_keeps_every_other_word_as_written, test_exclude_never_leaves_a_runner_with_no_test_file. Live 2026-12-22 22:22:28, merge `5bf75db`, CI run 51094665820 passed.

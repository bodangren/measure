# Spec: Follow-ups of the lane database rule

Source: Review B of `84ba6b5` (lanes card) and the open items of `measure_lanes_missed_matches_20261224`, reviewed on 2026-12-24. Spec review `spec-review-425611a.json` (run 17168) failed the single-quoted index proposal.

## Goal

Close the open lane-rule follow-ups that can be fixed without new refusals and without a higher lane for code that is already safe.

## Open item

### 1. README drift test fails on main

- `tests/readme/test-readme-heavy-run.sh` passes on the current `main` worktree.
- The fix changes only the test's normalization or baseline logic. It does not change the README content.
- An unrelated README edit must still make the comparison fail (F3 from spec review 17168).

Acceptance:
- `bash tests/readme/test-readme-heavy-run.sh` exits 0 on the worktree HEAD.
- A test case or manual probe shows that an unrelated README content change still fails the normalized comparison.

## Kept accepted (non-regression)

- `UPDATE`, `INSERT`, and `DROP INDEX` statements stay outside the `CREATE INDEX` detector. They do not make `phase_acceptance` true by themselves.
- Double-quoted, backtick-quoted, bracket-quoted, and bare index names still make `phase_acceptance` true.

## Closed without a code change

- Single-quoted index name (`CREATE INDEX 'by lemma' ON words (lemma)`) — closed, not worth a fix (F1, spec review 17168). `measure_lanes.py` reads the whole file body (`requirements` uses `content(path, body)` at line 382), not changed lines, so matching this rare SQL form would add a phase-acceptance step to unrelated edits in files that already contain such a statement. F2 (fixture used a full-lane path) dropped with it.
- `e1bc1f1 N3` (program under `measure/` that deletes files with `shutil.rmtree` reads standard): not worth a fix. Detecting `shutil.rmtree` by text cannot tell a real call from a comment or string; Review A (runs 16253, 16262) showed read-only previews that would read full. Probe: `content_reason` is `None`, lane is `standard`.
- `e1bc1f1 N4` (line over 5000 characters not read): not worth a fix. Long lines are dropped to avoid reading built or minified files as full; reading them would raise lanes.
- `F7` (Stripe call in a help string reads Full): not worth a fix. The match is a real Stripe API shape (`stripe.taxIds.create`); removing it risks a false negative that drops a required review.
- Access rule in a plain logic file: not a code fix. The lane rules read path and code shapes; a pure access rule with no known shape needs a person to raise the lane.
- `.service` unit with no sign-in or migration word reads standard (rest of `e1bc1f1 N1`): not worth a fix. `.service` content is not read by the program-content rules, and a content rule for systemd units is niche.

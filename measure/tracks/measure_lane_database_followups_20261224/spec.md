# Spec: Follow-ups of the lane database rule

Source: Review B of `84ba6b5` (lanes card) and the open items of `measure_lanes_missed_matches_20261224`, reviewed on 2026-12-24.

## Goal

Close the open lane-rule follow-ups that can be fixed without new refusals and without a higher lane for code that is already safe.

## Open items

### 1. Single-quoted index name gets no phase acceptance

- A standard-lane phase whose product file holds a `CREATE INDEX` statement with a single-quoted index name gets `phase_acceptance: true`.
- Example: `CREATE INDEX 'by lemma' ON words (lemma)`.
- The same holds when the statement is in a SQL context that `INDEX_RE` already reads (line start, `exec`/`query`/`sql` call, or a quoted SQL string).

Acceptance:
- `requirements("standard", ["db/schema.sql"], body={"db/schema.sql": "CREATE INDEX 'by lemma' ON words (lemma)\n"}, changed={"db/schema.sql": "CREATE INDEX 'by lemma' ON words (lemma)\n"})["phase_acceptance"]` is `True`.

### 2. README drift test fails on main

- `tests/readme/test-readme-heavy-run.sh` passes on the current `main` worktree.
- The fix changes only the test's normalization or baseline logic. It does not change the README content.

Acceptance:
- `bash tests/readme/test-readme-heavy-run.sh` exits 0 on the worktree HEAD.

## Kept accepted (non-regression)

- `UPDATE`, `INSERT`, and `DROP INDEX` statements stay outside the `CREATE INDEX` detector. They do not make `phase_acceptance` true by themselves.
- Double-quoted, backtick-quoted, bracket-quoted, and bare index names still make `phase_acceptance` true.
- A text that only names `INDEX` in a non-SQL position does not make `phase_acceptance` true.
- The fix does not add a new full-lane reason and does not remove an existing review or acceptance.

## Closed without a code change

These items from `measure_lanes_missed_matches_20261224` were checked against `main` (HEAD 2ffc3fd5) and closed:

- `e1bc1f1 N3` (program under `measure/` that deletes files with `shutil.rmtree` reads standard): not worth a fix. Detecting `shutil.rmtree` by text cannot tell a real call from a comment or string; Review A (runs 16253, 16262) showed read-only previews that would read full. Probe: `content_reason` is `None`, lane is `standard`. A higher lane would add runs.
- `e1bc1f1 N4` (line over 5000 characters not read): not worth a fix. Long lines are dropped to avoid reading built or minified files as full; reading them would raise lanes. Probe: a signal only on a 6000-char line is missed, but the same text with an import line is still detected; the tradeoff is deliberate.
- `F7` (Stripe call in a help string reads Full): not worth a fix. The match is a real Stripe API shape (`stripe.taxIds.create`); removing it risks a false negative that drops a required review. Probe: `.md` is not read; `.ts`/`.py` string with the same call reads full because the content rule reads code text, not string intent.
- Access rule in a plain logic file: not a code fix. The lane rules read path and code shapes; a pure access rule with no known shape needs a person to raise the lane. This is the documented limit from the lanes card.
- `.service` unit with no sign-in or migration word reads standard (rest of `e1bc1f1 N1`): not worth a fix. `.service` content is not read by the program-content rules, and a content rule for systemd units is niche; adding it risks new refusals or higher lanes. Probe: `full_path` is `False`, `is_code` is `True`, lane is `standard`.

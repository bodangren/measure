# Plan: Follow-ups of the lane database rule

Status: planned, created 2026-12-24.

- Paths: tests/readme/test-readme-heavy-run.sh
- Spec: [./spec.md](./spec.md)

Closeout: merged at c0ce1fc06a34a1d95d5e946e91cd3feb51b2feef; CI run 51634584340 (success, green). Closed 2026-12-25.

Source: Review B of `84ba6b5`, carried from `measure_lanes_by_risk_20261223` after its round limit. No access, data, or user-step fault. Also holds the open items of `measure_lanes_missed_matches_20261224` after a probe on main (HEAD 2ffc3fd5, 2026-12-24). Spec review 17168 (spec-review-425611a.json) rejected the single-quoted index code change.

## Phase 1: Follow-ups

- [x] Confirm non-regression: application `UPDATE`, `INSERT`, and `DROP INDEX` stay outside the `CREATE INDEX` detector (final acceptance N2 of `measure_lanes_by_risk_20261223`). (425611a8)
  - Evidence: probe on main at 2ffc3fd5 with `measure_lanes.INDEX_RE` returned no match for `UPDATE words SET lemma='x'`, `INSERT INTO words VALUES (1)`, `DROP INDEX by_lemma`, and `DROP INDEX IF EXISTS by_lemma`; `CREATE INDEX by_lemma ON words (lemma)` still matches. No code change.
- [x] Single-quoted index name (`CREATE INDEX 'by lemma' ON words (lemma)`) — closed, not worth a fix. (8ec2bef6)
  - Reason (F1, spec review 17168): `measure_lanes.py` reads the whole file body (`requirements()` uses `content(path, body)` at line 382, not changed lines), so detecting this rare SQL form would add a phase-acceptance step to unrelated edits in files that already contain such a statement. That raises lane cost.
  - F2 (fixture used a full-lane path) dropped with it.
  - Probe on main at 2ffc3fd5: `INDEX_RE.search` returns no match; `requirements("standard", ["db/schema.sql"], body/changed with that SQL)` returns `phase_acceptance: False`.
- [x] Fix the stale README drift test `tests/readme/test-readme-heavy-run.sh` (d43faeb1).
  - All 12 checks passed after the merge at 41ca9ab0. An extra heading in a temporary copy failed only `readme-nothing-else-moves` (exit 1).
  - Evidence: `bash tests/readme/test-readme-heavy-run.sh` fails on main at 2ffc3fd5 because Edit guard and Role spawn routes bullets changed after baseline `cd3c41b`; the test normalizes only the intro line.
  - Fix scope: test normalization/baseline only; no README content change.
  - Criterion (F3, spec review 17168): an unrelated README edit must still make the comparison fail.

## Closed from measure_lanes_missed_matches_20261224 (no code change)

- [x] N3 `shutil.rmtree` under `measure/` reads standard — not worth a fix. Text match cannot distinguish call/comment/string; read-only previews would read full (Review A runs 16253, 16262). Would raise lane. (425611a8)
- [x] N4 line over 5000 characters not read — not worth a fix. Reading long lines would make built/minified files read full. Deliberate tradeoff. (425611a8)
- [x] F7 Stripe example in a help string reads Full — not worth a fix. Pattern is a real Stripe API shape; narrowing risks false negative (missed review). Over-detection only in code-shaped strings. (425611a8)
- [x] Access rule in a plain logic file — not a code fix. Person raises lane; documented limit. (425611a8)
- [x] `.service` unit with no sign-in/migration word reads standard (rest of e1bc1f1 N1) — not worth a fix. Unit content not read; niche rule would risk higher lane. (425611a8)

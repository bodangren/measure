# Plan: Follow-ups of the lane database rule

Status: planned, created 2026-12-24.

- Paths: skills/measure-orchestrator/scripts/measure_lanes.py, tests/spec_review_gate/test_lanes.py, tests/readme/test-readme-heavy-run.sh
- Spec: [./spec.md](./spec.md)

Source: Review B of `84ba6b5`, carried from `measure_lanes_by_risk_20261223` after its round limit. No access, data, or user-step fault. Also holds the open items of `measure_lanes_missed_matches_20261224` after a probe on main (HEAD 2ffc3fd5, 2026-12-24).

## Phase 1: Follow-ups

- [x] Confirm non-regression: application `UPDATE`, `INSERT`, and `DROP INDEX` stay outside the `CREATE INDEX` detector (final acceptance N2 of `measure_lanes_by_risk_20261223`).
  - Evidence: probe on main at 2ffc3fd5 with `measure_lanes.INDEX_RE` returned no match for `UPDATE words SET lemma='x'`, `INSERT INTO words VALUES (1)`, `DROP INDEX by_lemma`, and `DROP INDEX IF EXISTS by_lemma`; `CREATE INDEX by_lemma ON words (lemma)` still matches. No code change.
- [~] A single-quoted index name (`CREATE INDEX 'by lemma' ON words (lemma)`) gets phase acceptance.
  - Unmet criterion: line 10 of the lanes `spec.md` (a standard phase that changes a database gets a phase acceptance). Finding: `measure/runs/measure_lanes_by_risk_20261223/review-b-84ba6b5.log`.
  - Probe on main at 2ffc3fd5: `INDEX_RE.search` returns no match; `requirements("standard", ["db/schema.sql"], body/changed with that SQL)` returns `phase_acceptance: False`.
  - Fix scope: accept a SQL single-quoted identifier in `SQL_PART`/index name matching without matching `UPDATE`/`INSERT`/`DROP INDEX` and without raising lane for non-SQL text.
- [ ] Fix stale README drift test `tests/readme/test-readme-heavy-run.sh` (`readme-nothing-else-moves` fails on main since 89b13c9; CI does not run it).
  - Evidence: `bash tests/readme/test-readme-heavy-run.sh` fails on main at 2ffc3fd5 because Edit guard and Role spawn routes bullets changed after baseline `cd3c41b`; the test normalizes only the intro line.
  - Fix scope: test normalization/baseline only; no README content change.

## Closed from measure_lanes_missed_matches_20261224 (no code change)

- [x] N3 `shutil.rmtree` under `measure/` reads standard — not worth a fix. Text match cannot distinguish call/comment/string; read-only previews would read full (Review A runs 16253, 16262). Would raise lane.
- [x] N4 line over 5000 characters not read — not worth a fix. Reading long lines would make built/minified files read full. Deliberate tradeoff.
- [x] F7 Stripe example in a help string reads Full — not worth a fix. Pattern is a real Stripe API shape; narrowing risks false negative (missed review). Over-detection only in code-shaped strings.
- [x] Access rule in a plain logic file — not a code fix. Person raises lane; documented limit.
- [x] `.service` unit with no sign-in/migration word reads standard (rest of e1bc1f1 N1) — not worth a fix. Unit content not read; niche rule would risk higher lane.

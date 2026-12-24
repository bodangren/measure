# Plan: Follow-ups of the lane database rule

Status: planned, created 2026-12-24.

- Paths: skills/measure-orchestrator/scripts, tests

Source: Review B of `84ba6b5`, carried from `measure_lanes_by_risk_20261223` after its round limit. No access, data, or user-step fault.

## Phase 1: Follow-ups

- [ ] Application `UPDATE`, `INSERT` and `DROP INDEX` stay outside the `CREATE INDEX` detector (final acceptance N2 of `measure_lanes_by_risk_20261223`).
- [ ] A single-quoted index name (`CREATE INDEX 'by lemma' ON words (lemma)`) gets no phase acceptance. Unmet criterion: line 10 of the lanes `spec.md` (a standard phase that changes a database gets a phase acceptance). Finding: `measure/runs/measure_lanes_by_risk_20261223/review-b-84ba6b5.log`.

# Plan: Faults of the gate acceptance sample

Status: planned, created 2026-12-24.

- Paths: skills/measure-orchestrator/scripts, plugins/opencode-measure-guard, tests

Source: the adversarial sample of `e036488`, in `measure/runs/measure_gate_review_followups_20261222/sample/adversarial-e036488.log` (a local run record).

## Phase 1: Faults

- [ ] F1: close-on-green accepts an executable record file under `measure/` as a gate proof, and writes a pass after an edit of its assertion. The same file with the suffix `.sh` is refused (`measure_prereq.py`).
- [ ] F2 and F4: a fallback temp path with a parent step through a link names the wrong folder, and `mktemp` fails. A `~/` glob passes `--exclude` and still runs an excluded test (`measure_interphase_checks.py`).
  - Also open: the spec wording for a relative fallback under an escaping link. A link can take the path outside the folder of the caller. State relative resolution, not containment (final acceptance N1 of `measure_gate_review_followups_20261222`, run 16405).
- [ ] F3 and F6: a third active track written as a link line, not bold, passes the registry test (`tests/dsh/test-registry.sh`). An HTML comment passes as the round-limit rule (`test_s5b_standalone.sh`).
- [ ] F5: two file names that are not UTF-8 decode to the same text, so the strict turn report misses the second new file (`plugins/opencode-measure-guard`).

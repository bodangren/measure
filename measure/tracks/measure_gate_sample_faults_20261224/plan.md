# Plan: Faults of the gate acceptance sample

Status: in progress, planned 2026-12-24.

- Paths: skills/measure-orchestrator/scripts/measure_prereq.py, tests/spec_review_gate/test_close_on_green.py

Source: the adversarial sample of `e036488`, in `measure/runs/measure_gate_review_followups_20261222/sample/adversarial-e036488.log` (a local run record). The criteria and the closed items (F2 to F6) are in [spec.md](./spec.md).

## Phase 1: Faults [phase_base_sha: a69d453]

- [~] Task 1.1: close-on-green counts an executable or link file under `measure/` that a gate runs as gate proof (spec C1.1 to C1.3). Start at the `gate_run_paths` line of `close_refusals` in `measure_prereq.py`; `paths_outside_records` already keeps these modes. Test: `cd tests/spec_review_gate && python3 -m unittest test_close_on_green`.

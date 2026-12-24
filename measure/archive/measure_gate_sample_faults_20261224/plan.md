# Plan: Faults of the gate acceptance sample

Status: done, planned 2026-12-24, closed 2026-12-24.

- Paths: skills/measure-orchestrator/scripts/measure_prereq.py, tests/spec_review_gate/test_close_on_green.py

Source: the adversarial sample of `e036488`, in `measure/runs/measure_gate_review_followups_20261222/sample/adversarial-e036488.log` (a local run record). The criteria and the closed items (F2 to F6) are in [spec.md](./spec.md).

## Phase 1: Faults [phase_base_sha: a69d453]

- [x] (sha: be28b59) Task 1.1: close-on-green counts an executable or link file under `measure/` that a gate runs as gate proof (spec C1.1 to C1.3). Start at the `gate_run_paths` line of `close_refusals` in `measure_prereq.py`; `paths_outside_records` already keeps these modes. Test: `cd tests/spec_review_gate && python3 -m unittest test_close_on_green`.
  - Red with the tests of `28a638c` (role base `fa04b31`): `MEASURE_LANE_STATE=/tmp/opencode/red-gsf-lanes.json bash tests/spec_review_gate/run.sh test_close_on_green.py` exited 1. Of 41 tests, 39 passed. The CLI returned 0 instead of 1 and reported a close record for both changes to `measure/tools/verify.md`: an edited executable assertion and a retargeted link. All valid closes passed.
  - Green at `be28b59`, checked again after the merge of `main` at `502bebc`: the same command exited 0 with 41 tests. The other six test files that read `measure_prereq.py` also exited 0.

- [x] Merge into main and go live. d935a3d
  - Evidence: merge commit d935a3d merges the branch at bbeb7a3 into main. Live: 2026-12-24 22:06:28 +07.
- [x] Final acceptance, then close. d935a3d
  - Evidence: final acceptance passed at d935a3d (run 17088), with PREREQ PASS at the same commit. CI run 51611095588 on d935a3d passed. Closeout run 17093.
  - The green CI result counts for the full suites; no local full suite ran.

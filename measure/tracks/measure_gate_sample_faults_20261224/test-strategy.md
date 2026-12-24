# Test strategy

## Phase 1: F1 — executable and linked gate proofs
- Risk: high. A false close can accept changed gate behavior without review.
- Test file: `tests/spec_review_gate/test_close_on_green.py`.
- Red command: `cd tests/spec_review_gate && python3 -B -m unittest test_close_on_green`.
- Red must fail on an executable record file under `measure/` whose assertion changed after the recorded red run; it must not write a close record.
- Red must also fail when `measure/tools/verify.md` is retargeted to a passing file; assert exit 1, refusal names the changed gate link, and no close record exists (review F1).
- Green gate: the same one-file command passes, including both new probes and existing cases.
- Closeout gate: rerun the one-file command at committed HEAD; verify the changed gate path is refused and no record is written.
- Keep passing: a changed plain non-executable, non-link document named by a gate; a gate link whose target changes; a record-folder `verify.sh` run with `bash`; variable/glob-only names.
- Fixtures: isolated temporary project and gate records; create real executable mode and symbolic link. Do not mock filesystem mode, link resolution, or the close-record write.
- Live-behavior proof: invoke the real close-on-green CLI against each fixture and inspect exit status, refusal text, and record absence/presence. Unit assertions alone are not live proof.
- Artifact tests: spec assertions and this strategy check are documentation tests. They do not prove CLI behavior.
- Guardrails: limit product changes to `measure_prereq.py`; keep proof classification based on executable/link mode, not filename suffix. Do not broaden refusal to plain documents.
- Changed-contract risk: executable and link paths under `measure/` that a gate names become refusals; record-folder scripts and changed link targets remain accepted.
- Intentionally-red aggregate handling: do not run full suites. If aggregate status is red by design, report only the targeted command and its result.
- Anti-pattern coverage: A1 retired; A2, A3, A4, A5, A6, A7, A8 retired, A9, A10, and A11 are not implicated by this CLI behavior. The targeted probes falsify vacuous acceptance by requiring a real changed path, labeled expected exit code, and absent close record.
- Security review: not applicable; no credential or access-control change.
- UX/API review: not applicable; no user-facing API or interaction changes.
- Adversarial testing: applicable; run executable-mode and retargeted-link probes plus the valid-close counterexamples.
- Browser review: not applicable; no browser surface.
- After committing this strategy and the spec update, the orchestrator captures immutable `phase_base_sha` immediately at the resulting HEAD, before any implementation or other commit.

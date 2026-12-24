# Test Strategy: Follow-ups of the gate exclude check

## Phase 1: Follow-ups

**Risk: high.** This phase changes fail-closed test exclusion and prerequisite verdicts. It also changes a hot registry test loop.

**Applicable reviews:** Security review: yes, for excluded-file execution and fail-closed behavior. UX/API review: no; no public interface contract changes. Adversarial testing: yes, for shell/glob/link and invalid-byte inputs. Browser review: no; no browser behavior changes.

### F2 and L1: exclusion safety

- **Targeted Red:** `python3 tests/spec_review_gate/test_role_gate_heavy_run.py`
- **Red cases:** folder-list delimiters and `--files` forms that name a folder containing the excluded file; symlinked `..` after a wildcard; recursive glob through a link to the excluded file; recursive glob selecting the folder that holds it, including `al*/**/unit`; recursive `..` and unreadable-folder refusal.
- **Must stay accepted:** Name-option lists (`--test-name-pattern`, `--test-skip-pattern`, `--testNamePattern`, `--grep`, `--grep-invert`, `--fgrep`) in both option forms; colon script name `test:unit`; shallow glob through a link that cannot reach a deep excluded file; safe `src/**/*.test.js`; commands with shell syntax remain unmodified. Retain the existing name-filter and script-name acceptance tests.
- **One-file command:** `python3 tests/spec_review_gate/test_role_gate_heavy_run.py`
- **Fixtures and proof:** Use temporary repositories and wrapper logs. Include symlinks where supported. Assert refused commands do not invoke the wrapper; accepted commands omit only the excluded file. No live external service is needed.
- **Guardrails and risks:** Do not resolve symlinked paths by reading through links. Refuse uncertainty. Do not reject the named accepted commands. Artifact tests pin command parsing; wrapper-log assertions prove live gate behavior.
- **Anti-pattern defense:** A4 — require each refusal and acceptance assertion to observe a nonempty command and an actual wrapper outcome, not an empty fixture pass. A5 — no passing claim until this command exits zero. A7 — assert exact cases and output, not broad text filters.
- **Falsification:** Any named unsafe input reaching the wrapper, any named safe input being refused or altered beyond the exclusion, or any absent assertion fails this task.

### F4, F5, and N3: prerequisite and test-comment truth

- **Targeted Red:** `python3 tests/spec_review_gate/test_prereq.py`
- **Red cases:** A non-UTF-8 name with traceback text on stderr; invalid file content that leaks its marker bytes; missing `PREREQ FAIL:` prefix, exit code other than 2, or a `Fix:` that omits either the bad name or file content.
- **Must stay accepted:** The existing bad-name verdict remains visible and names the bad path. Existing prerequisite pass and failure verdicts retain their prefixes and exit behavior.
- **One-file command:** `python3 tests/spec_review_gate/test_prereq.py`
- **Fixtures and proof:** Use a temporary git repository with an invalid-byte filename and a marker in `measure/gates.json`; substitute a temporary traceback-producing handler. Check stdout and stderr separately. F5 is an artifact check: comments in `mods/measure-guard/tests/heavy-run.test.ts` must not claim that `heavyRunDecision` is absent. Run `claude plugin test mods/measure-guard` for that file.
- **Guardrails and risks:** Do not print bytes from the bad file. Preserve the bad filename evidence and exit code 2. Test comments must describe current behavior. Artifact search verifies wording; the Python test verifies the live prerequisite verdict.
- **Anti-pattern defense:** A5 — each stated outcome must match the executed test result. A7 — use exact marker and comment assertions, not a broad exclusion filter.
- **Falsification:** Any marker byte in either stream, missing cause in `Fix:`, wrong prefix or exit code, lost bad name, or false comment fails this task.

### N4: registry test speed

- **Targeted Red:** `bash tests/dsh/test-registry.sh`
- **Red cases:** Instrument `basename` through a temporary PATH stub and show that loops invoke it; record a run at or above 60 seconds as failure.
- **Must stay accepted:** The test prints the same result lines and retains its current pass/fail outcomes for registry fixtures.
- **One-file command:** `bash tests/dsh/test-registry.sh`
- **Fixtures and proof:** Use the existing isolated registry fixtures. Capture stdout, stderr, exit code, elapsed wall time, and stub invocation count. The process-count check proves behavior; the output comparison proves the visible contract.
- **Guardrails and risks:** Keep fixture isolation and diagnostics. Avoid full suites on this loaded machine. The command above is the live behavior check; source inspection alone is not speed evidence.
- **Anti-pattern defense:** A4 — the test must execute its real fixture checks and produce result lines. A5 — report only the measured command result and elapsed time. A9 — keep fixture references valid in the active track location.
- **Falsification:** Any `basename` loop invocation, changed result lines, nonzero exit, or runtime of 60 seconds or more fails this task.

## Phase gates and closeout

- **Targeted Red for the phase:** Run the three one-file commands above, one at a time, before fixes. Each new failure must identify the intended regression. Preserve the intentionally red aggregate state when unrelated repository checks fail; do not run full suites on this machine. CI owns aggregate-suite results.
- **Green gate:** After fixes, rerun each one-file command separately. Require zero exit codes, expected refusal and acceptance outcomes, clean wrapper logs for refusals, no leaked marker bytes, correct prerequisite status, and the N4 timing and output evidence.
- **Closeout gate:** Rerun all three targeted commands separately on the final phase head. Confirm the strategy and task records match the tests and measured results. Treat docs, comments, and search assertions as artifact evidence; require executed commands for live behavior. Do not call an aggregate suite green based on intentional or unrelated red results.
- **Immutable baseline:** Immediately after committing this strategy, the orchestrator must capture `phase_base_sha` from the resulting commit. Do not reuse the pre-strategy SHA in `plan.md`.

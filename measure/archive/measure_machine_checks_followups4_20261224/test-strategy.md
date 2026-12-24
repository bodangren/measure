# Test Strategy: Follow-ups of the machine checks, fourth card

## Phase 1: Follow-ups

**Risk: medium.** This phase changes fail-closed JSON reading and the broken-result check in the prerequisite gate. A wrong refusal can block an accepted flow, and a wrong bind can keep the unearned pass.

**Applicable reviews:** Security review: no; no trust boundary changes. UX/API review: no; no option or result field changes. Adversarial testing: yes, for broken files, counted heads, and non-UTF-8 side files. Browser review: no; no browser behavior changes.

- **Test files:** `tests/spec_review_gate/test_unread_head_prereq.py` and `tests/spec_review_gate/test_close_on_green.py`.
- **Targeted Red:** `bash tests/spec_review_gate/run.sh test_unread_head_prereq.py`
- **Red cases:**
  - C1: a broken `review-b` file that names the product head, then a records-only commit, gives `PREREQ FAIL`, exit 1, the file name, the fix, and no project gate.
  - F1 (spec review): a broken file names an earlier counted head, and a product commit and a new test file of another card follow it. The gate still refuses. The new check binds the counted head with the same `strict`, `phase_base`, and `new_tests` values that `check_role` gets. Add one red test for a commit of another card.
  - C2: the same refusal at final acceptance, also beside a final close-on-green record, for `review-b` and for a broken `phase-acceptance` file.
  - C4: a non-UTF-8 side file gives a readable pass; a non-UTF-8 `review-b` file that names a counted head gives `PREREQ FAIL`, exit 1, and its name. Change `test_invalid_encoding_keeps_its_verdict` from exit 2.
  - C5: a non-UTF-8 side file with `measure_interphase_checks.py lane` and `closeout` prints no `UnicodeDecodeError` traceback.
  - C7: the `unread_results` docstring states that it returns each file of the role that holds no JSON object.
- **Must stay accepted:** C3: a broken file that names a commit whose result does not bind to HEAD does not refuse. A broken file that names no commit, a duel file, a notes file, a broken `phase-acceptance` file at phase acceptance, and valid JSON that is not an object, also at HEAD. At `--close-on-green`, a list of the acceptance role still refuses. A non-UTF-8 file name keeps exit 2. A dead link keeps its stop. A non-UTF-8 `final-acceptance` file keeps its `read_audit` traceback.
- **One-file commands:** `bash tests/spec_review_gate/run.sh test_unread_head_prereq.py` and `bash tests/spec_review_gate/run.sh test_close_on_green.py` and `bash tests/spec_review_gate/run.sh test_unread_head_name.py`. Run `test_prereq.py` separately after the `load_results` change.
- **Fixtures and proof:** Use the existing `PrereqTest` temporary repositories and `gate_runner` log. Assert the verdict line, exit code, report `machine_checks.status`, and absent runner log. For C5, run `measure_interphase_checks.py lane` and `closeout` as subprocesses and assert exit code and no traceback in stderr. This is live gate behavior, not a source-text check.
- **Guardrails and risks:** The new check uses `bind` with the `strict`, `phase_base` (None at final), and `new_tests` (False at phase) values of `check_role`. `load_results` catches `ValueError` and keeps the file name. A valid JSON list stays readable. No new option, result field, or role rule. Merge `main` and rerun both test files after the overlapping `measure_prereq.py` branch lands.
- **Anti-pattern defense (Phase 1):**
  - A3 — assert labeled states (`PREREQ FAIL`, exit code, `machine_checks.status`), not any digit.
  - A4 — each refusal and pass case must observe a nonempty broken file and an executed gate, not an empty pass.
  - A5 — claim fixes only from the executed targeted command.
  - A7 — assert the exact file name and verdict text, not broad substring filters.
  - A11 — the C7 docstring must match the function's behavior and the spec.
- **Falsification:** Any broken file of a counted head passing the gate, a side file of another card refused, a non-UTF-8 side file raising a traceback, a valid non-object refusing outside `close-on-green`, or a test that asserts only file text fails this task.

## Phase gates and closeout

- **Targeted Red for the phase:** Run the one-file commands before fixes. Each new failure must name its intended regression. Do not run full suites on this loaded machine; CI owns them.
- **Green gate:** Rerun the targeted command alone. Require zero exit codes and every red and accepted outcome above.
- **Closeout gate:** Rerun `test_unread_head_prereq.py`, `test_close_on_green.py`, `test_unread_head_name.py`, and `test_prereq.py` separately on the final phase head. Treat source-text assertions and docs as artifact evidence; claim live behavior only from executed commands.
- **Intentionally-red aggregate state:** Do not run full suites here. Unrelated failures do not block this phase, and no partial run may be called aggregate green.
- **Immutable baseline:** Immediately after committing this strategy, the orchestrator must capture `phase_base_sha` from the resulting commit. Do not reuse a pre-strategy SHA or embed one here.

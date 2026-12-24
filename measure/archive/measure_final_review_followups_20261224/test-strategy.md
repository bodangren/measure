# Test Strategy: Follow-ups of the final reviews

## Phase 1: Follow-ups

**Risk: high.** This phase changes fail-closed file exclusion, lane classification, and the dirty-tree check that guards every machine gate. A wrong refusal can block a clean tree, and a wrong acceptance can run an excluded file.

**Applicable reviews:** Security review: yes, for excluded-file execution and fail-closed tree checks. UX/API review: no; no public API contract changes. Adversarial testing: yes, for symlinks, brace globs, cookie and login shapes, and untracked executable files. Browser review: no; no browser behavior changes.

### G1: link globs (`linked_match`)

- **Test file:** `tests/spec_review_gate/test_role_gate_heavy_run.py`
- **Targeted Red:** `bash tests/spec_review_gate/run.sh test_role_gate_heavy_run.py`
- **Red cases:**
  - `alias/**/unit/**/drop.test.js` with `--exclude tests/unit/a/drop.test.js` must be refused with the reason `would still pick up the file`.
  - `al2/{x/plugi?,y/close*}.test.js` with `--exclude target/y/closeout.test.js` must be refused.
  - `alias/{zz,{unit/a,yy}}/drop.test.js` with `--exclude tests/unit/a/drop.test.js` must be refused.
  - `al2/**/unit/{a/drop,b}.test.js` with `--exclude target/q/unit/a/drop.test.js` must stay refused.
- **Must stay accepted:** `al2/*/unit/**/drop.test.js` with `--exclude target/a/b/unit/c/drop.test.js`; `al2/{x/plugi?,y/goa?}.test.js` with `--exclude target/y/closeout.test.js`; a one-level link glob that cannot reach the deep excluded file; each command that the existing tests accept; every command without `--exclude`.
- **One-file command:** `bash tests/spec_review_gate/run.sh test_role_gate_heavy_run.py`
- **Fixtures and proof:** Temporary repositories with real symlinks and a wrapper log. Assert refused commands never invoke the wrapper. Assert accepted commands omit only the excluded file. This is live gate behavior on a real tree.
- **Guardrails and risks:** A link must match one folder at a time; `*` must not cross `/`; a brace list with `,` splits into separate globs. Do not drop an accepted command to fix a refusal. Refuse when the match is uncertain.
- **Anti-pattern defense:**
  - A4 — each refusal and acceptance case must observe a nonempty command and a real wrapper outcome.
  - A7 — assert exact case inputs and exact reason text, not broad text filters.
  - A2 — the excluded file must never execute; assert the wrapper log has no entry for it.
- **Falsification:** Any named unsafe glob reaching the wrapper, any named safe glob refused or changed beyond the exclusion, or any case asserting without an observed command fails this task.

### S1: sign-in shapes (`measure_lanes.py`)

- **Test file:** `tests/spec_review_gate/test_lanes.py`
- **Targeted Red:** `bash tests/spec_review_gate/run.sh test_lanes.py`
- **Red cases:**
  - A bare `login()` and `logIn()` call in a neutral path must give lane full.
  - `cookies().set("session", token)` and `(await cookies()).set(SESSION_COOKIE, token)` must give lane full.
  - A `cookieStore.set` whose `name:` holds `session`, `token`, or `auth` must give lane full.
- **Must stay accepted:** `client.login()`, `onLogin()`, `handleLogin()`, `const login = 1`, `cookies().set("theme", "dark")`, and `params.set("session", id)` give no sign-in code. The document, test-file, and rules-file cases keep their current results.
- **One-file command:** `bash tests/spec_review_gate/run.sh test_lanes.py`
- **Fixtures and proof:** Use inline source strings and the existing lane-test helpers. Assert the lane result and the sign-in code flag, not just the file text. This is live lane classification; no external service is needed.
- **Guardrails and risks:** A bare name needs a boundary before it (no `.`, letter, digit, `_`, or `$`). `(await cookies()).delete("session")` stays out of scope. Do not widen the rule to `params.set` or non-cookie objects.
- **Anti-pattern defense:**
  - A4 — each case must produce a lane verdict, not an empty pass.
  - A7 — match exact cookie names and exact object receivers, not a broad `session` substring.
  - A5 — state full-lane results only from an executed test run.
- **Falsification:** Any named bare sign-in or session-cookie write reading Standard, any named non-sign-in shape reading Full, or a changed document/test result fails this task.

### D1: untracked entries under `measure/` (`clean_outside_measure`, `write_close_result`)

- **Test files:** `tests/spec_review_gate/test_project_tests_reuse.py` and `tests/spec_review_gate/test_prereq.py`
- **Targeted Red:** `bash tests/spec_review_gate/run.sh test_project_tests_reuse.py test_prereq.py`
- **Red cases:**
  - An untracked executable under `measure/runs/` gives `clean_outside_measure` false, with `core.fileMode` true and false.
  - An untracked symbolic link and an untracked folder (nested repository) under `measure/` give false.
  - With a recorded `PROJECT_TESTS` pass, a new untracked executable under `measure/runs/` forces the tests to run again, also with `core.fileMode` false.
- **Must stay accepted:** An untracked plain `.json`, `.log`, or `.md` file with no execute bit; a tracked unchanged executable or link under `measure/`, such as `measure/archive/`; an ignored file.
- **Close-result cases (F5):** `write_close_result` records the path and a hash of the bytes in the git common folder. `clean_outside_measure` accepts an untracked regular file when its path and bytes match a record. Give the close result the execute bit in a fixture; the next acceptance command at the same HEAD must read a clean tree. A changed close result, a symbolic link at its path, and an executable file that the gate did not write must read as a dirty tree, also when the name looks like a close result. When the record cannot be written, the file must stay dirty and the gate must remove it as for a changed tree. Only that file is accepted; any other untracked executable under `measure/` stays dirty.
- **One-file commands:** `bash tests/spec_review_gate/run.sh test_project_tests_reuse.py` then `bash tests/spec_review_gate/run.sh test_prereq.py`
- **Fixtures and proof:** Temporary git repositories with real files, symlinks, a nested repository, and `git config core.fileMode`. For the close-result cases, invoke `write_close_result` in a repository, set the execute bit on the result on disk, then run the acceptance command at the same HEAD and assert the clean tree. Assert the record exists in the git common folder and holds the path and the byte hash. Assert the rerun is observed in the `PROJECT_TESTS` reuse record, not only in a boolean.
- **Guardrails and risks:** A tracked executable or link stays code. A `core.fileMode` setting must not hide the rule. The close-result record must match the path and the bytes; a name match alone is not a match. The record write failure path must fail closed. This overlaps `measure_prereq.py` and `test_prereq.py` with another branch; merge `main` and rerun both files afterward.
- **Anti-pattern defense:**
  - A4 — each dirty-tree case must observe a nonempty untracked entry and a real false result.
  - A5 — claim a forced rerun only from a recorded reuse result.
  - A3 — assert a labeled state (`clean_outside_measure` false, reuse record) and parse it; do not match any digit.
- **Falsification:** Any untracked executable, link, or folder reading clean; any accepted plain file or tracked entry reading dirty; a recorded close result reading dirty when executable; a changed or unwritten close result reading clean; a link at the close-result path reading clean; or a record write failure leaving the tree clean fails this task.

### C1: worktree and branch cleanup

- **No product test.** This task runs `cleanup worktrees` (dry run, then `--go`), `git branch -d` for the named merged branches, and `git branch --contains 3be6e75`.
- **Proof:** The dry run output before `--go`, and a check that the dry run selects no worktree outside the named list; the removal output; `git branch --contains 3be6e75` printing `kept/d-15584-b` before and after; `git branch` confirming the named branches are gone. Commit no artifact beyond the plan and track records.

## Phase gates and closeout

- **Targeted Red for the phase:** Run the one-file commands above, one at a time, before fixes: `test_role_gate_heavy_run.py`, `test_lanes.py`, `test_project_tests_reuse.py`, `test_prereq.py`. Each new failure must name the intended regression. Do not run full suites on this loaded machine; CI owns them.
- **Green gate:** After fixes, rerun each one-file command separately. Require zero exit codes, the refusal and acceptance outcomes above, a clean wrapper log for refusals, the observed reuse rerun, and the accepted close-result behavior.
- **Closeout gate:** Rerun the four one-file commands separately on the final phase head. Confirm the plan and registry records match the executed results and the C1 proof commands. Treat comments, documents, and search assertions as artifact evidence; require executed commands for live behavior.
- **Intentionally-red aggregate state:** Do not run full suites here. Unrelated failures in other suites do not block this phase, and you must not call an aggregate suite green from a partial run. Use only the targeted commands as this phase's evidence.
- **Artifact vs live tests:** `test_lanes.py` and the gate fixtures exercise live code paths on temporary trees. A source-text check alone does not prove a refusal, a lane verdict, or a dirty-tree result.
- **Immutable baseline:** Immediately after committing this strategy, the orchestrator must capture `phase_base_sha` from the resulting commit. Do not reuse the pre-strategy SHA in `plan.md`.

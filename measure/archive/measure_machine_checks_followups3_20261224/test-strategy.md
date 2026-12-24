# Test Strategy: Follow-ups of the machine checks, third card

## Phase 1: Follow-ups (Task 1.1, spec C1–C5)

**Risk: high.** The fix adds refusals in `measure_prereq.py`. A wrong refusal blocks phase acceptance. A wrong acceptance gives an unearned pass.

**Applicability:** Security review: yes — a broken result file must not give a readable pass. UX/API review: no — no option, result field, or role rule changes. Adversarial testing: yes — broken JSON, HEAD-named files, standing roles, close-on-green paths. Browser review: no.

**Test file:** `tests/spec_review_gate/test_unread_head_prereq.py` (new file, so the new tests cannot text-conflict with other test edits).

**Targeted Red:** `bash tests/spec_review_gate/run.sh test_unread_head_prereq.py`

**Red cases:**
- C1: at `--for phase-acceptance`, an invalid-JSON review file whose name holds HEAD's short sha gives `PREREQ FAIL`, exit 1, and the line names the file. This holds with and without `--close-on-green`, and for a role the lane does not require.
- C2: the same refusal when the role passes as `standing`.
- C3: at `--for final-acceptance`, the same refusal for a broken review file and for a broken `phase-acceptance` file that names HEAD. This holds when a phase acceptance covers the phase and when reviews cover it.
- C4: each of these tests fails before the fix and passes after it.
- C5: the comment at the `unread` warning in `check_role` names which unreadable files no line names. This is documentation evidence, not live behavior.

**Must keep passing:** a broken file that names no head or a different head; a list file (valid JSON, not an object) that names HEAD; a duel side b file and a name with no role; a broken `phase-acceptance` file at `--for phase-acceptance`; a non-UTF-8 file and a dead link; the `--close-on-green` refusal for an unreadable acceptance file; and a final acceptance close record, which does not skip the new refusal at `--for final-acceptance`.

**One-file command:** `bash tests/spec_review_gate/run.sh test_unread_head_prereq.py`

**Green gate:** the one-file command exits 0. Each red case shows the exact `PREREQ FAIL` line with the file name. Each keep-passing case shows a pass. Then run `bash tests/spec_review_gate/run.sh test_prereq.py`, because that file reads the changed script.

**Closeout gate:** rerun both one-file commands on the final phase head. Confirm the plan and registry records match the executed results.

**Fixtures and proof:** temporary repositories with real result files under `measure/runs/<track>/`. Invoke the real `measure_prereq.py` and assert the exit code and the named line. No full suites on this machine; CI owns them. An unrelated failing suite does not block this phase. Never call an aggregate suite green from a partial run.

**Anti-pattern defense:**
- A4 (vacuous pass): every refusal case runs the gate and observes a nonempty `PREREQ FAIL` line.
- A7 (over-broad filter): each keep-passing case must stay accepted. A refusal that swallows a list file, a different-head file, or the phase-acceptance dispatch file fails.
- A5 (claim vs reality): state a refusal only from an executed run, never from code or comment text.
- A3 (digit-only): assert the exact `PREREQ FAIL` line and file name, not a bare digit.

**Falsification:** any red case passing before the fix or failing after it; any keep-passing case refusing; a close record skipping the refusal; any claim without an executed command fails this task.

**Immutable baseline:** immediately after this strategy is committed, the orchestrator captures `phase_base_sha` from that new commit. Never reuse a SHA that predates the strategy.

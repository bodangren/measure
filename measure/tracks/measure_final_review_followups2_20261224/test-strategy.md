# Test Strategy: Follow-ups of the final reviews, second card

## Phase 1: Follow-ups (X1, D1, S1; C1 moved to measure_worktree_cleanup_20261225)

**Risk: high.** X1 changes exclusion refusals, D1 changes dirty-tree reads and close records, and S1 changes lane classification. A wrong refusal blocks a safe command. A wrong acceptance gives an unearned pass.
**Applicability:** Security review: yes — the gate guards records, bounded reads, and cookie auth writes. UX/API review: no — no option, result field, or role rule changes. Adversarial testing: yes — glob expansion, symlinks, size boundary, nested objects. Browser review: no.

### X1: exclude check
- Test file: `tests/spec_review_gate/test_role_gate_heavy_run.py`.
- Red: X1.1 safe `tests/unit/a/{keep,{other,third}}.test.js` exits 0 and runs the wrapper; dangerous nested lists refuse with `would still pick up the file`. X1.2 `tests/**/unit/**/drop.test.js` and `target/**/**/?/**` refuse with that message and no wrapper run. X1.3 400-name folder list names the 256-reading bound without `through a link`; both renamed tests cover link and folder forms. X1.4 `alias/a**/drop.test.js` with `--exclude tests/adrop.test.js` exits 0 and keeps the pattern; whole-component `alias/**/drop.test.js` refuses.
- Keep passing: `src/{a,{b,c}}/*.test.js`, `src/**/*.test.js`, `tests/other/**/*.test.js`, brace list within bound, `src/{400 names}.test.js`, existing link and brace cases.
- Command: `bash tests/spec_review_gate/run.sh test_role_gate_heavy_run.py`

### D1: dirty-tree check and close record
- Test files: `tests/spec_review_gate/test_prereq.py`, `tests/spec_review_gate/test_project_tests_reuse.py`.
- Red: one `CLOSE_RESULT_SIZE_LIMIT = 1_048_576`; an executable of limit + 1 bytes returns false before hashing with no whole-file read; `record_close_result` refuses above-limit data and leaves the record unchanged; `write_closed` removes an above-limit result and returns the record failure; the pass-not-recorded line names the untracked entry and not `HEAD moved`.
- Keep passing: recorded executable at limit stays clean; plain record above 1 MiB stays clean; a moved HEAD still names HEAD; existing reuse, dirty-refusal, and close-record tests.
- Commands: `bash tests/spec_review_gate/run.sh test_prereq.py` and `bash tests/spec_review_gate/run.sh test_project_tests_reuse.py`

### S1: lane rules
- Test file: `tests/spec_review_gate/test_lanes.py`.
- Red: S1.1 top-level session names after a nested object or spread give `sign-in code` and lane `full`; nested `session` with top-level `theme` and nested-only `session` give None and `standard`. S1.2 `(await cookies()).delete("session")` gives `code that deletes data` and `full`; `delete("theme")` stays `standard`.
- Keep passing: existing cookie shapes, sign-out shapes, and lane table cases.
- Command: `bash tests/spec_review_gate/run.sh test_lanes.py`

**Fixtures and live proof:** Python unittest with temporary Git repositories and real script calls. Mock or patch only to observe the read bound. Artifact text checks cover messages and test names; exit codes, lane results, and record bytes are live behavior proof.
**Green gate:** each one-file command exits 0; each red case fails at baseline and passes after the fix. No full suites on this machine; an unrelated aggregate failure does not block. Never call an aggregate suite green from a partial run.
**Closeout gate:** rerun the four one-file commands on the final phase head; confirm plan and registry records match executed results.
**Anti-pattern defense:** A4 — refusal cases assert exit 1 and a nonempty exact line. A3 — assert labeled text and file names, not bare digits. A5 and A6 — state verdicts only from executed runs. A7 — every keep-passing case must remain accepted. A9 and A11 — tests and docs keep valid paths. A10 — no generated-fact change.
**Falsification:** a red case that passes before the fix or fails after it; a keep-passing case that refuses; an above-limit read; any verdict claimed without an executed command.
**Immutable baseline:** immediately after this strategy commit, the orchestrator captures `phase_base_sha` from that new commit. Never reuse a SHA that predates the strategy.

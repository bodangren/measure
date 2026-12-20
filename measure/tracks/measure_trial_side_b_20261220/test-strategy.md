# Test strategy: Trial routes run as duel side b

Track: measure_trial_side_b_20261220. Phase: "Phase 1: Trial side b" (the only phase). Strategy role base: `62bd6b0c2550ca60bce7a9c37f895016dc850e90`. Written 2026-12-20.

All work runs in the worktree `/home/daniebo/Desktop/measure-wt-trial-side-b-track` on branch `measure/trial_side_b_20261220`. No commit of this track reaches `main` before Task 1.5 (spec review F1).

## 1. Decisions

| Item | Decision |
|---|---|
| Phase risk | `high` (guard is an authorization control; the install goes live for every project session). |
| Review A (correctness) | Applies (standard). |
| Review B (security) | **Applies.** The guard widens an authorization decision. It reads the duel database and `stages.json`. It must fail closed. |
| Review C (UX/API) | **Applies.** Scope: the prompt contract (FR-3, FR-4), the marker contract (`Duel: d-<id> side b`), and the guard note text. No screen is involved. |
| Adversarial testing | **Applies.** Attack surface: marker spoofing, role confusion, stage and duel tampering, I/O failure. See section 7. |
| UX browser review | **Not applicable.** No web or TUI path changes. `PROJECT_DEV_URL` is empty. Record `ux_applicability: not_applicable`. |
| Phase acceptance and final acceptance | Apply (standard). |

## 2. Commands

`measure/gates.json` holds the commands of the DSH plugin. They do not cover this track. At the Red commit they pass, so the Red gate would see no failure. The environment variable wins over `gates.json` (`gate_value`). The orchestrator therefore sets these variables for every role gate of this track. Strategy does not edit `gates.json`.

```text
RED_TEST_COMMAND='rc=0; (cd plugins/opencode-measure-guard && bun test tests/trial-side-b.test.ts tests/trial-side-b-hook.test.ts) || rc=1; bash tests/dsh/test-trial-side-b-install.sh || rc=1; bash tests/dsh/test-trial-side-b-prompts.sh || rc=1; exit $rc'

GREEN_TEST_COMMAND='rc=0; (cd plugins/opencode-measure-guard && bun test) || rc=1; bash plugins/opencode-measure-guard/scripts/check-parity.sh || rc=1; bash plugins/opencode-measure-guard/tests/install.sh || rc=1; bash tests/dsh/run.sh || rc=1; bash tests/spec_review_gate/run.sh test_s2_role_docs.sh || rc=1; exit $rc'

PROJECT_LINT='bash plugins/dsh-measure-guard/scripts/check-parity.sh && bash plugins/opencode-measure-guard/scripts/check-parity.sh'
PROJECT_CHECKS='bash tests/dsh/run.sh && bash plugins/opencode-measure-guard/tests/install.sh'
PROJECT_TESTS='bash tests/spec_review_gate/run.sh && node --test plugins/dsh-measure-guard/tests/*.test.js && (cd plugins/opencode-measure-guard && bun test)'
```

- Why the override of `PROJECT_CHECKS` and `PROJECT_TESTS`: the committed values never run `bun test` of the OpenCode plugin. Final acceptance would pass without one new guard test (anti-pattern A4).
- Green checkpoint G1 (after Task 1.3, guard only): `rc=0; (cd plugins/opencode-measure-guard && bun test) || rc=1; bash plugins/opencode-measure-guard/scripts/check-parity.sh || rc=1; exit $rc`. Both new bun files and the parity check must pass. The two bash scripts stay red until Task 1.4.
- Green checkpoint G2 (after Task 1.4) is `GREEN_TEST_COMMAND`. It is the phase Green gate.

Verified baseline at `62bd6b0` (this strategy run): plugin `bun test` 207 pass, 0 fail; both parity checks print `parity: ok`; `plugins/opencode-measure-guard/tests/install.sh` prints `[PASS]`; `tests/dsh/run.sh` 15 passed, 0 failed (clean export of the base); `tests/spec_review_gate/run.sh` 28 suites, PASS=28, FAIL=0; `node --test plugins/dsh-measure-guard/tests/*.test.js` exit 0. `GREEN_TEST_COMMAND` as written exits 0 at base (this strategy run).

## 3. phase_base_sha

The orchestrator captures `phase_base_sha` once, after both steps below:

1. The strategy commit exists and `role-gate --role strategy` passes.
2. The orchestrator runs `git -C /home/daniebo/Desktop/measure-wt-trial-side-b-track rev-parse HEAD` before it spawns Red.

The output is `phase_base_sha`. It must differ from `62bd6b0` (the strategy role base predates this strategy). `git merge-base --is-ancestor <strategy_sha> <phase_base_sha>` must exit 0. The orchestrator puts the value in the Red brief and never recomputes it.

## 4. Red (Task 1.2): files, cases, base failure

Red changes test files only. Red commits the PM file `plugins/opencode-measure-guard/tests/trial-side-b.test.ts` from `ddf2e7a` as it is (spec review F3) and adds the files below. Plan Task 1.2 names FR-1 and FR-5 only. The strategy also puts the artifact tests for FR-3, FR-4, and the docs into Red, so Task 1.4 has a red to turn green. Default: Red includes them.

Rules for every new test:

- Each test runs in a temporary HOME. A bun test sets `process.env.HOME` in `beforeEach` and restores it in `afterEach`. A bash test aborts unless `$HOME` starts with its `mktemp -d` folder. No test writes the real `~/.config` or `~/.local/state`.
- A bash test counts its checks and does not stop at the first failure. It prints `PASS: <label>` or `FAIL: <label>` per check and ends with `=== Total: N checks (PASS=a, FAIL=b) ===`. Exit 1 when `b > 0`.
- A deny assertion matches the exact refusal text `not an approved route`. A crash or another error is not a deny.
- Each deny row has an allow control built by the same fixture builder. A broken fixture then cannot fake a deny.

| File | Covers | Base failure mode (Red must show it) |
|---|---|---|
| `plugins/opencode-measure-guard/tests/trial-side-b.test.ts` (PM, as is) | `trialSideB` and `duelSideBId` pure cases, spawn hook cases | File-level link error: `Export named 'trialSideB' not found` (0 pass, 1 fail, 1 error; verified). Accepted for this file only. |
| `plugins/opencode-measure-guard/tests/trial-side-b-hook.test.ts` (new) | FR-1 and FR-2 through `guard.onToolBefore` and `onToolAfter`. It imports no new export, so it fails by assertion. | At least 3 allow cases fail with `not an approved route`. The deny and no-regression cases pass at base. |
| `tests/dsh/test-trial-side-b-install.sh` (new) | FR-5 installer rows | `FAIL` lines for the missing `agents/coder-orchestrator.md`, the missing install, and the row pattern. The sanity checks pass. |
| `tests/dsh/test-trial-side-b-prompts.sh` (new) | FR-3, FR-4, FR-5 fold-in, A11 docs | One `FAIL` line for each missing sentinel. |

`tests/dsh/run.sh` runs `test-*.sh` by glob, so the two bash files join `PROJECT_CHECKS` with no extra wiring.

### 4.1 Hook file (FR-1, FR-2)

- **H1 allow matrix.** For every entry of `ROLE_OF_AGENT` (an existing export), a duel of the same role allows the spawn. Cover `measure-ux-browser-review` with and without a picture brief (both map to `review-c`). Assert the matrix holds all entries (`Object.keys(ROLE_OF_AGENT).length`, at least 12), so an empty loop cannot pass.
- **H2 role confusion.** For every entry, a duel of another role refuses the spawn.
- **H3 one-condition flips.** Start from the all-true allow case. Flip exactly one condition for each row. Every row refuses.
  - Marker: absent; `side a`; `side bravo` (prefix trap); `d-1000` against row `d-100` (id prefix trap).
  - Duel row: other `b_route`; other spawn model; `b_class` in `free`, `candidate`, `approved`, empty, `TRIAL`; `state` in `decided`, `settled`, `void`, `shadow`, empty, `OPEN`.
  - One extra allow row: the state `offered` allows.
  - Stage record: `stage` in `candidate`, `retired`, `approved`, `TRIAL`; no record for the model; `repos` absent, `[]`, `["other-repo"]`, a prefix of the repo name inside an array, the repo name as a plain string, `"all "` with a trailing space.
  - `stages.json` text: empty, `{`, `[]`, `null`, `{"routes":[]}`, `{"routes":null}`, `{"version":1}`.
- **H4 fail closed on I/O.** Each case refuses with the standard text and throws no other error: `HOME` unset; `HOME` empty; duel database missing; database file holds garbage bytes; database has no table `duel`; table lacks a needed column; `stages.json` is a folder.
- **H5 read only.** The sha256 of the duel database and of `stages.json` is equal before and after an allow and a deny. A missing database is still missing afterward.
- **H6 note (FR-7 input).** After an allowed spawn, the tool output carries a note that holds `d-100` and `stage trial route`. An approved-route spawn carries no trial note.
- **H7 no regression.** An approved route stays allowed when the brief holds a marker and the database is missing. The refusal text for an unapproved normal spawn is unchanged.
- **H8 prototype keys.** The spawn models `__proto__`, `constructor`, and `toString`, with a duel row that names the same route and no stage record, refuse.
- **H9 parity, not vacuous (FR-2).** Both `mods/measure-guard/hooks/guards.ts` and `plugins/opencode-measure-guard/src/core/guards.ts` hold `export const trialSideB` and `export const duelSideBId`. The two files are equal. `bash plugins/opencode-measure-guard/scripts/check-parity.sh` exits 0. The symbol check fails at base. The bare parity check passes at base because neither copy changed (A4).

### 4.2 Install script (FR-5)

The script runs the real installer on a fixture git repo. The repo holds the real `agents/` files, the decoys `agents/coder-orchestrator-old.md`, `agents/xcoder-orchestrator.md`, and `agents/notes.md`, and the agents rows of the real `bin/install-targets.tsv`. The temporary HOME holds the target parent folders.

- **I1** The real repo has a non-empty `agents/coder-orchestrator.md`.
- **I2** The install exits 0 (exit 2 means a kept local edit). The output holds no `warn:` line and no `skip` line for an agents target.
- **I3** `$HOME/.config/opencode/agents/coder-orchestrator.md` is byte equal to the source.
- **I4** Every `agents/measure-*.md` is installed, byte equal, in both `~/.config/opencode/agents` and `~/.agents/agents`. Compare the labeled counts `installed: N` and `source: N`.
- **I5** The decoys are absent in both targets. `coder-orchestrator.md` is absent in `~/.agents/agents` ("keeps as now").
- **I6** `--check` exits 0 in the fixture world after the install.
- **I7** In the real `bin/install-targets.tsv`, each target has exactly one row. The row for `~/.config/opencode/agents` has the pattern `@(measure-*|coder-orchestrator).md`. The row for `~/.agents/agents` has `measure-*.md`.
- **I8** The sha256 of `~/.config/opencode/agents/measure-orchestrator.md` of the real HOME is equal before and after the script.

### 4.3 Prompt and docs script (FR-3, FR-4, FR-5 fold-in, A11)

Every check reads one named line, not the whole file, and uses whole-word tokens (A7).

- **P1** `agents/coder-orchestrator.md`: the step `4.` sub-line `c.` holds `trial`, `Never skip a trial side b`, `red`, `green`, `small`, `record`. The line under `## Cost guardrails` for metered routes holds `stage `trial`` and `never refuse`.
- **P2** `agents/measure-orchestrator.md`, line `Duels are live`: holds `red`, `green`, `small`, `record`, `coder-orchestrator.md`, `step 4 a to f`, `measure-mid-red`, `measure-jr-green`, `measure-closeout`.
- **P3** Same file, line `Review duel`: holds `non-deciding`, `never skip`, `not approved`, `stages.json`, `marker_b`, `trial`.
- **P4** Same file, rule 4 line: `Metered pay-per-token models need Daniel's approval.` and `stage `trial`` on one line.
- **P5** Fold-in sentinels, present: `scripts/jobs/duel pick`, `scripts/jobs/duel result`, `scripts/jobs/duel settle`, `scripts/jobs/ra-quota record`, `measure_exclusions.py`, `--tag "<track_id> P<n>"`. Absent: the heading `### Plan tiers` (the PM edit removed it).
- **P6** Docs (A11): `README.md` install table, `measure/tech-stack.md` OpenCode plugin row, and the role-spawn paragraph of `plugins/opencode-measure-guard/README.md` name `coder-orchestrator.md` or the trial side b rule.

## 5. Green and closeout gates

| Gate | When | Command and pass condition |
|---|---|---|
| G1 | End of Task 1.3 | See section 2. Both new bun files pass. Parity prints `parity: ok`. |
| G2 (Green gate) | End of Task 1.4 | `GREEN_TEST_COMMAND`. Exit 0. |
| Source check | End of Task 1.4 | While the advantage-pr worktree exists: `diff <(git -C /home/daniebo/Desktop/advantage-pr-wt/trial-side-b-prompts show 2ecf71921:factory/live/opencode/agents/measure-orchestrator.md) agents/measure-orchestrator.md` is empty. Same for `coder-orchestrator.md`. Default: byte equal. Green lists each deviation in its log. |
| Phase gate | Phase acceptance | `PROJECT_LINT`, `PROJECT_CHECKS`, `PROJECT_TESTS` (section 2). All exit 0. |
| Final and closeout gate | Final acceptance, Task 1.8 | The same three commands at one HEAD. At final acceptance (before Task 1.5), `git -C /home/daniebo/Desktop/measure branch --contains <green_sha>` does not list `main`. |

Labeled counts (A3): the Green log records `bun test` as `N pass` and `N fail` read from the summary lines. Expected: `fail` 0 and `pass` greater than 207. The log never uses a bare digit match.

## 6. Fixtures, mocks, live proof

- **No mocks.** The hook tests use real sqlite files (`bun:sqlite`) and real JSON files in a temporary HOME. The install script uses the real installer and the real targets rows.
- **Marker fixture.** The literal `Duel: d-13073 side b` is the form that `scripts/jobs/duel` prints as `marker_b` (lines 1597 and 1998, verified by the spec review and this strategy). The tests do not read the advantage-pr repo.
- **L1 live-data probe (read only, before Task 1.5).** Run in `plugins/opencode-measure-guard` on the Green source with the real HOME. It reads the newest `trial` row of `duels.sqlite` with `bun:sqlite` in read-only mode and the real `stages.json`. It calls `trialSideB` three times: the row as stored, the row with `state` set to `open` in memory, and the open row with a brief without a marker. It writes nothing. Expected: `null`, `d-<id>`, `null`.

  ```text
  bun -e 'import { Database } from "bun:sqlite"; import { readFileSync } from "node:fs"; import { DUEL_DB_FILE, STAGES_FILE, trialSideB } from "./src/core/guards"; const h = process.env.HOME!; const db = new Database(`${h}/${DUEL_DB_FILE}`, { readonly: true }); const row = db.query("SELECT id, role, repo, b_route AS bRoute, b_class AS bClass, state FROM duel WHERE b_class = ? ORDER BY CAST(substr(id, 3) AS INTEGER) DESC LIMIT 1").get("trial") as any; db.close(); const stagesText = readFileSync(`${h}/${STAGES_FILE}`, "utf8"); const m = `Duel: ${row.id} side b`; console.log("as stored", trialSideB({ stagesText, duel: row }, row.role, row.bRoute, m)); console.log("open in memory", trialSideB({ stagesText, duel: { ...row, state: "open" } }, row.role, row.bRoute, m)); console.log("no marker", trialSideB({ stagesText, duel: { ...row, state: "open" } }, row.role, row.bRoute, "Review the diff."))'
  ```

  This strategy run executed the probe on the PM guard (`ddf2e7a`). Result: row `d-13072` (`review-b`, `decided`) read; `null`; `d-13072`; `null`. The real database is not in WAL mode and the real `stages.json` shape matches the guard parse.
- **L2 install proof (Task 1.5).** Before the install, save the `--check` output as baseline B0 and the sha256 of each file that changes. After the install, check: each backup `<file>.bak-20261220-trial-b` equals the pre-install sha256; both installed prompts, `guards.ts`, and `guard.ts` are byte equal to the repo source; `~/.agents/agents/measure-orchestrator.md` equals the source; `coder-orchestrator.md` is absent from `~/.agents/agents` unless it was there before.
- **L3 smoke proof (Task 1.6, FR-7).** Use the next open trial duel from the normal flow. Never write a duel row, `stages.json`, or the ledger by hand. Evidence: the duel id, role, state, and `b_route` from `duel pick`; the side b spawn is not refused; the tool output holds a note that matches `stage trial route and the side b of duel d-[0-9]+`. A spawn without that note is not proof (the guard may have been off). No open trial duel means the task stays `[b]` with its owner, not `[x]`.
- **Runtime risk.** Bun runs the unit tests, so they cannot prove that the OpenCode host exposes `bun:sqlite`. If it does not, the guard fails closed and refuses every trial route. L3 is the only proof.
- **Marker drift risk.** If the duel tool changes `marker_b`, the guard refuses (fail closed). L3 catches it.

Artifact tests (sections 4.2 and 4.3, the `diff` against `2ecf71921`, the doc sentinels) prove file content only. They do not prove that an orchestrator obeys the prompt. No test proves that. Review C reads the prompt text, and L3 shows the first live use. State this in the closeout notes.

## 7. Guardrails and changed-contract risks

- **Fail closed.** Any missing, unreadable, or malformed evidence keeps the current refusal. The trial path never blocks an approved route (H7).
- **Optional parameter.** `roleSpawnDecision` gets an optional fourth parameter `trial`. Existing callers and tests stay unchanged.
- **Read only (NFR).** The guard opens the duel database read-only. It writes nothing in `ra-quota`, `duel`, or `stages.json` (H5).
- **Parity (FR-2).** Green edits both copies in one commit. `check-parity.sh` compares `parse.ts`, `guards.ts`, and `types.ts`.
- **Branch rule (F1).** The cron `17 * * * *` installs from `main`. The orchestrator checks before each role spawn that no commit of this track is on `main`.
- **Existing readers of the prompts.** `plugins/opencode-measure-guard/tests/context.test.ts` requires every line of the rule section inside `agents/measure-orchestrator.md`. `tests/spec_review_gate/test_s2_role_docs.sh` reads the same file. Both stay in the Green gate. This strategy ran both on a copy that holds the `2ecf71921` prompts. `context.test.ts` passed (9 pass, 0 fail). `test_s2_role_docs.sh` gave 89 of 90 checks. The one failure needs git history, and the unchanged copy gives the same failure. The real worktree gives 90 of 90 at base.
- **Guard refusal text.** Existing tests match `not an approved route`. The text stays.
- **Ranking intent.** A trial side b is non-deciding. Review C checks that the prompts say so (P3).
- **Adversarial targets** (report findings; Red tests need not cover them): the marker is not anchored to a whole line, so `xx Duel: d-100 side b` matches; the same duel id can start side b more than once while the state is `open`; two markers in one brief (the first wins); a marker for a duel of the same route and role in another repo, which the `repos` check must stop.
- **Excluded suites.** The own suite of `mods/measure-guard` fails at base (12 fail, 12 errors: `Cannot find module 'claude-code/testing'`). It is not part of any gate. The parity check and the plugin suite prove the mod copy.

### D1: `--check` exit 0 (FR-5 last bullet, Task 1.5)

At base, `bin/install-measure-skill --ref HEAD --check` against the real HOME exits 1 and lists 17 `local-edit` lines. Only two are the orchestrator prompts (`~/.config/opencode/agents` and `~/.agents/agents`). The other 15 are: 13 role prompts in `~/.config/opencode/agents` (2 to 11 diff lines each), and `SKILL.md` of `measure-orchestrator` (8 diff lines) and `build-graph` (622 diff lines) under `~/.agents/skills`. Copying the two prompts cannot make `--check` exit 0.

Default until the orchestrator decides otherwise: Task 1.5 passes when the `--check` output after the install (a) names no plugin file, no `coder-orchestrator.md`, and neither `measure-orchestrator.md`, and (b) equals baseline B0 minus those two lines (15 lines, exit 1). Exit 0 needs a separate decision to fold or adopt the 15 files. The orchestrator must record the choice in plan.md Task 1.5. (Superseded by c609847: D1 option C; the rollout card `measure_trial_side_b_rollout_20261221` checks that `--check` names none of this track's files.)

## 8. Intentionally red suites

| Suite | State | Handling |
|---|---|---|
| Plugin `bun test` aggregate | Red from the Red commit to G1, by design | Gate the Red phase with `RED_TEST_COMMAND` only. After G1 the aggregate must be green. |
| `tests/dsh/run.sh` aggregate | Red from the Red commit to G2, by design (two new scripts) | Same. Do not run it as a Red or G1 gate. |
| `mods/measure-guard` own suite | Red at base, unrelated | Excluded (section 7). |
| `install-measure-skill --check` on the real HOME | Exit 1 at base, unrelated | Decision D1. |

The Red log lists, for each new file, its pass count, its fail count, and the first failure message. Red also states that all pre-existing suites keep their base result.

## 9. Anti-pattern coverage

A1 and A8 are retired. A2 does not apply (no publish gate).

| Class | Defense in this phase |
|---|---|
| A3 digit-only count | Counts come from labeled lines: `N pass`, `PASS=a, FAIL=b`, `installed: N` against `source: N`. No `[0-9]+` match. |
| A4 vacuous pass | H1 asserts the matrix size. H9 asserts the symbols, not only parity. I2 forbids `skip` lines, so an install that skipped a target cannot pass. Every deny row has an allow control. Red must fail by assertion, except the PM file (link error). A missing test file is not a Red. |
| A5 false claim | A plan task gets `[x]` only with the command, its exit code, and the sha in the line. The text "all checks pass" appears only after a run. |
| A6 registry overstatement | `tracks.md` and handoffs say "installed, smoke pending" until L3 passes. "Live" needs the L3 evidence (AGENTS.md section 7). The adversarial result must be green before "resolved". |
| A7 over-broad filter | P1 to P5 read one named line with whole-word tokens. No filter drops lines with bare words such as `never` or `not`. H-tests match the exact refusal text, so a crash never counts as a deny. |
| A9 archived paths | The new tests read `agents/`, `bin/`, `plugins/`, `mods/`, and README files only. None reads `measure/tracks/<this track>/`, which closeout moves. |
| A10 generated facts | Not applicable: the repo has no `measure/generated/` folder and no pre-commit hook. |
| A11 doc drift | P6 checks the install table, the tech-stack row, and the plugin README paragraph. `measure/product.md` says "14 role definitions"; the 14 `measure-*` roles stay true. Review A confirms. |

## 10. Risk by task

| Task | Risk | Reason |
|---|---|---|
| 1.2 Red | medium | Tests only. The risk is a weak Red (section 4 rules). |
| 1.3 Green guard | high | Authorization logic; fail-closed contract. Review B and adversarial testing apply. |
| 1.4 Green prompts and targets | medium | Prompt text changes agent behavior; the installer row adds a file to a shared target. |
| 1.5 Install | high | Shared live tools, all project sessions. Dated backups and the branch rule limit the harm. |
| 1.6 Smoke | medium | Live spawn on a trial route; the evidence rules above apply. |
| 1.7 Clean up | low | Branch and worktree removal. Check `git status` first (AGENTS.md section 7). |

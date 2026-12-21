# Test strategy: Maker pair gives Claude to Green first

Track: measure_maker_pair_green_first_20261221. Phase: "Phase 1: Green-first maker pair" (the only phase). Short id: maker_pair_green_first. Strategy role base: `961e2bab425fc0b48a1540014d792a9df2cf4c54`. Written 2026-12-21 (ra-quota run 13920).

All work runs in the worktree `/home/daniebo/Desktop/measure-wt-maker-pair` on branch `measure/maker_pair_green_first_20261221`. No commit of this track reaches `main` before closeout (Task 1.3). Install and first live use belong to the rollout card `measure_maker_pair_green_first_rollout_20261221`.

## 1. Decisions

| Item | Decision and reason |
|---|---|
| Phase risk | `medium`. The change is prompt text only, with no code. After the rollout it steers the Red and Green picks of every Measure session in every project. A wrong rule can put Red and Green in one family. Dated backups make the install reversible. |
| Review A (correctness) | **Applies** (standard). Review A checks FR-1 to FR-4 against the spec text and the seven checks. |
| Review B (security) | **Not applicable.** No code, no authorization path, no secret, no new input parse. The `--task` brief text already goes to `duel pick` today; the dry run adds the same shape to `ra-quota pick`. Record `not_applicable` with this reason. |
| Review C (UX/API) | **Applies.** The prompt is the interface of the orchestrator agent. Review C checks that each command is complete and copyable, that the order is clear, and that the dry run can never be read as a pick. Scope: rule 2, the "Duels are live" line, and the SKILL.md bullet. |
| Adversarial testing | **Applies, report only.** Target: misreadings and edge cases of the new rule (section 8). No product code exists to attack, so the pass reads the prompt and runs read-only dry runs. It writes no duel, run, or ledger row. |
| UX browser review | **Not applicable.** No web or TUI path changes. `PROJECT_DEV_URL` is empty. Record `ux_applicability: not_applicable`. |
| Phase acceptance and final acceptance | Apply (standard). |

## 2. Commands

`measure/gates.json` holds the DSH plugin commands. They do not run the new test, so the Red gate would see no failure. An environment variable wins over `gates.json` (`gate_value`). The orchestrator sets these variables for every role gate of this track. Strategy does not edit `gates.json`.

```text
RED_TEST_COMMAND='bash tests/dsh/test-maker-pair-green-first.sh'

GREEN_TEST_COMMAND='rc=0; bash tests/dsh/test-maker-pair-green-first.sh || rc=1; bash tests/dsh/run.sh || rc=1; bash tests/spec_review_gate/run.sh || rc=1; (cd plugins/opencode-measure-guard && bun test tests/context.test.ts) || rc=1; git diff --quiet 961e2bab425fc0b48a1540014d792a9df2cf4c54 -- skills/measure-orchestrator/scripts/measure_exclusions.py || rc=1; exit $rc'

PROJECT_LINT='bash plugins/dsh-measure-guard/scripts/check-parity.sh && bash plugins/opencode-measure-guard/scripts/check-parity.sh'
PROJECT_CHECKS='bash tests/dsh/run.sh'
PROJECT_TESTS='bash tests/spec_review_gate/run.sh && node --test plugins/dsh-measure-guard/tests/*.test.js && (cd plugins/opencode-measure-guard && bun test)'
```

- Run every test command through `/home/daniebo/Desktop/advantage-pr/scripts/jobs/heavy-run.sh -c "CMD"`. On exit 75, wait and retry through the wrapper.
- `PROJECT_TESTS` adds the plugin `bun test`, because `tests/context.test.ts` reads `agents/measure-orchestrator.md`.
- The `git diff --quiet` step is the FR-4 guard: `measure_exclusions.py` stays byte equal to the role base.

Verified baseline at `961e2ba` (this strategy run, through `heavy-run.sh`): `tests/dsh/run.sh` gives `summary: 18 passed, 0 failed`. `tests/spec_review_gate/run.sh` gives `28 suites (PASS=28, FAIL=0)`. Plugin `bun test` gives `364 pass`, `0 fail`. `node --test plugins/dsh-measure-guard/tests/*.test.js` gives `pass 393`, `fail 0`. Both parity checks print `parity: ok`.

### 2.1 Same commands on both duel worktrees

The Red pick and the Green pick use `--checked-by test`. When a pick returns a `duel`, both sides run the same commands on their own worktree, and the orchestrator compares the labeled results:

| Role | Command on side a and side b | Pass condition |
|---|---|---|
| Red | `RED_TEST_COMMAND` | Exit 1. Each check (a) to (g) prints `FAIL`. Each sanity check and control prints `PASS`. |
| Red | `bash tests/dsh/run.sh` | `summary: 18 passed, 1 failed`, and the failed name is `test-maker-pair-green-first.sh` only. |
| Red | Scope: `git diff --name-only PHASE_BASE_SHA HEAD` | Only `tests/dsh/test-maker-pair-green-first.sh` and `measure/` paths. |
| Green | `GREEN_TEST_COMMAND` | Exit 0. |
| Green | Scope: `git diff --name-only RED_SHA HEAD` | Only `agents/measure-orchestrator.md`, `skills/measure-orchestrator/SKILL.md`, and `measure/` paths. |
| Green | Test lock: `git diff --quiet RED_SHA HEAD -- tests/` | Exit 0. Green never edits a test. |

`PHASE_BASE_SHA` is the value of section 3. `RED_SHA` is the shipped Red commit.

## 3. phase_base_sha

The orchestrator captures `phase_base_sha` once, after both steps below:

1. The strategy commit exists and `role-gate --role strategy` passes.
2. The orchestrator runs `git -C /home/daniebo/Desktop/measure-wt-maker-pair rev-parse HEAD` before it runs the Green dry run of section 6.

The output is `phase_base_sha`. It must differ from `961e2ba`, because the role base predates this strategy. `git merge-base --is-ancestor STRATEGY_SHA PHASE_BASE_SHA` must exit 0. The orchestrator puts the value in the Red brief and never recomputes it.

## 4. Red (Task 1.1): `tests/dsh/test-maker-pair-green-first.sh`

Red adds one file, `tests/dsh/test-maker-pair-green-first.sh`. `tests/dsh/run.sh` runs `test-*.sh` by glob, so no wiring change is necessary.

Rules for the file:

- It reads repository files only. It never calls `ra-quota`, `duel`, or the network. A real `duel pick` records a run.
- It writes nothing outside a `mktemp -d` folder. It never touches the real HOME.
- It counts the checks and does not stop at the first failure. It prints `PASS: LABEL` or `FAIL: LABEL` for each check. It ends with `=== Total: N checks (PASS=a, FAIL=b) ===`. It exits 1 when `b` is more than 0.
- Each label starts with its letter, for example `(b) rule 2 runs the Green dry run before the Red pick`.
- Every match runs on a flattened block: the lines of the block joined with one space. A command that wraps over two lines then still matches.
- Code spans are the text between two backticks. The Red and Green command checks match inside one code span, so a token from another sentence cannot complete a match.

### 4.1 Anchors

| Name | Source and bounds |
|---|---|
| `MODEL_SEL` | `agents/measure-orchestrator.md`, from the line `## Model selection` to the line before the next line that starts with `## `. |
| `RULE2` | Inside `MODEL_SEL`, from the line that starts with `2. Independence:` to the line before the next line that starts with `3. `. |
| `DUELS` | Inside `MODEL_SEL`, the line that starts with `Duels are live`. |
| `SKILL_BULLET` | `skills/measure-orchestrator/SKILL.md`, section `## Model Selection` to the next `## ` line. The bullet is the `- ` item that names `measure_exclusions.py`, up to the next `- ` item or blank line. |

Sanity checks (pass at base and after Green; they defend against A4): each anchor is found and is not empty. `RULE2` starts with `2. Independence:`. `SKILL_BULLET` holds `measure_exclusions.py`.

### 4.2 The seven checks

Each check must fail on the base prompt. The column "Falsified by" names the text that makes the check fail after Green.

| Check | Anchor | Passes when | Base result | Falsified by |
|---|---|---|---|---|
| (a) dry-run command and sentence | `RULE2` | (a1) One code span holds `ra-quota pick green --json --dry-run`, `--tag`, and `--task`. (a2) `RULE2` holds `A dry run is a plan, not a pick.` (a3) `RULE2` holds `duel pick --dry-run` in a sentence that starts `Do not use`. | FAIL: no `--dry-run` in the file | The command outside rule 2, or without `--tag` or `--task`. |
| (b) order | `RULE2`, `DUELS` | (b1) Both `ra-quota pick green --json --dry-run` and `duel pick red --json --checked-by test` are in `RULE2`, and the dry-run offset is lower. A missing token is `FAIL`, never a skip. (b2) `DUELS` holds `rule 2` and `dry run` or `dry-run`: the one referring clause. | FAIL: neither command is in `RULE2`; `DUELS` has no `rule 2` | The Red pick before the dry run. |
| (c) Red pick tokens | `RULE2` | (c1) One code span matches `duel pick red --json --checked-by test`, then `--not-family`, then a value that holds `dry run` or `dry-run` (case-insensitive). (c2) `RULE2` holds `second list` and `trial list`, so a Red side b stays outside the Green dry-run family. | FAIL | A `--not-family` value that names the Red route, or a pick without `--checked-by test`. |
| (d) real Green pick | `MODEL_SEL` | (d1) One code span matches `duel pick green --json --checked-by test`, then `--not-family`, then a value that holds `Red` and no `dry`. (d2) `MODEL_SEL` holds `the real pick decides`. | FAIL: the `DUELS` Green command has no `--not-family` | The rule 2 sentence "For Green, add `--not-family <the Red route>`" alone. That sentence is not a pick command. |
| (e) never a duel | `RULE2` | `RULE2` holds `never opens a duel` and `never spawns a side`. | FAIL | A dry run that is said to open a duel. |
| (f) SKILL.md | `SKILL_BULLET` | The bullet holds `--dry-run`, `green`, and `--not-family`. | FAIL: no `--dry-run` | The step in another section of SKILL.md. |
| (g) shipped Red side only | `RULE2` | `RULE2` holds `shipped Red side` and `only` in one sentence. | FAIL | A rule that excludes both Red duel sides. |

Controls (pass at base and after Green; they make each matcher falsifiable):

- (b-ctl) The order function runs on the fixed string `X duel pick red --json --checked-by test Y ra-quota pick green --json --dry-run Z` and returns false.
- (c-ctl) The Red matcher runs on the code span `duel pick red --json --checked-by test --not-family <the Red route>` and returns false.
- (d-ctl) The Green matcher runs on the current `DUELS` Green command and on the rule 2 sentence `For Green, add --not-family <the Red route>`. Both return false. This answers the spec review observation: (d) anchors on a `duel pick green ... --not-family` command, not on the rule 2 sentence.

Red log: the `FAIL` label of each check (a) to (g), the Total line, and the `tests/dsh/run.sh` summary line. A missing test file is not a Red. A syntax error is not a Red.

Phrase lock: the tokens above come from the spec text (FR-1, FR-2). Green must use these phrases. If Green finds a token unworkable, Green stops and reports; Green never edits the test.

## 5. Green (Task 1.2) and closeout (Task 1.3) gates

| Gate | When | Command and pass condition |
|---|---|---|
| Green gate | End of Task 1.2 | `GREEN_TEST_COMMAND`, exit 0, and the scope and test-lock checks of section 2.1. |
| Phase gate | Phase acceptance | `PROJECT_LINT`, `PROJECT_CHECKS`, `PROJECT_TESTS`. All exit 0. Labeled summary lines in the result. |
| Final and closeout gate | Final acceptance, Task 1.3 | `GREEN_TEST_COMMAND` and the three project commands at one HEAD. `git -C /home/daniebo/Desktop/measure-wt-maker-pair branch --contains GREEN_SHA` does not list `main`. |

Labeled counts (A3): every log reads counts from labeled lines: `summary: N passed, M failed`, `PASS=a, FAIL=b`, `N pass`, `N fail`. Expected after Green: `tests/dsh/run.sh` 19 passed, 0 failed; the plugin `bun test` 364 pass, 0 fail.

## 6. Fixtures, mocks, and live proof

- **No mocks, no fixtures** except the fixed control strings of section 4.2. The test reads the real prompt files.
- **This track's own pair (spec Branch rule, F12).** Before the Red pick of this phase, the orchestrator runs by hand: `ra-quota pick green --json --dry-run --tag "measure_maker_pair_green_first_20261221 P1" --task "FIRST 300 CHARACTERS OF THE GREEN BRIEF"`. Then it runs `duel pick red --json --checked-by test --task ... --not-family DRY_RUN_ROUTE`, plus the `EXCLUDE:` line if one applies. At Green time it runs `duel pick green --json --checked-by test --task ... --not-family RED_ROUTE`. Record in plan.md Task 1.1 and Task 1.2: the dry-run route string, the Red pick `run_id` and route, the Green pick `run_id` and route, and the two families.
- **Evidence form (F13).** A dry run prints `run_id` null and has no ledger row. The evidence is the dry-run route string and the ledger run ids of the Red pick and the real Green pick. Never record a run id for a dry run.
- **Live behavior proof.** The test of section 4 proves file content only. It does not prove that an orchestrator obeys the prompt. The rollout card Task 1.4 holds the live proof: the next Red pick of any track carries `--not-family` with a dry-run route made before it, and the next Green spawn family differs from the shipped Red family. Closeout notes state this split.

## 7. Guardrails and changed-contract risks

- **Existing readers of the same lines.** `tests/dsh/test-trial-side-b-prompt-fixes.sh` checks F1a to F1h on the `DUELS` line. F1a needs the exact text `duel pick red --json --checked-by test --task "<the first 300 characters of the brief>"`; F1b needs the same for `green`. `tests/dsh/test-trial-side-b-prompts.sh` P2 and P5 read the same line and file. `tests/spec_review_gate/test_s2_role_docs.sh` reads `## Model Selection` of SKILL.md. `plugins/opencode-measure-guard/tests/context.test.ts` reads the agent file. All stay in the Green gate, unchanged. Green therefore keeps the four `DUELS` commands byte equal. Green adds the referring clause and puts any `--not-family` after the `--task` value or in rule 2.
- **Rule 2 stays.** The sentence "For Green, add `--not-family <the Red route>`", the exclusion scope, and the `measure_exclusions.py` command stay. The new steps add to rule 2.
- **FR-4.** `measure_exclusions.py` is unchanged (gate step in section 2).
- **Out of scope.** `agents/coder-orchestrator.md`, ra-quota, and the duel tool stay unchanged. The Green scope check enforces this.
- **Shared live prompt (AGENTS.md section 7).** The installed prompts change the routing of all projects. The rollout card holds the dated backups and the install. No phase role installs anything.
- **Branch rule.** Main moves only after closeout. A rebase on main before closeout re-runs `GREEN_TEST_COMMAND`.

## 8. Adversarial targets (report only)

- The dry run exits with no route, a WAIT, or `HOLD` (exit 4). The spec does not say how the Red pick runs then. Report the gap; Green does not add rules beyond the spec.
- The Red pick exits with no route because the dry-run family was the only free family. Rule 3 then applies; check that the text does not turn the dry-run exclusion into a permanent `--not-family`.
- The dry-run output shows a `duel` value. The text must make clear that nobody spawns a side for it (check (e)).
- The real Green pick returns the family of the dry run, of another family, or the family of Red side b. Check that `--not-family RED_ROUTE` and the shipped-side rule keep Red and Green apart.
- A brief that holds a double quote or more than 300 characters in `--task` of the dry run.

## 9. Intentionally red suites

| Suite | State | Handling |
|---|---|---|
| `tests/dsh/test-maker-pair-green-first.sh` | Red from the Red commit to the Green commit, by design | It is the Red gate (`RED_TEST_COMMAND`, expect failure). |
| `tests/dsh/run.sh` aggregate | Red from the Red commit to the Green commit (one failed file) | Not a Red gate. The Red log shows `18 passed, 1 failed` with the new file as the only failed name. |
| All other suites | Green at base | They keep the base result at Red and Green. |

## 10. Anti-pattern coverage

A1 and A8 are retired. A2 does not apply (no publish gate). A10 does not apply (no `measure/generated/` folder).

| Class | Defense in this phase | Falsification condition |
|---|---|---|
| A3 digit-only count | Counts come from labeled lines (section 5). The test prints a labeled Total line. | A log that cites a bare number fails review. |
| A4 vacuous pass | Sanity checks prove each anchor is found and not empty. (b1) fails when a token is missing. The controls of section 4.2 prove each matcher can return false. Each check fails at base. | An empty anchor, a skipped order check, or a matcher that accepts a control string. |
| A5 false claim | A plan task gets `[x]` only with the command, its exit code, and the commit sha. | A plan line "all checks pass" while `GREEN_TEST_COMMAND` exits 1. |
| A6 registry overstatement | `tracks.md` and handoffs say "built, not proven" until the rollout card Task 1.4 records the live picks. | "Live" or "done" without the pick evidence of section 6. |
| A7 over-broad filter | Each check reads one named block (section 4.1) and matches inside one code span. No line filter drops lines with bare words such as `never` or `not`. Checks (e) and (g) need those words. | A filter that drops the `never opens a duel` line makes (e) fail. |
| A9 archived paths | The test reads `agents/` and `skills/` only. It reads no `measure/tracks/` path, which closeout moves. | A `measure/tracks/` path in the test. |
| A11 doc drift | The only docs of the pair rule are `agents/measure-orchestrator.md` and SKILL.md, and the test covers both. `README.md`, `measure/product.md`, and `measure/tech-stack.md` do not describe the Red and Green pick order. Review A confirms. | A doc that still says Red picks first after Green. |

## 11. Risk by task

| Task | Risk | Reason |
|---|---|---|
| 1.1 Red | `medium` | Tests only. The risk is a weak matcher that passes on the rule 2 sentence (controls of section 4.2). |
| 1.2 Green | `medium` | Prompt text for all sessions after the rollout. The existing line checks limit the edit. |
| 1.3 Closeout | `low` | Branch-local archive. Main does not move. |

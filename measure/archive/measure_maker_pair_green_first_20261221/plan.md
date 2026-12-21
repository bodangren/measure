# Plan: Maker pair gives Claude to Green first

Status: done, created 2026-12-21 (PM card, P0), closed 2026-12-22.

Source: PM card, 2026-12-21 05:45 ICT.

Branch rule: base commit `920b6a6eb471f117c6b4bae2bef62c97abe5ba34` is the tip of `main` when this card rebased on 2026-12-21. The trial side b track is closed and installed. That track rewrote the same prompt lines, and this card rebased on main after its closeout. The spec and plan are on main from 2026-12-21 (PM order, 15:45). Implementation (Red, Green, closeout) still runs on branch `measure/maker_pair_green_first_20261221` in the worktree `/home/daniebo/Desktop/measure-wt-maker-pair`, which rebases on main. Main takes the implementation only after final acceptance and closeout. The rollout uses dated backups like the trial rollout card. The light card `measure_maker_pair_green_first_rollout_20261221` holds install and first live use.

## Phase 1: Green-first maker pair

- [x] Task 1.1: Red: prompt contract tests in `tests/dsh/test-maker-pair-green-first.sh` (failing first). Red commit `35dee44`.
  - Red commit `35dee441bc568e568452360c751a4f30fc3a59cc` adds the test file. At that commit `bash tests/dsh/test-maker-pair-green-first.sh` through `heavy-run.sh` exits 1 and prints `=== Total: 16 checks (PASS=9, FAIL=7) ===`. Checks (a) to (g) print `FAIL`; the six sanity checks and the three controls (b-ctl, c-ctl, d-ctl) print `PASS`.
  - At that commit `bash tests/dsh/run.sh` through `heavy-run.sh` exits 1 and prints `== summary: 18 passed, 1 failed ==`. Only `test-maker-pair-green-first.sh` fails.
  - Satisfiability check on a temporary copy under `/tmp/opencode` with a planned Green prompt edit: `=== Total: 16 checks (PASS=16, FAIL=0) ===`, exit 0. The worktree prompt files did not change.
  - Red result log: `measure/runs/measure_maker_pair_green_first_20261221/red-35dee44.log`.
- [x] Task 1.2: Green: prompt and SKILL.md change. Commit `d806d96` (implementation: `agents/measure-orchestrator.md`, `skills/measure-orchestrator/SKILL.md`). Phase base `9e01978`, Red record `6af1bc8`.
  - Targeted Red command `bash tests/dsh/test-maker-pair-green-first.sh` through `heavy-run.sh`: exit 0, `=== Total: 16 checks (PASS=16, FAIL=0) ===`.
  - `GREEN_TEST_COMMAND` through `heavy-run.sh`: exit 0. `tests/dsh/run.sh` gives `summary: 19 passed, 0 failed`. `tests/spec_review_gate/run.sh` gives `28 suites (PASS=28, FAIL=0)`. `bun test tests/context.test.ts` gives 9 pass, 0 fail. `measure_exclusions.py` is byte equal to `961e2bab`.
  - Role gate `measure-jr-green` exits 1: the phase still has open tasks (1.1 `[~]`, 1.3 `[ ]`), and its result log argument named a gate output file. Result block: `measure/runs/measure_maker_pair_green_first_20261221/green-d806d96.log`.
  - Pick evidence (dry run, Red pick, real Green pick run ids): not recorded in this run. The live proof belongs to rollout Task 1.4.
  - Remediation r1 (Review C F1): commit `090a8ac` puts the full path `~/Desktop/advantage-pr/scripts/jobs/duel` on the rule 2 Red and Green picks in `agents/measure-orchestrator.md`. `GREEN_TEST_COMMAND` through `heavy-run.sh`: exit 0, the new test stays `PASS=16, FAIL=0`.
- [x] Task 1.3: Closeout on the branch, before main moves. Track archived to `measure/archive/measure_maker_pair_green_first_20261221/`; manifest `measure/archive/measure_maker_pair_green_first_20261221/automation-supervisor-closeout-manifest.json`; closeout commit recorded in the next commit.

### Follow-up (not in Phase 1)

- Review C F2: the dry run gives no route, WAIT (exit 3) or a bad value (exit 2); rule 2 does not say what to do. HOLD (exit 4) is covered.
- Review C F3: `SKILL.md` line about 155 has a dry-run command without `--tag` and `--task`; replace the wording "the EXCLUDE line" (`measure_exclusions.py` prints an empty EXCLUDE line).
- Review C F4: two paragraphs exist only in the installed `~/.config` prompt; rollout Task 1.3 must record them before it copies the repo prompt.
- Review A nit: plan evidence points to `red-35dee44.log` and `green-d806d96.log`, which are not in this worktree.
- Orchestrator note: `measure_prereq.py` returns an empty applicability for the test-strategy table layout of this track, so phase acceptance must pass `--require adversarial-testing`.

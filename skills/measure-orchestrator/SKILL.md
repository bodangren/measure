---
name: measure-orchestrator
description: Orchestrate Measure track execution with dedicated subagents, role-specific models, TDD handoffs, audit contracts, and deterministic inter-phase checks. Use this skill whenever the user asks to run Measure automation, supervise a Measure track or phase, delegate Red/Green/review/acceptance/closeout work to subagents, verify phase gates, or archive completed Measure tracks.
---

# Measure Orchestrator

Use this skill to turn a Measure track into a coordinated sequence of focused subagents. The Measure subagents (`measure-spec-review`, `measure-strategy`, `measure-mid-red`, `measure-jr-green`, `measure-review-a-correctness`, `measure-review-b-security`, `measure-review-c-ux-api`, `measure-phase-acceptance`, `measure-adversarial-testing`, `measure-ux-browser-review`, `measure-final-acceptance`, `measure-closeout`, `measure-orchestrator-audit`) are registered subagent types on harnesses with a role registry. Start each one with the subagent tool of the harness, and give the role name as the subagent type. `scripts/measure_interphase_checks.py` provides mechanical checks between handoffs.

On the DeepSeek Harness there is no role registry: a role is a prompt given to a subagent, and the orchestrator supplies the provider and model. Read `references/dsh.md` for the subagent tools, the fixed role-to-model table, the prompt template, the per-role restrictions, the independence rule, and the guard-marker handoffs before spawning a Measure role there.

## Quick start

1. Find the Measure repo root. It must contain `measure/index.md`, `measure/tracks.md`,
   `measure/anti-patterns.md`, and `measure/tracks/`.
2. Read `measure/index.md`, `measure/tracks.md`, `measure/anti-patterns.md`, the
   selected track `spec.md`, the selected track `plan.md`, and `test-strategy.md` if
   present.
3. Run:

```bash
python3 ~/.agents/skills/measure-orchestrator/scripts/measure_interphase_checks.py status --repo .
```

Use the first listed incomplete phase as the next phase unless the user names one. A
phase with only deferred tasks shows as "all phases complete"; verify that its `[b]`
markers are intentional before you declare success.

## Anti-Patterns Registry

Every project that uses the orchestrator should have a `measure/anti-patterns.md` that
catalogs orchestrator anti-patterns caught in that project or in the framework. The
catalog uses an A1–AN naming scheme; the orchestrator's auditors and reviewers consult
it before passing phase acceptance. A starter catalog with 11 entries (A1–A11) lives at
`references/anti-pattern-catalog.md` in this skill; projects extend it with project-
specific entries as they catch new classes of failure. The `measure-orchestrator-audit`
subagent appends new entries to project `measure/anti-patterns.md` when it catches a
new class of failure that the framework doesn't yet cover.

## Marker Vocabulary (Standardized)

Every plan uses these three markers:

- `[x]` — complete
- `[~]` — in-progress (live implementation; AI or human is working on it)
- `[b]` — blocked / human-gated (with trailing `deferred:<owner>` field)

The legacy `[ ]` (space) marker is **deprecated**. Some plans still use it for
"deferred" or "not started". When a plan has `[ ]` (space) markers,
reclassify them to `[b]` with `deferred:<owner>` per the verification-checkpoint rule.

A task is blocked only by structure:
- `[b]` checkbox state
- trailing `deferred:<owner>` field (e.g. `… — deferred:phikul`)

A free-text occurrence of the word "deferred" does not drop a task from the
incomplete count.

## Lanes

The lane decides the gates. Run this before the first role of a card and each phase.

```bash
python3 ~/.agents/skills/measure-orchestrator/scripts/measure_interphase_checks.py lane --repo . --track TRACK --phase "Phase 2"
```

Run only the reviews and acceptances that it prints.

- light: no strategy, spec review, or acceptance. Code (tests, lint settings): one Green run, the project checks, and Review A. No code: no review; the result line on the card is the proof.
- standard: Review A and the listed reviews. One final acceptance; a phase acceptance only when listed. No adversarial pass.
- full (sign-in, access rights, payments, migrations, data deletion): each review that applies to the files, phase acceptance, and final acceptance.
- A person raises the lane with `"lane"` in `metadata.json` or with `--lane`. Nothing lowers it. Raise it for plain-logic access rules.
- Put `[goes_live]` on a phase heading when the phase goes live by itself.
- Commit first. `- Paths:` adds uncommitted files; before code, it gives the lane.
- A card in work takes the lane at its next phase. Do not restart it.
- `SAMPLE: yes` asks for the full set; it blocks nothing. Record what the lane missed: `measure_interphase_checks.py lane-sample --repo . --track TRACK --found "TEXT" --serious yes|no`.

## Role Order

Run roles in this order; the lane decides which of them run. Strategy, Mid, and Jr are sequential. Reviews A, B, and
C, the adversarial pass, and the UX review (each one that applies) start together
on the Green HEAD. The orchestrator waits for all of them before it routes any
finding. Green then gets one brief with all blocking findings. No finding goes to
Green while another check of that HEAD still runs. The adversarial role commits
its tests only after the reviews of that HEAD end, or it works in its own
worktree. It writes them in new files. After a remediation commit, only a role that failed reviews the fix.
It reads only the fix (`fix_base_sha`, the head of its failed result, to HEAD)
and the routed findings. When the fix changes sign-in,
access rights, student data, payments, or a database migration, Review B also
runs again. A failed phase acceptance reviews its own fix. Phase acceptance runs
last, on an immutable HEAD. The
audit role runs at any point (recommended: weekly). A required final acceptance
passes before Closeout.

A phase with security, authorization, data loss, or payment work keeps every
check. No rule here removes a check for it.

0. `measure-spec-review` (once per track, phase "track setup", before the first `measure-strategy`)
1. `measure-strategy`
2. `measure-mid-red`
3. `measure-jr-green`
4. `measure-review-a-correctness`
5. `measure-review-b-security`
6. `measure-review-c-ux-api`
7. `measure-adversarial-testing`
8. `measure-ux-browser-review` when applicable
9. `measure-phase-acceptance`
10. `measure-orchestrator-audit` (anytime; recommended weekly; the weekly run includes the doc drift detector)
11. `measure-final-acceptance`
12. `measure-closeout`

Spec review gate: run `measure-spec-review` once per track, before the first `measure-strategy`. Skip the role in lane light, when the plan already has an `[x]` task, or when `measure/runs/<track>/` already holds a passing `spec-review-*.json`. On a fail, the role returns `retry_recommendation: escalate_human`. The user or a build session then revises and commits `spec.md` or `plan.md`, and the orchestrator runs the role one more time. A re-run happens only after a committed revision of `spec.md` or `plan.md`. After a second fail, the user accepts the remaining findings as risks or stops the run. On a pass, list the Major findings in the next update to the user and continue.

The `measure-orchestrator-audit` role is the only one that audits the *framework* itself
(test scripts, plan truthfulness). Other audit roles audit the
*implementation* of a specific track.

## Delegation

Start each role with the subagent tool of the harness. Set the subagent type to the matching
Measure role (e.g. `measure-jr-green`, `measure-mid-red`, `measure-review-a-correctness`,
`measure-orchestrator-audit`). Pass these values in the role prompt:

- repo root (absolute path)
- track id
- phase heading (or "track setup" / "track review" where appropriate)
- baseline SHA (`git rev-parse HEAD` at role start)
- result JSON path for audit roles (where the audit JSON must be written)
- log path for the role's `MEASURE_AGENT_RESULT` block (the file that `role-gate --log-file` reads)
- relevant gate commands from the environment (`RED_TEST_COMMAND`, `GREEN_TEST_COMMAND`,
  `PROJECT_LINT`, `PROJECT_CHECKS`, `PROJECT_TESTS`, `PROJECT_DEV_URL`)

Put result and log paths inside the role's write scope. Audit roles may edit only
`measure/runs/**`, so use `measure/runs/<track>/<role>-<short-head>.json` and `.log`.
The role writes both files; the orchestrator never writes them. Tell each audit role to
write its artifact first, with a provisional verdict, and to refine it after.

Review and audit roles are report-only for implementation defects. The orchestrator
routes findings to `measure-jr-green` with exact evidence and a bounded brief. The
Green role updates `measure/lessons-learned.md` only for durable, reusable knowledge.
Preserve unrelated user work and do not revert changes made by other agents.

Give each routed finding an id and a scope in the form of `Finding Dispositions` in
`references/contracts.md`. Send each CONTEST item to the next run of the role that raised
it, with its evidence. Send each ESCALATE item and each kept CONTEST item to the user.
Apply the no FIX item rule: a round with no FIX item makes no Green commit, and the
orchestrator does not run the `jr-green` role gate for that round.

Write no test count or check count in `spec.md`, `plan.md`, or `CHANGELOG.md`; cite the
log file that holds it. A pinned count drifts and starts a record-fix round.

For a finding about an input class (shell forms, option forms, character classes), the
brief carries a table of the class from its reference before Red starts; the fix covers
the table, not only the one form the reviewer reported.

Split a large Green task (more than about 8 files, or one app) by folder before
the route pick, one commit for each part.

## Model Selection

Pass a model on every role spawn. Role files do not pin a model. The host's orchestrator
agent file keeps the role-to-model table, because plans and quotas differ per host.

- Red and Green use different model families.
- Within one phase, later Green runs keep the family of the first Green run that passed
  its gate. Pick another family only after that family fails a run or has no route.
- The spec reviewer uses a family other than the family that wrote spec.md and plan.md.
  Read the `Author model:` line of `measure/tracks/<track>/spec-review.md`. When that line
  is absent or `unknown`, use a family other than the family of the host build agent, and
  record the assumption as a deviation.
- An auditor uses a family other than the family whose work it audits.
- Review A and Review B use different families. A family with no surviving or deleted
  product line is not an author, in every role.
- Acceptance (phase and final) never uses a family that wrote product code in the
  change (Green, Green-owned coder). A family that wrote only tests (Red) is not an
  author and may accept (Daniel, 2026-12-03). Final acceptance uses a family other
  than Review A and phase acceptance.
- Compute the families to exclude with the script, not by hand. Run
  `python3 ~/.agents/skills/measure-orchestrator/scripts/measure_exclusions.py --repo . --track TRACK --phase "Phase N" --for ROLE`.
  It prints `EXCLUDE: --not-family a ...` for the families whose product code is still
  there at HEAD, plus Review A (review-b) or Review A and phase acceptance (final acceptance).
  In lane light and lane standard a family under 10 % of the lines may accept; lane full
  excludes any share above 0.
  Add nothing else. A failed route is not a reason to exclude its family: with
  `ra-quota`, use `--exclude-route <route>` to skip that one route only. An `UNKNOWN`
  line names a commit with no known author run; resolve it from the ledger, do not guess.
  For a Red and Green pair, run one Green dry run first with `ra-quota pick green --json --dry-run`. A dry run is a plan, not a pick. Then pick Red with `--not-family <the dry-run route>` as well as the EXCLUDE line.
- Put planning, review, and acceptance roles on the strongest models. Put Green and
  mechanical roles on high-quota models.
- When the host reports plan quota, check it before a role on a capped plan.
- Before the first real use of a new model, spawn it once with a one-line task.
- Use metered models only with explicit user approval.
- Record each substitution as a deviation in the handoff and the final report.

## Inter-Phase Checks

Run the checker after each role. Treat failures as feedback.

```bash
python3 ~/.agents/skills/measure-orchestrator/scripts/measure_interphase_checks.py role-gate --repo . --role spec-review --track TRACK --phase "track setup" --baseline BASE_SHA --result-file RESULT.json --log-file LOG
python3 ~/.agents/skills/measure-orchestrator/scripts/measure_interphase_checks.py role-gate --repo . --role mid-red --track TRACK --phase "Phase 2: Test" --baseline BASE_SHA --log-file LOG
python3 ~/.agents/skills/measure-orchestrator/scripts/measure_interphase_checks.py role-gate --repo . --role phase-acceptance --track TRACK --phase "Phase 2: Test" --baseline BASE_SHA --result-file RESULT.json --log-file LOG
python3 ~/.agents/skills/measure-orchestrator/scripts/measure_interphase_checks.py closeout --repo . --track TRACK
```

The checker fails when a required gate is unset. Set:

- `RED_TEST_COMMAND` for Mid.
- `GREEN_TEST_COMMAND` for Jr.
- `PROJECT_LINT`, `PROJECT_CHECKS`, and `PROJECT_TESTS` for final acceptance of a code card. An art, text, or document card runs none of them: the changed files decide (`card-type --track TRACK`).
- `PROJECT_DEV_URL` when UX browser review is applicable.
- `UX_REQUIRED=auto|always|never`.

Run each gate test command through a heavy-run wrapper when one is set. The wrapper resolves as `--runner <path>`, then `MEASURE_HEAVY_RUN`, then `heavy-run.sh` on PATH. With no wrapper, the command runs directly, with one note. The wrapper takes the gate shell string with `-c` and returns the command exit code.

`PROJECT_TESTS` reuses a pass of the same command and runner when only `measure/` records changed since, the tree is clean outside them, and git hides no file there. A record is a file in `runs/`, `tracks/`, or `archive/`, or a document. Outside a role gate, use `measure_interphase_checks.py project-tests --repo .`.

Leave test files out with `--exclude <file>`, once per file. The gate cuts the file out of a command that names it, and never expands a glob or a folder. It fails when a remaining word would still pick up the file, when no test file name is left, when the command does not name the file, or when the command has shell syntax (`&&`, `;`, a pipe, a redirection, a variable, a comment).

## Prerequisite Check

Run the prerequisite check before you dispatch a gate that has prerequisite results, and to accept a phase that needs no phase acceptance. A binding failure is a record fault, not a product defect. Never spend a model run to find it.

```bash
python3 ~/.agents/skills/measure-orchestrator/scripts/measure_prereq.py --repo . --track TRACK --phase "Phase 2" --for phase-acceptance --json-out measure/runs/TRACK/prereq-SHORTHEAD.json
```

- At phase and final acceptance the script runs the set project gates at HEAD. Export
  `PROJECT_LINT`, `PROJECT_CHECKS`, and `PROJECT_TESTS` in the same shell call;
  `measure/gates.json` supplies a gate that you do not export.
- `--for` takes `review-b`, `review-c`, `adversarial`, `phase-acceptance` (default), or `final-acceptance` (omit `--phase`).
- The script reads `measure/runs/<track>/*.json`. Each role of the lane needs a result for the phase that binds to HEAD, with `status` `pass` and no blocking finding or violation.
- A pass stays valid (binding `standing`) while later commits change no file that it read and add no other change of the card, except a fix of a failed result. Review B does not stand when the fix changes a sensitive path; pass `--sensitive-fix` when the paths do not show it. Test files count, but not a new one in lane full. `measure/` records never break a binding. `--strict-binding` turns `standing` off and counts records outside `measure/runs/`.
- In lane full, `test-strategy.md` can mark a review as not applicable to a phase. It cannot remove Review A, or Review B on sensitive or route files. `--require <role>` adds a role.
- `final-acceptance` checks each phase in the lane of its own files: its phase acceptance, or its reviews. It never passes with no check. Track base: `--track-base`, else the first heading's `phase_base_sha`, else the oldest of baselines, card commits, and mentions; mentions alone FAIL. Track paths follow `track-scope` rules, unless `MEASURE_TRACK_SCOPE` names a tool.
- `--exclude <file>` (repeatable) leaves a test file out of the project gates, with the rules of a role gate. A failing gate prints its last 30 lines.
- Flake: `--flake-test NAME --flake-command CMD`. A failure line must hold the whole NAME, CMD must pass twice, and the gate must then exit 0. Commit or add the `measure/tech-debt.md` row. Role gates take no flake flags.
- The last line is `PREREQ PASS` or `PREREQ FAIL: <item>. Fix: <fix>`. The exit code is 0, 1, or 2 (usage or repository error).
- After the repair of a gate-only acceptance failure, add `--close-on-green` and no `--exclude`.
- When that line says `no phase acceptance` or `no final acceptance`, do not dispatch that role.

On `PREREQ FAIL`, the orchestrator repairs the record and runs the script again:

- A missing result file: run only the missing gate.
- A result bound to an older head with a product diff: run only the gates that `PREREQ FAIL` names, on the new HEAD.
- A result without `audited_head_sha`, or a wrong path or name: ask the role that wrote it to correct its own artifact. Do not edit a result file by hand.
- A `fail` verdict on HEAD: route the findings to Green, as in Delegation, or carry them after the Round limit.

Dispatch Phase acceptance (step 9) and Final acceptance (step 11) only after
`PREREQ PASS`.
The adversarial pass starts with the reviews and needs
no prerequisite result. Run the script before Review B and Review C on a new
HEAD, and put `head`, `phase_base_sha`, and `role_base_sha` from its JSON in the
role prompt. Put the script output (the JSON and the last line) in the
acceptance prompt. The acceptance role does not check binding by hand.

## Contracts

Read `references/contracts.md` before writing or reviewing role prompts. It defines the
required `MEASURE_AGENT_RESULT` block and audit JSON shape.
Apply the Round limit in `references/contracts.md`. It counts for the phase.

## Closeout Standard

A card or a duel closes only after the worktrees, the merged or replaced
branches, and the scratch files that you or your roles made are gone. Write the
last commit sha of an unmerged branch on the card before you delete the branch.
Ask no approval for this cleanup. Remove worktrees with
`~/Desktop/advantage-pr/scripts/jobs/cleanup worktrees --repo <repo>` (dry run first),
then add `--go`. The deletion of content, data, production records, files of Daniel,
or things of another project stays a gate of Daniel.

Do not archive a track just because a markdown artifact says it passed. Closeout must verify:

- no non-deferred plan tasks remain (no `[~]`, no `[ ]` — only `[x]` or `[b]` with
  `deferred:<owner>`)
- completed tasks include commit SHA evidence
- each deferred task of the closeout phase cites its done SHA on the line
- the generator freshness check passes when the repo holds a
  `measure/generated` folder (`GENERATED_CHECK_COMMAND` in `measure/gates.json`;
  Forge runs `node measure/tools/generate.mjs --check`)
- final acceptance audit passed — the closeout check requires a passing
  `measure/runs/<track>/final-acceptance-*.json`. A card that the script puts in
  lane light prints `INFO: light lane, no final acceptance`: code then needs green
  project checks and a passing Review A, and no code needs neither
- `measure/tracks/<track>` was moved to `measure/archive/<track>`
- `measure/tracks.md` no longer lists the track in the active section
- `metadata.json` has `status: "done"` and a completion date
- the archived track's `measure/tracks.md` entry exists, carries a description, and
  that description equals the collapsed `metadata.json` description (the check
  reports `missing registry entry for <track>`, `registry entry has no description
  for <track>`, or `registry description differs from metadata for <track>`)
- `automation-supervisor-closeout-manifest.json` exists
- no anti-pattern anti-A5 (false-claim text) or anti-A6 (registry overstatement) is
  present in `plan.md` or `measure/tracks.md`

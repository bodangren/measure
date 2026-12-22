# Measure Orchestrator Contracts

## Agent Result Block

Every role must end with this block:

```text
MEASURE_AGENT_RESULT
role: <role>
status: complete|blocked|partial
track: <track id>
phase: <phase heading or track setup/review>
commits: <short shas or none>
tests_run: <commands and pass/fail result>
files_changed: <brief list>
plan_updates: <brief summary>
known_failures: <none or exact remaining failures>
handoff: <what the next role or orchestrator should know>
END_MEASURE_AGENT_RESULT
```

Use `blocked` for product judgment, unresolved unrelated dirty work, missing credentials, missing required runtime, or repeated gate failures. Use `partial` only when useful work was committed but the role did not satisfy its gate.

The block opens with the whole line `MEASURE_AGENT_RESULT`. It holds one `field: value` line for each field above, in the same order. It closes with the whole line `END_MEASURE_AGENT_RESULT`. A log with a start line but no end line fails the role gate with `missing END_MEASURE_AGENT_RESULT line`.

## Audit Result JSON

Audit roles write JSON at the result path supplied by the orchestrator:

```json
{
  "schema_version": 1,
  "status": "pass|fail|inconclusive",
  "summary": "concise evidence-based conclusion",
  "blocking_findings": [],
  "nonblocking_findings": [],
  "evidence": [],
  "commands": [],
  "changed_files": [],
  "test_strategy_violations": [],
  "live_contract_violations": [],
  "prod_wiring_violations": [],
  "route_parity_violations": [],
  "retry_recommendation": "none|retry_tests|retry_implementation|retry_audit|escalate_human|create_remediation_track|infrastructure_retry",
  "confidence": "low|medium|high"
}
```

Only write `status: "pass"` when `blocking_findings` and all `*_violations` arrays are empty. Use `inconclusive` for infrastructure/tooling failures that should not count as acceptance.

Results with the legacy `findings` list stay readable. An entry with `[Blocker]` maps to `blocking_findings`. An entry with `[Major]` or `[Nit]` maps to `nonblocking_findings`. The checker prints a warning that names the new keys. An entry without one of these tags cannot map, and the checker rejects it.

UX audits add:

```json
{
  "ux_applicability": "applicable|not_applicable",
  "webbridge_status": "healthy|unhealthy|not_run",
  "webbridge_evidence": {
    "screenshots": [],
    "accessibility_snapshots": [],
    "interactions": []
  }
}
```

## Spec Review JSON

Spec review audits add this object to the audit schema above. Both fields must be non-empty strings:

```json
{
  "paraphrase": {
    "proposes": "What this track proposes, in 2 to 5 sentences.",
    "current_system": "How the current system works, per this spec, in 2 to 5 sentences."
  }
}
```

Write each finding in one line: `F<n> [Blocker|Major|Nit] <scope>: <description> Rationale: <rationale>`.

- Put each Blocker finding in `blocking_findings`. Put each Major finding and each Nit finding in `nonblocking_findings`.
- A finding is a Blocker when it breaks one of these: an acceptance criterion, a function as its user meets it, data, security, a public fact, or the proof that the tests ran on this HEAD. Name which one.
- A spec line that is not met and breaks none of these is nonblocking. Report it with its file and line. It goes to a follow-up card and does not hold the track (PM, 2026-12-22: one unused metadata field held a track for two hours).
- Write `status: "pass"` only when `blocking_findings` is empty.
- Write `status: "fail"` only with `retry_recommendation: "escalate_human"`.
- Use `retry_recommendation: "none"` on pass and `"infrastructure_retry"` on inconclusive.

The `role-gate --role spec-review` check also requires `--baseline`. The baseline must resolve to a commit, and every committed file in `<baseline>..HEAD` must start with `measure/runs/`. When the range has a commit of another track, the check reads only the files of the commits of the track (see **Track scope** below).

## Finding Dispositions

The orchestrator routes an audit finding to the role that owns the fix. Each routed finding has one id, and the form is:

`F<n> [Blocker|Major|Nit] <scope>: <text>`

Routed findings keep other ID forms too. The forms are a single letter with digits, a compound form with dashes, or a slug. Examples are `M1`, `F-G4`, `ADV-2`, `A-P3-3`, and `storytime-nest`. The `dispositions:` line accepts each form.

- The id is unique in the phase. A spec review finding keeps its own id, severity, and scope.
- A blocking finding of another audit role becomes `[Blocker]`. A nonblocking finding becomes `[Nit]`. The scope is the role name: `review-a`, `review-b`, `review-c`, `adversarial-testing`, `ux-browser-review`, or `phase-acceptance`.
- The owner of a code finding or a test finding is Green. The owner of a `spec.md` finding or a `plan.md` finding is the user or a build session.

The owner gives each routed finding one of four dispositions:

- **FIX**: the owner changes the code, the test, or the document. Green commits the change.
- **CONTEST**: the owner cites evidence that the reviewer can read. The evidence is a file path and a symbol, a test, or a decision that `spec.md`, `plan.md`, `tech-stack.md`, or `test-strategy.md` records.
- **ESCALATE**: the evidence is outside the files that the reviewer can read, for example a team rule or a call. The user decides.
- **DECLINE**: the owner declines a Nit finding. DECLINE is not valid for a Blocker finding or a Major finding.

`skills/measure/references/review.md` uses the scale Critical, High, Medium, Low; there DECLINE applies only to Low, the lowest level, as Nit is the lowest level here.

"Intentional" or "by design" without a cited record is not evidence.

The owner does not change a severity. A dispute of a Blocker finding is therefore a CONTEST. A finding whose description starts with `Comprehension gap:` takes FIX or ESCALATE only.

Put the optional `dispositions:` line inside the result block, before `END_MEASURE_AGENT_RESULT`:

```
dispositions: F1=FIX; F2=CONTEST(<evidence>); F3=ESCALATE(<reason>); F4=DECLINE
```

Write `dispositions: none` when the role gets routed findings and marks none of them. The line is optional in general and required when the brief of the role held routed findings. The Agent Result Block template does not change.

- `FIX` and `DECLINE` take no text. `CONTEST(<evidence>)` and `ESCALATE(<reason>)` need non-empty text without `;`.
- The `CONTEST`/`ESCALATE` text must not contain a control character (C0 except tab, DEL), a C1 control, a line or paragraph separator (U+2028/U+2029), a bidi control, or a zero-width character; such a line fails the `role-gate` check with `invalid dispositions line: control or zero-width character`.
- Items are separated by `;`. An empty value, an empty item, a repeated id, or a word in lowercase fails the `role-gate` check with `invalid dispositions line`.
- The check reads only the last result block of the log. The block ends at the last `END_MEASURE_AGENT_RESULT` line that has a `MEASURE_AGENT_RESULT` line above it.
- The block starts at the first `MEASURE_AGENT_RESULT` line after the last `END_MEASURE_AGENT_RESULT` line that comes before the last start line of the block, or at the first start line of the log when no such end line exists.
- The check reads every `dispositions:` line in that range, so a second start line inside the block cannot hide a line above it. A log with no end line gives no feedback.
- The block holds one dispositions line. A second dispositions line fails the check with `invalid dispositions line: more than one dispositions line`.
- A `dispositions:` line after the block end does not count.

**Worked example.** The orchestrator routes three findings to Green, `F1`, `F2`, and `F3`. Green fixes `F1` and contests `F2` and `F3` with a test as the evidence:

```markdown
MEASURE_AGENT_RESULT
role: jr-green
status: complete
...
dispositions: F1=FIX; F2=CONTEST(tests/test_empty.py::test_empty covers the empty case); F3=CONTEST(tests/test_retry.py::test_retry covers the retry case)
END_MEASURE_AGENT_RESULT
```

The re-review reads the evidence and withdraws `F2`. It keeps the routed item `F3` and reports:

```json
"evidence": ["F2 withdrawn: tests/test_empty.py::test_empty covers the empty case"],
"blocking_findings": ["F3 [Blocker] review-b: <text> | CONTEST kept: <reason>"],
"retry_recommendation": "escalate_human"
```

Only a role that failed re-reviews, on the new HEAD (Review B also under the exception in `SKILL.md` Role Order). The next run of the role that raised a finding receives each CONTEST item with its evidence.

- To withdraw an item, the reviewer omits the finding and adds the `evidence` entry `F<n> withdrawn: <what the reviewer checked>`.
- To keep an item, the reviewer writes the routed finding text plus ` | CONTEST kept: <reason>` in that run's result, in the same list that held the finding before (`blocking_findings` or `nonblocking_findings`), and sets `retry_recommendation: escalate_human`.
- The orchestrator sends each ESCALATE item and each kept CONTEST item to the user.

**No FIX item.** A round with no FIX item makes no Green commit. The orchestrator does not run the `jr-green` role gate for that round. It checks that the result block has a disposition for each routed id. Then it sends the CONTEST items to the re-review on the same HEAD. It handles each CONTEST item the same way as in a round with a new commit.

**Re-review scope.** A re-review reads the changed lines and the routed findings only. The changed lines are the diff from `fix_base_sha` (the head of its failed result) to HEAD. It reports two finding types as blocking: a kept routed finding, and a defect in the lines that the remediation changed. Each other new finding is nonblocking, so a re-review does not restart a chain for work outside the remediation.

**Round limit.** After two failed fix rounds for one component in one base track, no third patch starts for that component. One `measure-strategy` step (a ra-quota pick `strategy`) reads all findings and writes the state table or the design that closes the whole class. Then one Red, one Green, and one re-review by the roles that failed follow. After that round, a new finding goes to `measure/tech-debt.md`, unless the wrong-result exception below applies. The orchestrator decides; nothing goes to the user or the PM for this rule. A kept CONTEST item and an ESCALATE item still go to the user: they are disputes, not the round limit.

**Late-finding stop rule.** After round 2 of a phase, each new finding goes to `measure/tech-debt.md` instead of Green, unless the wrong-result exception below applies.

A round is all checks on one audited HEAD, the adversarial pass included. Reviews A, B, C, the adversarial pass, and the UX review that start together on the same HEAD form one round together. Each re-review after a remediation commit adds one round. A finding that a role raises in round 3 or later of a phase is a late finding.

Two worked counts fix the count. (a) Reviews A/B/C, the adversarial pass, and the UX review on HEAD1 form round 1 together. The re-review on HEAD2 is round 2, and the next re-review on HEAD3 is round 3, so its new findings are late. (b) Reviews A/B/C and the adversarial pass on HEAD1 form round 1. The re-review after the fix is round 2, and the next re-review is round 3, so its new findings are late.

A kept routed finding and a defect in the lines that the remediation changed keep the `**Re-review scope.**` treatment. They do not count as new findings.

A new finding that can hide a wrong result in the delivered work gets exactly one fix round. The finding meets this bar only when both tests hold. First, it names a file, value, or behavior that the phase delivers. The item must be a product file that the plan lists for the phase. Test tooling, gate scripts, fixtures, logs, and records do not meet this test.

Second, it states the wrong output that a user or a downstream consumer sees or receives. Send each other finding to `measure/tech-debt.md`. When the orchestrator cannot decide, it takes the careful call of one fix round and records "unsure" in the reason. Green fixes the finding once. Each further finding from that fix round goes to `measure/tech-debt.md`. No second fix round follows from this rule.

The two rules fit without contradiction. The Round limit bounds fix rounds that already started. It counts them per base track. The stop rule stops new fix rounds from starting late in a phase. The Round limit wins.

When the one fix round would be the third patch of one component, do not start it. Route the finding to the redesign step of the Round limit instead. The stop rule never grants a round beyond the Round limit. A one-fix-round finding under the wrong-result exception counts toward the Round limit count.

Record each call in the track `plan.md` under the current phase heading, one line per finding, in this exact form:

- Late finding <id>: <tech-debt|one-fix-round> (<reason>)

The reason states why the finding did or did not meet the wrong-result exception.

The worked example fixes two cases. A fourth-round finding on the phase's own gate script goes to `measure/tech-debt.md`. A finding that the delivered dashboard number is wrong gets one fix round.

## Gap-Closing Red

A Red round that only closes test gaps carries tests that already pass. The role declares the round in its result block with these lines:

```
red_kind: gap_closing
gaps: <each gap the round closes>
breakage_proof: <for each new test, the mutation or neutralized-code run that proves the test fails when the covered code is broken>
```

The `gaps:` value names each covered gap, for example an adversarial finding id. The `breakage_proof:` value records the command and the result of each breakage run. The mid-red gate then expects `RED_TEST_COMMAND` to pass. A round without `red_kind: gap_closing` keeps the rule that the new tests must fail first. An unknown `red_kind` value fails the gate.

## Marker Matching and Baseline

- **Marker lines.** The `MEASURE_AGENT_RESULT` and `END_MEASURE_AGENT_RESULT` lines are recognized only as whole lines after stripping the surrounding whitespace. A marker word inside another word or sentence does not count: a log whose only marker-like text is inside another word has no result block, and the role gate reports the missing block.
- **The value.** The dispositions value is read exactly as written after the `dispositions:` prefix, with one trailing CR of a CRLF log ignored; the `;`-separated items are then stripped before matching. The control/format rejection above applies to the raw value.
- **Scope.** An audit finding's scope is the role name: `review-a`, `review-b`, `review-c`, `adversarial-testing`, `ux-browser-review`, or `phase-acceptance`. A spec-review finding's scope names the section of `spec.md` or `plan.md` that the finding concerns, and a re-review keeps the id of each earlier finding. Severities are `Blocker`, `Major`, and `Nit`; a blocking finding is a Blocker and a nonblocking finding is a Nit in the routed form.
- **Baseline.** The `spec-review` gate resolves `--baseline` to a commit (`rev-parse --verify <sha>^{commit}`) and rejects an unresolvable value; the baseline need not be an ancestor of HEAD. Mid Red and Jr Green compare the baseline string with HEAD instead of resolving it. A gate's committed-file set is the tree diff between the baseline and HEAD unioned with every path any commit in `baseline..HEAD` touched, including a path one commit added and a later commit removed; a role that reads the working tree (for example the UX review) also unions the unstaged and staged diffs. The exception is the track scope below.
- **HEAD advance.** Mid Red and Jr Green fail when HEAD still equals the baseline: the role must commit its change before its gate can pass. In the track scope, Mid Red and Jr Green fail instead when `baseline..HEAD` has no commit of the track.
- **Track scope.** The Mid Red gate, the Jr Green HEAD check, the `spec-review` gate, the `ux-browser-review` gate, and `ux-paths --track <id>` sort each commit of `baseline..HEAD` with one rule. A commit names its track with the subject tag `(track_id: <id>)` or with a body line whose whole text is `track_id: <id>`; `<id>` matches `[A-Za-z0-9][A-Za-z0-9_.-]*`, with exactly one space after the colon. A commit belongs to another track when it has one or more ids, no id is `--track`, and each id names a folder in `measure/tracks/` or `measure/archive/`. Every other commit belongs to the track, including a commit with no id or with an unknown id. When the range has a commit of another track, a check reads only the paths of the commits of the track. Each commit gives the paths of `git diff-tree -r --root --cc --no-renames`, so a merge gives only the paths that it changes itself. The UX checks also read the unstaged and staged diffs, because these diffs have no track id. When `diff-tree` fails for a commit, the check fails with `<name> could not list the files of commit <sha>`. When `git log` cannot list the range, the check keeps the full committed-file set, and the Jr Green gate keeps its HEAD check. The `spec-review` gate runs its tree diff of `baseline..HEAD` first in each mode, so a tree-diff failure keeps the message `spec-review could not list committed files: <line>`. A range with no commit of the track passes the `spec-review` scope rule. Each scoped check prints `INFO: <name> skipped <n> commits of other tracks` and one `INFO: - <sha> <ids>` line for each skipped commit, the newest first. `<name>` is `mid-red`, `jr-green`, `spec-review`, `ux-browser-review`, or `ux-paths`. `ux-paths` prints these lines to stderr, so stdout keeps one path on each line. A range with no commit of another track keeps the full committed-file set, the HEAD check, and the old output. The commit message is the claim of the role, so the reviews compare each skipped commit with the other track.
- **Role result identity.** An audit result JSON carries `role` (the canonical role name), `track`, `phase`, `baseline_sha`, and `audited_head_sha`; the role gate rejects a payload whose `role` does not resolve to the requested role, and the two SHA fields bind the result to the exact diff it judged.
- **Model selection.** Role files do not pin a model: the orchestrator selects it per spawn and records the reviewer's model id, or `unknown` when the harness does not report it.
- **Commit detection.** The strict commit guard detects a commit through the documented git global options between `git` and `commit`, so `git --no-pager commit …`, `git -p commit …`, `git --bare commit …`, `git --literal-pathspecs commit …`, `git --git-dir=<dir> commit …`, `git -C <dir> commit …`, and `git -c <name=value> commit …` cannot skip the message-format and no-task rules. A form outside that documented table keeps the detector's old behavior.

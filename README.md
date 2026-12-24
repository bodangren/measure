# Measure

**Measure twice, code once.**

Measure keeps AI coding agents on plan. Every change starts as a written spec, becomes a task in a phased plan, and ends as a tested commit that you can trace and revert.

Research papers: [research/README.md](research/README.md).

Measure is a set of agent skills, agent roles, and a Claude Code mod. It stores your project context in a `measure/` folder inside your repository, so each new agent session starts with the same knowledge as the last one.

> Measure is a community fork of [Google's Conductor](https://github.com/gemini-cli-extensions/conductor), extended with project memory, multi-agent orchestration, and live guard rails in Claude Code.

---

## Videos

[![Measure Framework Orchestrator](https://img.youtube.com/vi/4QeRkIH2gSs/hqdefault.jpg)](https://www.youtube.com/watch?v=4QeRkIH2gSs)
[![Measure Framework Explainer](https://img.youtube.com/vi/AP6-63xSUXM/hqdefault.jpg)](https://www.youtube.com/watch?v=AP6-63xSUXM)

---

## Why use Measure?

- **Context that survives sessions.** Your product definition, tech stack, workflow, and style guides live in `measure/`, next to your code. Agents read them before they plan or write anything.
- **Plans that agents follow.** Each unit of work is a *track* with a `spec.md` and a phased `plan.md`. Agents work task by task: a failing test first, then the code, then one commit with a git note.
- **Checkpoints with a human in the loop.** At the end of each phase, the agent stops, gives you a verification plan, and waits for your "yes".
- **Memory across tracks.** `lessons-learned.md` and `tech-debt.md` carry gotchas and shortcuts into the next track. Both stay under 50 lines, so they stay useful.
- **Rollback by meaning.** Revert a whole track, a phase, or one task, not a list of commit hashes.
- **Guard rails you can see.** In Claude Code, the measure-guard mod shows the plan position above the prompt and stops edits that no task covers.

---

## Status

As of 2026-11-18, the latest archived track is Sub-box SHA rule (the closeout check requires a SHA on top-level task lines only, and an indented sub-box is covered by its nearest parent's SHA). Measure works with any agent harness that loads skills. Guard rails exist for three harnesses: the measure-guard mod for Claude Code, the measure-guard plugin for OpenCode 2, and the measure-guard plugin for the DeepSeek Harness, which also gets a one-command development environment in [`docs/dsh.md`](docs/dsh.md). The DSH adapter now enforces the strict-mode Red-before-Green and commit ceremony, counts only real sessions as writers, binds the DSH goal to the active track, and offers the setup answer in the band; the shared parser also reads the numbered, same-line-link registry shape used by Mediarr. The live check proves the running Host executes the installed plugin bytes (a load-time digest plus `bin/measure-dsh reload`), the guard verifies real commits and git notes and a closed track's metadata, shell/apply_patch write paths and the commit file set are checked, the mode is effective per repository (`/measure-mode`) with `/measure-verify` for the ceremony on demand, and the status band stays on one compact line with the full text in its hover title. The next release collects the Unreleased entries in [CHANGELOG.md](CHANGELOG.md).
As of 2026-11-19, the latest archived track is Measure board (the measure-status extension shows a read-only Kanban board of the Measure tracks of eight Reading Advantage repos). Measure works with any agent harness that loads skills. Guard rails exist for three harnesses: the measure-guard mod for Claude Code, the measure-guard plugin for OpenCode 2, and the measure-guard plugin for the DeepSeek Harness, which also gets a one-command development environment in [`docs/dsh.md`](docs/dsh.md). The DSH adapter now enforces the strict-mode Red-before-Green and commit ceremony, counts only real sessions as writers, binds the DSH goal to the active track, and offers the setup answer in the band; the shared parser also reads the numbered, same-line-link registry shape used by Mediarr. The live check proves the running Host executes the installed plugin bytes (a load-time digest plus `bin/measure-dsh reload`), the guard verifies real commits and git notes and a closed track's metadata, shell/apply_patch write paths and the commit file set are checked, the mode is effective per repository (`/measure-mode`) with `/measure-verify` for the ceremony on demand, and the status band stays on one compact line with the full text in its hover title. The next release collects the Unreleased entries in [CHANGELOG.md](CHANGELOG.md).

---

## How it works

```mermaid
flowchart LR
    S["Setup<br/>product, tech stack,<br/>workflow, style guides"] --> N["New track<br/>spec.md + plan.md"]
    N --> I["Implement<br/>Red test → Green code →<br/>commit + git note"]
    I --> C{"Phase done?"}
    C -- "no" --> I
    C -- "yes" --> V["Checkpoint<br/>you verify the phase"]
    V --> R["Review<br/>against spec and guides"]
    R --> A["Archive<br/>track closed"]
    A -. "lessons-learned.md<br/>tech-debt.md" .-> N
```

1. **Setup** defines the project once.
2. **New track** turns a request into a spec and a plan, with acceptance criteria and tasks.
3. **Implement** runs the plan. Each task is one Red–Green cycle and one commit.
4. **Review** checks the result against the spec, the style guides, and the lessons from earlier tracks.
5. **Archive** closes the track. The retrospective feeds the project memory for the next track.

---

## Quick start

### 1. Install the skills

```bash
git clone https://github.com/bodangren/measure.git
cd measure
./bin/install-measure-skill
```

The installer copies the skills and the agent roles from the `main` branch into `~/.claude/skills`, `~/.agents/skills`, and `~/.agents/agents`, and the OpenCode plugin, commands, and agents into `~/.config/opencode/`. It skips a location whose parent folder does not exist.

For the DeepSeek Harness, run `./bin/measure-dsh install` after step 1: it copies the guard plugin into the DSH profile, writes one managed profile row, and verifies the result. See [`docs/dsh.md`](docs/dsh.md).

If you already have an older copy of Measure in those folders, run `./bin/install-measure-skill --check` first. Then run `./bin/install-measure-skill --adopt` once to replace the old files.

### 2. Keep it current (optional)

```bash
./bin/install-measure-skill --cron install
```

This adds one hourly cron job, which installs from `origin/main` when your clone has that ref. If your clone has no `origin/main`, the job installs from the local `main`. The job does not fetch, so a push from another clone installs after you fetch.

Your other cron jobs stay as they are. A checked-out feature branch never reaches your agents, because the installer reads a git ref, not the working tree. If you added the job before, run the command again to update its ref.

### 3. Set up your project

In your project, ask your agent:

```
/measure setup
```

Measure interviews you about the product, the tech stack, and your workflow, then writes the `measure/` folder. It can also show 3 design directions from [getdesign.md](https://getdesign.md) as a tabbed HTML preview.

### 4. Run your first track

```
/measure new-track "Add OAuth login with Google and GitHub"
/measure implement
/measure review
```

Review the spec and the plan before you run `implement`. You can also use plain words: "measure status", "create a track for …", "revert the last phase".

### 5. Add the guard rails (optional)

Claude Code:

```bash
claude --plugin-dir /path/to/measure/mods/measure-guard
```

OpenCode 2: the installer of step 1 puts the plugin into `~/.config/opencode/plugins/opencode-measure-guard` when `~/.config/opencode/plugins` exists. See [OpenCode plugin](#opencode-plugin-guard-rails-in-opencode-2).

---

## Commands

| Command | Use it when | Result |
| --- | --- | --- |
| `setup` | You start a project, or a project has no `measure/` folder. | `measure/` with product, guidelines, tech stack, workflow, style guides, and an index. |
| `new-track` | You have a feature, a bug, or a chore. | `measure/tracks/<id>/` with `spec.md`, `plan.md`, `spec-review.md`, and `metadata.json`. |
| `new-track` (track set) | You have a program of related work, for example one track per module. | Several tracks from one questioning phase, an overview in `measure/sets/<id>.md`, and one commit. |
| `implement` | A plan is approved. | Tasks done in order, one commit and git note each, phase checkpoints. |
| `review` | A phase or a track is done. | Findings against the spec, the guidelines, and the known gotchas. |
| `status` | You want to see where things stand. | Track and task progress, project health, velocity, and estimate accuracy. |
| `revert` | Work must be undone. | The commits of one track, phase, or task, reverted as a unit. |
| `doctor` | You want a structure check. | Architecture lint results and generated-doc freshness. |

---

## measure-guard: guard rails in Claude Code

`mods/measure-guard/` is a Claude Code mod that makes the plan visible and stops work that the plan does not cover.

- **Plan band:** above the prompt, a band shows `Measure · <track> · Phase 2/4 · Task 3/7 [~] <task>` and the number of blocked tasks.
- **Agent context:** the agent gets a note with the active track and task at each change. The system prompt stays fixed, so the prompt cache stays warm.
- **Edit guard:** an edit outside `measure/` is stopped until a task is marked `[~]`.
- **Closeout guard:** a track cannot close while its plan has open tasks.
- **End-of-turn check:** finds done tasks with no commit SHA, and changed files that no task covers.
- **Strict mode:** adds a TDD guard (a failing test before source edits) and a commit guard (message format, task ownership).

| Mode | What it does |
| --- | --- |
| `advise` | Shows the band and the agent context. Stops nothing. |
| `guard` (default) | Adds the edit guard, the closeout guard, and the end-of-turn check. |
| `strict` | Adds the TDD guard and the commit guard. The turn stays open until the plan is correct. |

Commands: `/measure-status` opens or closes a status pane. `/measure-off` and `/measure-on` turn the guards off and on for the session; add `repo` to keep the choice for the repository.

To load the mod in every session, set `CLAUDE_CODE_PLUGIN_DIRS` to the mod folder in the `env` block of `~/.claude/settings.json`. Details: [`mods/measure-guard/README.md`](mods/measure-guard/README.md).

---

## OpenCode plugin: guard rails in OpenCode 2

`plugins/opencode-measure-guard/` is the OpenCode 2 counterpart of the mod. It decides with the same code (byte copies of the mod's pure modules, checked by a parity script) and adds what OpenCode offers:

- **Rule and task notes:** the Measure rule goes into the system prompt of every agent except `measure-orchestrator`, which carries it in its own prompt. The active track and task ride on the user prompt when they change.
- **Guards:** the edit guard, the closeout guard, and in strict mode the TDD and commit guards, on the `edit`, `write`, `apply_patch`, and `shell` tools. A deny is the error text of the tool call.
- **End-of-turn check:** after each turn, a follow-up prompt (strict mode, at most 2 per turn) or a reminder that rides on the next prompt (guard mode) lists done tasks with no SHA and changed files that no task covers.
- **Commands:** `/measure-off`, `/measure-on`, `/measure-guard`, and the eight workflow commands `/measure-setup`, `/measure-new-track`, `/measure-implement`, `/measure-review`, `/measure-status`, `/measure-revert`, `/measure-doctor`, `/measure-orchestrate`.
- **Tool:** `measure_status` gives an agent the plan position as text.
- **Terminal band:** `Measure · <track> · Phase 2/4 · Task 3/7 [~] <task>` above the prompt, a Measure block in the sidebar, and `/measure-guard` as a dialog. The band is in the terminal only; the web and desktop clients get the commands and the tool.

| Mode | How to set it | What it does |
| --- | --- | --- |
| `advise` | `MEASURE_GUARD_MODE=advise`, or `"options": { "mode": "advise" }` on the plugin entry of `opencode.json` | Rule, notes, band, and the state file. Stops nothing. |
| `guard` (default) | | Adds the edit guard, the closeout guard, and the end-of-turn reminder. |
| `strict` | | Adds the TDD guard, the commit guard, and the follow-up prompts. OpenCode has no hook that holds a turn open, so the follow-up prompt replaces the mod's held turn. |

Install: `./bin/install-measure-skill` (step 1) when `~/.config/opencode/plugins` exists; the service loads the folder at once and logs `loading plugin`. Details: [`plugins/opencode-measure-guard/README.md`](plugins/opencode-measure-guard/README.md).

---

## DeepSeek Harness: the environment CLI

`plugins/dsh-measure-guard/` is the DSH counterpart of the two adapters above. It is the same decision core and a Host plugin plus a hand-written browser half, with no build step and no package manager.

- **Context and guards:** the fixed Measure rule section, task notes delivered through `agent/pre-step`, the second-writer warning and the setup offer; the edit, closeout, and end-of-turn checks with the usual modes.
- **Commands:** `/measure-status`, `/measure-off`, `/measure-on`, and the eight workflow commands `/measure-setup`, `/measure-new-track`, `/measure-new-track-set`, `/measure-implement`, `/measure-review`, `/measure-revert`, `/measure-doctor`, `/measure-orchestrate`.
- **Tool and client:** `measure_status`, a composer band, a Measure panel, and one JSON route.
- **Agent team:** the Measure roles run as DSH subagents; the role-to-model table and the prompt template are in [`skills/measure-orchestrator/references/dsh.md`](skills/measure-orchestrator/references/dsh.md).

Install and check with one command:

```bash
./bin/measure-dsh install
./bin/measure-dsh --check
```

The CLI copies the plugin into the resolved DSH profile (`--dsh-home`, `--profile`), writes one marker-managed row in the profile's `cordis.patch.yml`, and verifies the skill copies, the copy stamp, the module exports, and (with `--live`) the running route. `./bin/measure-dsh uninstall` removes the layer. Details, modes, troubleshooting: [`docs/dsh.md`](docs/dsh.md).

---

## What Measure adds to your project

```
measure/
├── index.md                # File index that agents use to find each document
├── product.md              # Product vision and features
├── product-guidelines.md   # Voice, tone, and design standards
├── tech-stack.md           # Technology choices and the reasons for them
├── workflow.md             # Task lifecycle, quality gates, commit rules
├── tracks.md               # Registry of all tracks
├── lessons-learned.md      # Project memory (50 lines or less)
├── tech-debt.md            # Known shortcuts (50 lines or less)
├── code_styleguides/       # Style guides for each language
├── anti-patterns.md        # Project anti-pattern catalog (orchestrator projects)
├── sets/                   # Track set overviews, one file per set (track sets only)
├── runs/<track>/           # Role result files, one set per track (orchestrator runs)
├── tracks/<track_id>/      # spec.md, spec-review.md, plan.md, metadata.json for each track
└── archive/                # Closed tracks
```

---

## Optional features

- **Sprint mode.** Write a feature spec as user stories with Gherkin acceptance criteria, T-shirt sizes, and priorities. `status` then reports velocity and estimate accuracy over the last 3 tracks.
- **Track sets.** Plan a program of related tracks in one pass: one questioning phase, one overview page with the shared decisions and the order, two review gates, and a dependency record that `implement` checks.
- **Graph-aware mode.** In TypeScript projects with a fresh [repo-graph](https://github.com/bodangren/repo-graph) database, planning and review use the call graph: the blast radius of each phase, and a check for callers that a signature change breaks.
- **Skill recommendations.** During setup and new-track, Measure suggests agent skills that match your dependencies.
- **Grill-me interviews.** Setup and new-track can ask hard follow-up questions until the spec has no open ambiguity.

---

## Multi-agent orchestration

For larger tracks, the `measure-orchestrator` skill runs a track as a sequence of focused roles. Each role has its own model, its own permissions, and a fixed result contract. Deterministic checks run between the phases.

| Role | Job |
| --- | --- |
| `measure-orchestrator` | Runs the sequence and routes the handoffs. |
| `measure-spec-review` | Reviews spec.md and plan.md before Red starts: a paraphrase, a zoom-out check, and a zero-decision check. |
| `measure-strategy` | Writes the test strategy before a phase starts. |
| `measure-mid-red` | Writes the failing tests (Red). |
| `measure-jr-green` | Writes the code that makes them pass (Green). |
| `measure-review-a-correctness` | Reviews correctness, architecture, and test quality. |
| `measure-review-b-security` | Reviews security, authorization, and data handling. |
| `measure-review-c-ux-api` | Reviews UX and API contracts end to end. |
| `measure-adversarial-testing` | Attacks the implementation with boundary and failure-path tests. |
| `measure-ux-browser-review` | Checks user-facing changes in a real browser. |
| `measure-phase-acceptance` | Accepts or rejects a phase against the spec, plan, tests, and commits. |
| `measure-final-acceptance` | Accepts the whole track before closeout. |
| `measure-closeout` | Archives the track and checks the closeout record. |
| `measure-orchestrator-audit` | Audits the framework itself for known anti-patterns, and each week for doc-to-code drift. |

Review and audit roles only report. The orchestrator sends each finding back to the Green role with its evidence, and then only a review that failed reads the fix. The security review also reads a fix to sign-in, access, student data, payments, or the database. Each routed finding gets one disposition: FIX, CONTEST with cited evidence, ESCALATE to the user, or DECLINE for a Nit finding.

Before Red starts, the spec review gate runs `measure-spec-review` once per track and writes `spec-review.md`. The `role-gate` command runs mechanical checks on each role result between phases. The anti-pattern catalog has 9 active entries, A2 to A7 and A9 to A11, and two retired entries, A1 and A8. Each week, the audit role runs a doc drift check that reports differences between the documents and the code as nonblocking `DRIFT:` findings.

---

## The installer in detail

`bin/install-measure-skill` reads the bundles and `bin/install-targets.tsv` from a git ref (default `main`) and copies them to each target:

| Bundle | Targets |
| --- | --- |
| `skills/measure` | `~/.claude/skills/measure`, `~/.agents/skills/measure` |
| `skills/measure-orchestrator` | `~/.agents/skills/measure-orchestrator` |
| `skills/build-graph` | `~/.claude/skills/build-graph`, `~/.agents/skills/build-graph` |
| `agents/measure-*.md` | `~/.agents/agents`, `~/.config/opencode/agents` |
| `agents/coder-orchestrator.md` | `~/.config/opencode/agents` only (the trial side b rule of the coder prompt) |
| `plugins/opencode-measure-guard` (without `tests/`) | `~/.config/opencode/plugins/opencode-measure-guard` |
| `plugins/opencode-measure-guard/commands/measure-*.md` | `~/.config/opencode/commands` |

- **Your edits are safe.** Each target gets a `.measure-install` stamp with the hash of each installed file. If you edit an installed file, the installer keeps your version, logs a warning, and exits with 2.
- **Hard links stay.** Files are written in place, so a file that another folder links to stays linked.
- **Removed files are cleaned up.** A file that `main` no longer has is removed, but only if the installer installed it.

| Option | Effect |
| --- | --- |
| `--check` | Report each difference. Write nothing. Exit 0 (none) or 1. |
| `--adopt` | Also replace files that no stamp covers, for example an old install. |
| `--ref <ref>` | Install from another branch or tag. |
| `--cron install` / `--cron remove` | Add or remove the hourly job. |

The log is `~/.local/state/measure/install.log`.

---

## Origin

Measure started as a fork of [Google's Conductor](https://github.com/gemini-cli-extensions/conductor), the spec-driven framework for Gemini CLI. It keeps Conductor's core idea, **Context → Spec & Plan → Implement**, and adds project memory, sprint and graph-aware modes, multi-agent orchestration, the measure-guard mod, and an installer that keeps every agent on the same version.

If you come from Conductor: tracks, specs, plans, and the workflow work the same way. The folder is `measure/` instead of `conductor/`.

Three ideas in Measure come from Google's [Elephant-Goldfish Model](https://github.com/google/elephant-goldfish-model) (EGM, Apache-2.0): the fresh-context spec review, the finding dispositions, and the doc drift check.

---

## Contributing

Open an issue or a pull request at [bodangren/measure](https://github.com/bodangren/measure). See [CONTRIBUTING.md](CONTRIBUTING.md).

## License

Apache License 2.0. See [LICENSE](LICENSE).

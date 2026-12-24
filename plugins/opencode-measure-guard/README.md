# opencode-measure-guard

An OpenCode 2 plugin that makes the agent follow the Measure workflow. It is the OpenCode counterpart of the Claude Code mod `mods/measure-guard/`: it reads the Measure files of the project, shows the plan position, sends the active task to the agent, and stops work that the active plan does not cover.

Track: `measure/archive/opencode_plugin_20261021/` (spec and plan). The decision log is in the spec.

## Layout

```
plugins/opencode-measure-guard/
├── package.json          # name, scripts, dev-only type deps (the host does not read its exports)
├── tsconfig.json
├── src/
│   ├── index.ts          # server plugin: Plugin.define({ id: "measure.guard" })
│   ├── tui.tsx           # terminal plugin: Plugin.define({ id: "measure.guard.tui" })
│   ├── types.ts          # copy of mods/measure-guard/types/index.d.ts (no `declare module` block)
│   └── core/
│       ├── parse.ts      # copy of mods/measure-guard/hooks/parse.ts
│       └── guards.ts     # copy of mods/measure-guard/hooks/guards.ts
├── index.ts              # server entry (re-exports src/index.ts); the host resolves <folder>/index
├── tui.ts                # terminal entry (re-exports src/tui.tsx); the host resolves <folder>/tui
├── commands/             # markdown commands installed into ~/.config/opencode/commands
├── scripts/check-parity.sh
└── tests/                # bun test
```

## Install

The plugin host of OpenCode 2.0.32 loads a folder under `~/.config/opencode/plugins/` through the files `<folder>/server` or `<folder>/index` (the server plugin) and `<folder>/tui` (the terminal plugin). It does not read `package.json` exports for a local folder, so the package keeps `index.ts` and `tui.ts` at its root. The install is one copy:

```
~/.config/opencode/plugins/opencode-measure-guard/   # this folder without tests/ and node_modules/
```

The service log (`~/.local/share/opencode/log/opencode.log`) shows `loading plugin id=.../plugins/opencode-measure-guard entrypoint=.../opencode-measure-guard/index` after the copy; the service watches the files and reloads them on change. OpenCode provides `@opencode/plugin` at runtime, so the copy needs no `bun install`.

## Parity rule

The plugin decides with the same code as the Claude Code mod. `src/core/parse.ts` and `src/core/guards.ts` are byte copies of the mod's modules, and `src/types.ts` is the mod's types file without its `declare module 'claude-code'` block. The copies keep their `../types` import, so `types.ts` sits one folder up from `core/`.

```bash
bash plugins/opencode-measure-guard/scripts/check-parity.sh   # exits 1 and names the file that differs
```

Change the mod first, then copy. The Claude Code mod never imports from this folder.

## Snapshot

`src/snapshot.ts` reads the project into a `Snapshot` (the type of the mod): `index.md` for the Tracks Registry link, `tracks.md`, and the plan of every `[~]` track; the active track is the first `[~]` track whose plan has a `[~]` task, else the first `[~]` track. The guards read this project-wide track. The snapshot also keeps `inProgress`: every `[~]` track with a plan, for the track of each session (see **Session track**). A project outside a git work tree or without `measure/` gives `hasMeasure: false`. A tracks file in no known format or an active track without a plan gives `parseError`, and every guard then allows all calls. `gitStatus(root)` returns the `git status --porcelain --untracked-files=all` lines for the end-of-turn check.

## State

`src/state.ts` keeps one `SessionState` per OpenCode session (track, task note key, setup answer, turn state, problems, reminder, Red state). The bypass is per project root: `/measure-off` keeps `session` in memory, `/measure-off repo` stores `off:<root>` in the plugin storage so it survives a restart. The guard mode comes from the plugin options (`plugins: [{ "package": "opencode-measure-guard", "options": { "mode": "strict" } }]`), else from `MEASURE_GUARD_MODE`, else `guard`.

### State file

The server writes `~/.local/state/measure/opencode-guard/<16 hex of sha1(root)>.json` with `{ root, mode, guardsOff, problems, updatedAt }` after every end-of-turn check and bypass change. The terminal plugin reads it to show the bypass and the open problems; it never writes it.

## Context

- **Rule.** The fixed text of `ruleSection()` goes into the system prompt through the session `context` hook, as one appended system part, for every agent except `measure-orchestrator`. That agent carries the same text in its prompt body (`agents/measure-orchestrator.md`, section "Measure rule"), so the rule is never doubled. The text never changes in a session, so the prompt cache stays valid.
- **Task note.** The `prompt` hook appends `sessionNote()` (the track of the session, its `[~]` task, or the next action) to the user's prompt text when the track or the task changed since the last note of that session. A pending end-of-turn reminder rides on the same prompt.
- **Session track.** `src/track.ts` gives each session its own track for the task note. These clues name the track: the text of each user prompt (the role brief of a subagent is its first prompt), the session title while the session has no track, and each path that a completed edit call writes. A clue names a track when it holds exactly one id of a `[~]` track as a whole, case-sensitive word. The last clue wins. A session that names no track gets the project-wide note when exactly 1 track has a `[~]` task, or when 0 or 1 tracks are `[~]`. When 2 or more tracks have a `[~]` task, it gets a work list, one `- <id>: <name>` line for each such track. When no track has a `[~]` task and 2 or more tracks are `[~]`, it gets an idle list of the `[~]` tracks. The guards keep the project-wide track. The title comes from `ctx.session.get`, and a prompt waits at most `TITLE_WAIT_MS` (1000 ms) for it.
- **Compaction.** The `compaction` hook adds the task note to the compaction request and clears the note key, so the first prompt after the compaction gets the note again.

## Guards

The `execute.before` tool hook runs the guards for the shell tools and for `edit`, `write`, `multiedit`, and `apply_patch`. The file of a call comes from `path` (OpenCode 2.0) or `filePath` (older builds); an `apply_patch` names every `*** Update File:`, `*** Add File:`, and `*** Delete File:` path of its `patchText`. A deny is an `Error` thrown from the hook; OpenCode marks the tool call as failed and the agent reads the error text.

- **Edit guard.** In mode `guard` or `strict`, a write outside `measure/` passes only when the active plan has a `[~]` task. The deny text names the next task and the bypass command. A git repository without `measure/` gets the setup deny once per session; the text names `/measure-setup` and `/measure-off`. The shell tools are covered as well: the shared grammar (from `src/core/guards`) extracts the file targets of a `shell`/`bash` command — redirection, `tee`, `sed -i`, and `cp`/`mv`/`install`/`ln` destinations — and each goes through the edit guard and the strict TDD guard. A refusal is removed only when the guard proves it wrong: the shell does not run the text, or `$HOME`, `~/`, a start assignment, or a first `cd /folder &&` gives the real path. The mod README states the rules.
- **Heavy-run guard.** In mode `guard` or `strict`, a role session (for example `measure-jr-green` or `measure-review-a-correctness`) must not start a dev server, a Playwright or Chrome capture, a full `tsc --noEmit` or `tsc -b`, a full test suite, a render, or `build-graph` outside `scripts/jobs/heavy-run.sh`. The matcher `heavyRunDecision` in `src/core/guards` reads the first word of each part after `NAME=value` assignments and one `npx`/`bunx` prefix. The deny is one line and names the heavy-run form. Version 1 checks direct commands only: a wrapper (`env`, `timeout`, `sudo`) or a `bash -c` string is not checked.
- **Closeout guard.** A write of `tracks.md` that closes a track whose plan has open tasks is denied; a close with only `[b]` tasks passes and the `[b]` list rides on the tool output. A track with open tasks also closes when its plan has a `Superseded by <target>` line at the start of a line and its `metadata.json` has `"status": "superseded"`; the note names the target, and the open tasks stay open. A write of a `plan.md` that starts a new phase before the previous phase has its `[checkpoint: <sha>]` line is allowed, because phases can run at the same time. The tool output then gets a note that names the checkpoint protocol. The guard rebuilds the file after the edit (`edit`, `write`, and `multiedit` inputs) to decide.
- **Role spawn routes.** In mode `guard` or `strict`, a `subagent` or `task` call that names a `measure-*` agent must name a model in the approved list of its role in `~/.config/ra-quota/routes.json`. The guard maps the agent to a ra-quota role and compares the `model` of the call with the route strings of that role, exactly and including a variant. An unknown Measure role, a spawn that names no model, and a missing or unreadable routes file are allowed, with a warning note on the tool output. A stage `trial` route is approved only as the trial side b of an open duel: the brief holds the line `Duel: d-<id> side b` exactly once as a whole trimmed line (a quoted marker, a marker inside a longer line, or two markers are refused), the duel database row names the same route, role, class `trial`, and state `open` or `offered`, and `stages.json` covers the repo (the prompts `measure-orchestrator.md` and `coder-orchestrator.md` run it). Any other case keeps the deny. The deny lists the approved routes and names `ra-quota pick <role>`. The Claude Code mod and the DSH adapter carry the same core but do not call it yet.
- **Task note after a call.** The `execute.after` hook appends the task note to the result of a shell call, of a write inside `measure/`, or of a write whose path names a new track, when the note of the session changed.
- **TDD guard (strict).** A write of a source file inside the project and outside `measure/` passes only when, for the `[~]` task, a test file changed and a test command failed. The `execute.after` hook keeps that Red state per session: a completed write of a test file (`*.test.ts`, `test_*.py`, `*_test.go`, and similar), and a test command (`bun test`, `npm test`, `pytest`, `go test`, and similar) that failed by an `error` status or by `metadata.exit` not 0. Markdown, JSON, and other data files pass. A new `[~]` task starts from an empty Red state.
- **Commit guard (strict).** A `shell` command with `git commit` is denied when its message (`-m`, `--message`, or a heredoc) is not in the format `<type>(<scope>): <description>`, or when the commit takes files outside `measure/` while no task has `[~]`. The files come from `git diff --cached --name-only`, plus the status paths for `-a` or a `git add` in the same command. A message the guard cannot read (`-F`, a variable, the editor) passes with a note. An allowed commit of a `[~]` task gets `commitReminder(sha)` on its result: the git note and the SHA in `plan.md`. The SHA comes from the `[<branch> <sha>]` line of the output.
- **Where notes go.** The shell tool of OpenCode 2.0.32 carries its text in `result.content` and leaves `output` empty, so notes go into `content` (a string or a text part), into a string `output` too, and into a new `content` string when both are empty.

Known limits of the strict guards: a test run inside a script the guard does not recognise as a test command (for example `make check`) leaves the Red state empty; the bypass (`/measure-off`) is the way out. A commit made by a tool other than `shell` (an MCP git tool) is not checked. The Red state lives in memory and is per session; a restart of the service starts it again.

Live check (Task 4.4, OpenCode 2.0.32, model `coding-plan/glm-5.3-flash`): a `write` of `hello.txt` in a project with no `[~]` task failed with `measure-guard: no task in the track "..." is in progress. Mark the next task ...`, the file was not created, and the agent quoted the deny text.

## Allow list

The file `measure/guard-allow` of the guarded repository is the allow list. A write to a folder on the list passes while no task is `[~]`. The path of the file is fixed, and `measure/index.md` does not link it. The file is plain UTF-8 text.

- **Lines.** The parser trims each line. An empty line is ignored. A line that starts with `#` is a comment (a whole line only). Every other line is an entry.
- **Entries.** An entry names one folder relative to the project root, and it ends with `/`. The parser ignores an entry at the first rule that fails:

  | Order | Rule | Reason |
  | --- | --- | --- |
  | 1 | The entry contains a C0 control character (U+0000–U+001F). | `has a control character` |
  | 2 | The entry starts with `/`. | `absolute path` |
  | 3 | A segment of the entry is `..`. | `has a .. segment` |
  | 4 | The entry contains `*`, `?`, `[`, `]`, `{`, or `}`. | `has a wildcard` |
  | 5 | The entry does not end with `/`. | `not a folder (an entry ends with /)` |
  | 6 | The entry names the project root (for example `./`). | `names the project root` |

  A kept entry loses the leading `./`, the repeated `/`, and the trailing `/`. Each folder is kept once.
- **Matching.** A path matches when it is the folder or lies under it. The match is by whole path segments and is case-sensitive. `..` segments resolve before the match. The guard does not resolve symbolic links.
- **Effect.** A path on the list counts as Measure work, as a path inside `measure/` does, in four rules: the edit guard, the end-of-turn check, the commit guard (strict), and the TDD guard (strict). The setup deny, the closeout guard, the bypass, and `advise` mode do not change. A call that writes several paths is denied when one of its paths is denied.
- **Status lines.** `/measure-guard`, the `measure_status` tool, and the terminal sidebar show `Allow list (measure/guard-allow): <folders>` directly before the `Guards:` line, and one `  ignored line <n>: <text> (<reason>)` line for each ignored entry. It shows nothing when the list is empty.
- **Limits.** No wildcards. No file entries. No symbolic link resolution. No deny text names the list, so an agent does not learn to add its own path. The check does not find a change of `measure/guard-allow` made by an agent.

## End of turn

The `prompt` hook records the turn start: the `git status --porcelain` lines and the `[x]` tasks without a SHA. The plugin watches `ctx.event.subscribe()` for the turn-end events `session.execution.succeeded`, `session.execution.failed`, and `session.execution.interrupted` (OpenCode 2.0.32 delivers these durable events to a plugin; the ephemeral `session.idle` never arrived in the live check, it is accepted too, and two events within one second count as one). On that event it computes the problems from the status lines at idle and the fresh snapshot (`turnProblems()` of the core): a `[x]` task that lost its SHA during the turn, or files changed outside `measure/` while no task has `[~]`. The problems go to the state file every time, also when the list is empty.

What happens then depends on the mode:

- **advise**: nothing more.
- **guard**: no message goes into the session at the turn end. The reminder stays in the session state and rides on the next user prompt. A synthetic message would start a new turn in a finished session.
- **strict**: a follow-up prompt with the problems (`ctx.session.prompt`) asks the agent to report them, at most `MAX_BLOCKS` (2) times per user turn; then the reminder as in guard mode.

The difference to the Claude Code mod: the mod blocks the Stop hook and holds the turn open; OpenCode has no hook that keeps a turn open, so strict mode sends a new prompt instead. Each follow-up ends in a new turn-end event, which counts on the same turn until a user prompt starts the next one. The bypass skips the check. Every plugin instance (one per project directory) sees every event; the check does nothing for a session whose prompt hook did not run in that instance.

Live check (Task 6.3, and strict after the track close): a file created during a turn in guard mode gave the synthetic message `measure-guard: at the end of the last turn, these problems were open: - Files changed outside measure/ while no task is in progress: stray.txt. ...` and the state file listed the same problem. Without `resume: false` the agent resumed on the message and removed the file by itself. In strict mode the same change gave two follow-up prompts, each answered by the agent, then the reminder; the plugin's own follow-up prompt does not restart the turn. After 2026-11-17 the guard mode sends no synthetic message, because the synthetic message started a turn in a finished session after a compaction.

## Commands

The server plugin adds three commands through `command.transform`:

| Command | Effect |
| --- | --- |
| `/measure-off [repo]` | Turns the guards off for this session; with `repo`, for this repository (kept in the plugin storage across restarts). |
| `/measure-on [repo]` | Turns them on again for the given scope. |
| `/measure-guard` | Replies with the status lines: the tracks, the active task or the next action, the `[b]` count, and the guard state. |

A reply is a synthetic message with `resume: false`. OpenCode delivers it with the next user prompt, so the agent reads it at its next turn; the terminal band shows the bypass state at once through the state file. The command list of the service (`GET /api/command`) shows the three names.

The folder `commands/` holds the eight Measure workflow commands as markdown files for `~/.config/opencode/commands/`: `measure-setup`, `measure-new-track`, `measure-implement`, `measure-review`, `measure-status`, `measure-revert`, `measure-doctor` (each loads the `measure` skill and runs the named workflow from its `references/` folder with `$ARGUMENTS`), and `measure-orchestrate` (agent `measure-orchestrator`, loads the `measure-orchestrator` skill). The descriptions are quoted strings, because they hold a colon.

## Tool

`measure_status` (added through `tool.transform`, no parameters) returns the status lines and the task note as text, so an agent can ask for the plan position instead of reading `tracks.md` and `plan.md`. Live check: the model called it through OpenCode's code mode (`tools.measure_status()`) and quoted the tracks, the active track, and the next task.

## Terminal

`src/tui.tsx` is the terminal plugin (`measure.guard.tui`, loaded from `tui.ts` at the package root). It reads the Measure files and the state file of the terminal's project directory itself and renders:

- **The band** in `prompt.footer.status`: `bandLine()` dim (the track, `Phase p/P`, `Task t/T [~] <task>`, the `[b]` count, the bypass), in the theme's warning colour when the Measure files cannot be read, and below it `End of turn: <problems>` from the state file when the last check found problems. In a git repository without `measure/` the band says so and names `/measure-setup` and `/measure-off`.
- **The sidebar block** in `sidebar.content`: a `Measure` title and the status lines (tracks, active plan phases, `[b]` tasks, guard state).
- **`/measure-guard`** in the terminal (slash completion and the palette): a select dialog with the status lines.

The band refreshes on a 5 s timer, on `file.edited` and the turn-end events of the event stream, and only reads the files again when an mtime changed. The state file belongs to the server plugin; the terminal plugin never writes it.

Load check (Task 8.4, OpenCode 2.0.32): the terminal started under a pseudo-terminal in a project with `measure/`; the log shows `plugin reconciliation completed ... plugins=13` for the terminal and no `failed to load plugin`; the screen capture holds the dim band line `Measure · OpenCode plugin: measure-guard for OpenCode 2, ...` and the `End of turn:` line. Typing `/measure-guard` and Enter twice (the first Enter takes the completion) opened the `Measure` dialog with `Tracks:` and `Active plan`. The band lines are truncated to one row each (`wrapMode="none"`, `truncate`).

## Checks

```bash
cd plugins/opencode-measure-guard
HEAVY_PRIORITY=p1 HEAVY_MIN_AVAIL_MB=1500 /home/daniebo/Desktop/advantage-pr/scripts/jobs/heavy-run.sh -c 'bun test'                      # unit tests; no install needed
HEAVY_PRIORITY=p1 HEAVY_MIN_AVAIL_MB=1500 /home/daniebo/Desktop/advantage-pr/scripts/jobs/heavy-run.sh -c 'timeout 120 bun install && bun x tsc --noEmit -p .'   # type check against the published @opencode/plugin types
```

The heavy-run guard refuses a bare suite or a bare `tsc --noEmit` in a role session; run both through `scripts/jobs/heavy-run.sh` as shown.

`node_modules/` and `bun.lock` are not committed. OpenCode provides `@opencode/plugin`, `@opencode/plugin/tui`, `solid-js`, and the OpenTUI packages at runtime.

## Known limitations (OpenCode 2.0.32)

- **A command reply is synthetic and arrives with the next prompt.** The plugin answers a slash command with a synthetic message that OpenCode 2.0.32 delivers with the next prompt, so `/measure-off` shows no text at once in the transcript; the terminal band shows the bypass from the state file instead.
- **The end-of-turn check is debounced.** `session.idle` does not reach plugin subscriptions in this release, so the check triggers on `session.execution.*` (succeeded, failed, and interrupted) with a 1-second debounce, and two events within a second count as one; re-check the trigger set on the next OpenCode release.
- **`multiedit` is listed but absent.** The release has no `multiedit` tool; the plugin keeps the name in its tool list so a release that adds it is covered, and the missing call is ignored while it is absent.

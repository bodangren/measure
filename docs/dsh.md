# Developing with Measure on the DeepSeek Harness

This guide turns a DeepSeek Harness (DSH) installation into a Measure
development environment: the `measure` skill, the guard plugin with its
composer band and status panel, the Measure workflow commands, and a mapping of
the Measure roles to DSH subagents. One CLI installs, checks, and removes the
whole profile layer.

Measure is harness-agnostic; DSH is the third harness with guard rails, after
Claude Code and OpenCode 2. See [`../README.md`](../README.md) for the framework
itself and [`../skills/measure/`](../skills/measure/) for the workflow
references.

## What you get

- **The Measure skill.** `skills/measure` is installed into
  `~/.agents/skills/measure`, where DSH discovers skills. Ask the agent to
  "new track", "implement", "review", or "measure status", or load the skill
  with `/measure`.
- **The guard.** `plugins/dsh-measure-guard` runs as a DSH profile bundle. In
  `guard` mode it denies edits outside `measure/` while no plan task is `[~]`,
  guards the track and phase closeout, and reports an end-of-turn reminder. A
  one-row composer band (28 px, with a problem count that opens the panel) and a
  Measure panel show the plan position.
- **The workflow commands.** `/measure-setup`, `/measure-new-track`,
  `/measure-new-track-set`, `/measure-implement`, `/measure-review`,
  `/measure-revert`, `/measure-doctor`, and `/measure-orchestrate` start the
  matching workflow without retyping it. `/measure-status` shows the plan
  position and opens the panel; `/measure-off` and `/measure-on` toggle the
  guards.
- **The agent team.** The Measure roles run as DSH subagents; the mapping and
  the model table are in
  [`../skills/measure-orchestrator/references/dsh.md`](../skills/measure-orchestrator/references/dsh.md).

## Prerequisites

- DSH 0.2.2-rc.1 or a compatible release, on Node >= 24.9 (the DSH floor). The
  plugin loads its copied `.ts` core through Node's built-in type stripping.
- A DSH web profile; the default is `web` under `$DSH_HOME` (`~/.dsh`).
- This repository checked out, because `bin/measure-dsh` copies the plugin from
  it and delegates the skill copies to `bin/install-measure-skill`.

## Install

From the repository root:

```bash
bin/measure-dsh install
```

It runs, in order: prerequisite checks; the foreign-row refusal; creation of
`<profile>/plugins`; the skill install step (`bin/install-measure-skill --ref
main`, add `--no-skills` to skip it); a stamped copy of
`plugins/dsh-measure-guard` into the profile; and one marker-managed row in
`<profile>/cordis.patch.yml`:

```yaml
# >>> measure-dsh managed block (id: measure-guard) >>>
- insert:
    - id: measure-guard
      name: ./plugins/dsh-measure-guard/index.js
      config:
        mode: guard
# <<< measure-dsh managed block <<<
```

Flags: `--dsh-home DIR`, `--profile NAME` (default `web`), `--mode
advise|guard|strict` (default `guard`), `--ref REF` for the skill step (use
`HEAD` while developing this repository), `--source DIR` for a plugin package
other than `plugins/dsh-measure-guard`, `--dry-run`.

A profile patch edit recomposes the profile live, so a correct install normally
needs no restart. Restart DSH when `--check --live` reports a module-identity
mismatch, and after you edit the installed host files later (their folder is not
watched).

### A different DSH home or profile

`--dsh-home` and `--profile` move both the copy and the row; nothing else needs
to change. A profile whose name is not `web` is fine as long as its folder
exists.

## Check

```bash
bin/measure-dsh --check
bin/measure-dsh --check --json
bin/measure-dsh --check --live --session "$DSH_SESSION_ID"
```

One line per item: the profile folder, Node, the two skill copies (every
repository file present, roots resolved in the DSH order), the plugin copy (all
files plus an exact stamp), the plugin module's exports, the managed row and its
mode, any foreign row, and with `--live` the state route (200 plus a `band`
field, the `x-measure-guard-module` header naming the installed copy, and the
`x-measure-guard-digest` header with the digest of the loaded code bytes). A
mismatched digest is FAIL because the running Host executes stale plugin code;
an absent digest is WARN. Exit code 0 means no item failed; `--json` prints the
same items as a machine-readable object.

After `install` replaces the plugin copy, the running profile must recompose to
load the new code. `install` and `bin/measure-dsh reload` (which also touches the installed plugin entry, so a change confined to `client.js` or a README is re-evaluated) both increment the
managed entry's `reloadNonce` config value — a semantic change in the composed
configuration, which is what makes the loader recompose — while every other YAML
line stays byte-equal. (A YAML comment changes no composed configuration, so a
comment toggle does **not** reliably reload; the plugin accepts and ignores
`config.reloadNonce`.) Restart DSH when `--check --live` still reports a stale
digest (some hosts do not watch the patch file).

## Modes

| Mode | Behaviour |
|---|---|
| `advise` | The context and the band only; nothing is denied. |
| `guard` (default) | Edit, closeout, and end-of-turn guards; the band and the reminder. |
| `strict` | `guard` plus the end-of-turn hold-open (at most twice per turn), the TDD Red-before-Green guard, and the commit format/no-task guard with its post-commit reminder. |

Change the default by editing the managed block's `config.mode` (the profile
recomposes on save) or by re-running `install --mode`.

The effective mode of a repository is the persisted per-repository override,
then the in-memory session override, then `config.mode`. From the chat:

```
/measure-mode            # reports the effective mode and its source
/measure-mode strict     # this session only
/measure-mode strict repo  # persisted for the repository
/measure-mode default    # clear the session override
/measure-mode default repo  # clear the repository override
```

The state route carries `mode: { value, source }`, the band shows the effective
mode, and `measure_status` appends `Mode: <value> (<source>)`.

## Goal binding

The adapter reads the DSH goal as an optional capability (`ctx.get('goals')`,
never `inject`) and keeps it aligned with the active Measure track. The band,
the `measure_status` output, and the panel show `Goal <phase> · round
<n>/<max> · <objective>`, and the state route carries a `goal` summary.
`/measure-goal` seeds a goal from the active track's entry (objective
`Measure track "<track name>" (<track id>).`), replaces a complete goal, and
reports an `active`, `paused`, or `blocked` goal without mutating it. The
end-of-turn check reports a complete goal while a task is still `[~]`, and any
current goal while no track is in progress. The guard never mutates the goal
from a guard path.

## Verification depth

The end-of-turn check is not marker-only: for every `[x]` task that cites a SHA
the adapter asks git whether that SHA is a real commit (`git rev-parse --verify
--quiet <sha>^{commit}`: exit 0 = commit, exit 1 = missing or not a commit) and
whether it carries the mandated git note (`git notes show`). A missing commit or
note becomes a turn problem; a git that cannot answer fails open. Closing a
track additionally requires its `metadata.json` to exist and its `actual_tasks`
to equal the plan's `[x]` count, so a close cannot silently disagree with the
plan.

## Bypass closure

Shell writes are checked within a bounded grammar: `>`/`>>` redirection, `tee`
arguments, and `sed -i` file arguments resolve against the Session-effective
directory and go through the edit and strict-TDD decisions; a write to
`measure/tracks.md` or a plan is denied with a "use edit or write" text because
the closeout guard cannot read it. Before the redirect scan, heredoc bodies,
quoted `>`, and `#` comments are masked, so prose that quotes a redirect is not
treated as a write; `tee`/`sed -i` keep the raw command (a prose mention of those
can still be denied), and command substitution and helper scripts remain the
documented limit. The destination of `cp`, `mv`, `install`, and `ln` is also a checked
write target (`-t`/`--target-directory` stays with the end-of-turn backstop), and
the noclobber override `>|` redirects like `>`.
`apply_patch` and `str_replace_editor` no longer fail closed on every registry
write: their after-text is reconstructed (add/delete/update hunks with exact
context matching; `create`/`str_replace`/`insert`), so the closeout guard checks
them like `edit`/`write`, and only an unreadable patch is denied. The commit guard now
narrows its file set instead of over-approximating: an in-command
`git add <paths>` contributes exactly those paths, `git add -A` every status
path, `git add -u` the tracked paths, and `git commit -a` the tracked paths only.
All of these denies are inert in `advise` mode and under `/measure-off`.

## Verify on demand

`/measure-verify` is read-only. It runs the same git-backed checks as the
end-of-turn verification (each `[x]` task's SHA must be a real commit with its
git note) plus the active track's `metadata.json` `actual_tasks` verdict, and
replies with the problems or `verification clean (<n> tasks checked)`. An open
track whose `metadata.json` still has `actual_tasks: null` has no verdict yet, so
it stays clean until closeout. A project without `measure/`, no active track, a
non-work-tree, or a git that cannot answer degrades to
`nothing to verify (<reason>)`.

## Status band

The band shows the Measure position on one line. The Host's view caps it at
`BAND_MAX = 160` characters (`band`) on a word boundary with a trailing `…`, and
`bandFull` carries the complete line as the hover title; the row never wraps and
the primary span ellipsizes. The full text is available through the hover title
and in `measure_status`; the sidebar panel shows the status lines and the goal
line, not the active task text.

## Setup answer

A git repository without a `measure/` folder shows the setup question in the
band: **Set up Measure** or **Turn off for session**. The answer is stored for
the session and posted to `POST /measure-guard/setup`; "Set up Measure" also
delivers the shared core's setup prompt to the agent. A blocked edit with no
button click records "off" once, as before.

## Agent team

The Measure orchestrator drives a track through the Measure roles. On DSH the
roles are subagent prompts with a fixed provider/model per role; the full table,
the prompt template, the independence rule, and the guard-marker handoffs are in
[`../skills/measure-orchestrator/references/dsh.md`](../skills/measure-orchestrator/references/dsh.md).

**Rehearsal.** `tests/dsh/rehearsal/README.md` documents a disposable-project
rehearsal (build it with `tests/dsh/rehearsal/make-project.sh`). A run on
2026-11-07 executed Red and Green for real and established the key limit: a
`subagent` spawned with a `cwd` option gets that directory for its shell
commands, but its **guard root stays the parent session's working directory**.
A rehearsal of an isolated project therefore needs a session whose working
directory is that project; `dsh --profile headless` cannot host the guard
because the plugin requires `webServer` and the profile's stored credentials.
The evidence is under `measure/runs/dsh_measure_team_rehearsal_20261107/`.

The strict deny path itself is proven with a session whose working directory is
the fixture (`POST /api/session/create` with `{ cwd }`, then a prompt that edits
a source file with no Red phase): the reply carries the strict deny, recorded in
`measure/runs/dsh_measure_isolated_session_20261107/`.

## Uninstall

```bash
bin/measure-dsh uninstall
```

It removes the managed block and the plugin copy it owns (only files whose hash
still matches the stamp; an edited file is kept and listed), and leaves the
skill copies alone. `--keep-copy` keeps the plugin copy; `--dry-run` prints the
actions only. If the patch file would contain only comments afterwards, it is
left as a valid empty patch (`[]`).

## Troubleshooting

- **"a foreign measure-guard row exists"** — an earlier hand-written profile row
  is in the way. Delete the lines the check names (a backup of the patch file is
  written by the migration), then re-run.
- **"the installed measure skill is incomplete"** — run
  `bin/install-measure-skill --ref main` (or `--ref HEAD` while developing this
  repository) and re-check.
- **The band or the panel is missing** — the profile may still run an older
  module. Check `--check --live`; if the module identity differs, restart DSH.
- **Edits are denied in `guard` mode** — that is the Measure rule: mark the next
  plan task `[~]` first, or use `/measure-off`. The deny text names the next
  task.
- **A different `DSH_HOME`** — the default is `~/.dsh`; pass `--dsh-home` or set
  `$DSH_HOME`. The install copy and the managed row always follow it.
- **A path-form row shows a technical package id** — expected: the Plugins page
  has display metadata only for a real bundle install (`dsh plugin --profile web
  add <path>` when pnpm is available).

## Files the environment writes

- `<profile>/plugins/dsh-measure-guard/` — the plugin copy and its
  `.measure-dsh-install` stamp.
- `<profile>/cordis.patch.yml` — exactly one marker-managed block.
- The skill copies, written by `bin/install-measure-skill` in its own targets.

Nothing else is touched, and `uninstall` reverses the first two.

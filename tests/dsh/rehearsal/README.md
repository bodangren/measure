# DSH rehearsal

This procedure was section 10 of `skills/measure-orchestrator/references/dsh.md`.

A rehearsal runs one Measure phase through real DSH subagents with the guard
watching, so the role mapping is proven rather than described. It is the
recommended smoke test after a plugin change.

1. **Build the fixture.**
   `bash tests/dsh/rehearsal/make-project.sh` prints the canonical root of a
   disposable git repository with one `[~]` track, one phase, one `[~]` task,
   and a `metadata.json`. `make-project.sh --cleanup <dir>` removes it later.
2. **Make the fixture strict.** Preferred: a session whose working directory is
   the fixture runs `/measure-mode strict repo`. From the Lead's session (whose
   root is this repository) write the same seam directly:
   `~/.local/state/measure/dsh-guard/repos.json` gains
   `{"<fixture root>": {"mode": "strict"}}`, then `bin/measure-dsh reload`.
3. **The roles must run in a session whose working directory is the fixture.**
   This is the fact a rehearsal run established: a child spawned with the
   `subagent` tool's `cwd` option gets that directory for its shell commands,
   but its **guard root stays the parent session's working directory** (the
   child received the parent repository's plan problems, and its fixture writes
   — outside that root — were allowed). So from a session opened in this
   repository, a child agent cannot rehearse a disposable project under the
   guard. Open a DSH session whose working directory is the fixture and run the
   roles there; only then does the fixture's strict override govern the edits.
4. **In that fixture session, spawn Red and Green** (plain subagents of *that*
   session, or prompts in it): Red writes a failing test and runs it; Green
   runs the failing test itself, then implements until green, commits with a
   git note, and records the short SHA. **The Red record is per agent:** strict
   mode denies a source edit until *that agent* has both a test-file change and
   a failed test run, so a Green agent that only re-runs the Red agent's test is
   still denied: it must **change a test file** (for example add a case) and
   run the tests to see them fail, or keep the rehearsal in `guard` mode.
   An edit under `measure/` skips the edit and TDD guards, so it never needs the
   Red phase — but it is not unconditionally allowed: the closeout guard denies a
   `tracks.md` close with an open task and a plan phase started without a
   checkpoint, and the registry tool and shell writes to `tracks.md`/`plan.md`
   are denied (use the edit/write tools).
   (`dsh --profile headless` cannot host the guard: the plugin's required
   `inject` includes `webServer`, so the entry stays pending in the headless
   app, and the headless profile has no stored LLM credentials.)
5. **Spawn Review** (read-only, `cwd` = the fixture): compare the result with the
   plan and report.
6. **Capture the evidence:** fixture path, the subagent targets, the strict deny
   text observed (if any), the test failure and pass output, and the commit.
7. **Clean up:** clear the *fixture root's* override — in a session whose
   working directory is the fixture `/measure-mode default repo` does that;
   otherwise remove the root's entry from `repos.json` — then
   `bin/measure-dsh reload` and `make-project.sh --cleanup <fixture>`. The
   reload is required in both directions: the plugin caches its repository store
   for the lifetime of the instance.

The integration facts the rehearsal established: the guard applies to a child
agent through the **parent session's** working directory (the `cwd` option
changes only its shell directory); `measure/` edits never need the Red phase but
are not unconditionally allowed (the closeout guard and the registry/shell
denies still apply); and the per-agent Red record makes the role handoff
explicit. The strict deny path is proven in a session whose working directory is the
fixture: open one with the host's session RPC (`POST /api/session/create` with
`{ cwd: <fixture> }`; the GUI's own page context already holds the auth cookie,
and `tests/dsh/rehearsal/host-api.mjs` is the operator form). Set the fixture
root's mode override to `strict`, reload with a **semantic** change (a comment
marker is not enough — the loader ignores it), then prompt a source edit with no
Red phase: the reply carries the strict deny. A subagent of another session
still cannot do this, because its guard root stays that parent session's root.


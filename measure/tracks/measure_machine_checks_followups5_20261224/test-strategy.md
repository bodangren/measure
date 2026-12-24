# Test Strategy: Follow-ups of the machine checks, fifth card

## Task 1.2: the guard reads a shell write path wrongly

**Risk: high.** A fail-open reader lets a product write through. A fail-closed fault blocks a safe user step. Each rule removes a refusal only where the guard proves the old refusal wrong.

**Applicable reviews:** Security review: yes, the shell write boundary changes. UX/API review: yes, refusals change what a user step can do. Adversarial testing: yes, quoted text, apostrophes, and built command forms. Browser review: no, no browser behavior changes.

- **Test files:** one new file per adapter: `plugins/opencode-measure-guard/tests/shell-write.test.ts`, `mods/measure-guard/tests/shell-write.test.ts`, `plugins/dsh-measure-guard/tests/shell-write.test.js`. The reader is `plugins/opencode-measure-guard/src/core/guards.ts` (`shellWritePaths`, `copyTargets`, `teeTargets`, `sedTargets`), with parity copies in `mods/measure-guard/hooks/` and `plugins/dsh-measure-guard/`.
- **Targeted Red:** `cd plugins/opencode-measure-guard && bun test tests/shell-write.test.ts`
- **Red cases (C2.1, must newly pass in all three adapters):** a merge or commit whose quoted message holds `install`, `mv`, `cp`, or `tee` with no `$(` or backtick; a heredoc body or comment holding `cp a b` or `| tee x`; `cd <existing folder outside the root> && echo a > out.txt`; `W=<folder outside the root>; echo a > "$W/f"`; `echo a | tee ~/.cache/x.log`; `./bin/install-measure-skill --check`.
- **Must keep being refused (C2.2):** `echo a > src/x`, `cp a src/x`, `cp a "src/b c"`; `bash -c "true; cp a src/x"`, `echo "$(cp a src/x)"`, a `bash` heredoc holding `cp a src/x`; `cd <root>/src && echo a > x`; `(cd /tmp && ls); echo a > src/x`; `cd /nonexistent; echo a > src/x` and `cd /nonexistent && true; echo a > src/x`; `cd /tmp | cat; echo a > src/x`; `cd /tmp && true & echo a > src/x`; `W=/tmp echo a > "$W/src/x"`; `W=/tmp; W=<root>; echo a > "$W/src/x"`; `R=<root>; echo a > "$R/src/x"`; `echo a > "$PWD/src/x"`; `git push origin main > "$LOG" 2>&1` with no value of `LOG`; `echo a > "$HOME/.config/opencode/x"` and `echo a | tee ~/.config/x`.
- **F8:** `git commit -m "$(cat <<'EOF' ... EOF)"` stays refused, as today. The command substitution builds the message, so R1 never applies. No case may turn it into a pass.
- **F9:** three forms must not newly pass: `. /dev/stdin` with a heredoc holding `cp a src/x`; `cd /tmp && env -C <root> cp a src/x`; a `cd` into a folder with no enter permission, then `&& true; echo a > src/x`. The reader must keep `.` out of R1 text, turn R4 off for `env -C`, and require a folder the guard can enter (test with a `chmod 000` temp folder, restored after the test).
- **F10:** a comment or heredoc body with a single apostrophe, then `cp a src/x` on the next line, stays refused. One quote must not open a skip that swallows the write line.
- **One-file commands:** `cd plugins/opencode-measure-guard && bun test tests/shell-write.test.ts`; `claude plugin test mods/measure-guard` (the mod suite is the smallest runner scope for this file; `bun test` cannot resolve `claude-code/testing`); `node --test plugins/dsh-measure-guard/tests/shell-write.test.js`; then `bash plugins/opencode-measure-guard/scripts/check-parity.sh` and `bash plugins/dsh-measure-guard/scripts/check-parity.sh` (C2.3: prints `parity: ok`).
- **Fixtures and proof:** each case runs the adapter entry (OpenCode and mod: a shell tool call through `onToolBefore`/the guard; DSH: `shellWritePaths` plus the decision) and asserts the deny text with its next action, or a null pass. Use `mkdtemp` folders outside the root for the `cd` and assignment cases. This is live guard behavior; a source-text grep proves nothing here.
- **Guardrails and changed-contract risks:** no new refusal: a target that passes now still passes. Unknown variables, command substitutions, and single-quoted `$` or `~` keep the old refusal. A relative target with no R4 `cd` still joins the main checkout or the agent folder. `sh`, `bash`, `eval`, `source`, `ssh`, and `$SHELL` in front of text keep R1 off. No option, result field, or route changes. Run both parity scripts after any shared-reader edit.
- **Anti-pattern defense (Task 1.2):** A3 — assert exact decision states (deny with its text, or null), never counts. A4 — every pass case must observe an executed guard returning null, and every refusal case an executed deny; a test that only builds the command string fails. A5 — claim fixes only from executed command output. A7 — quote and comment skipping must not swallow real hits: the F10 apostrophe case and `cp a "src/b c"` must still deny, so a skip-to-end-of-line filter fails here. A10 — after the shared edit, both parity scripts pass, or the copies drifted. A11 — the spec's "What stays refused" list and the behavior stay equal.
- **Falsification:** any C2.2, F8, F9, or F10 command passing, any C2.1 command still denied, a parity script failing, or a test that asserts file text instead of a guard decision fails this task.

## Task 1.3: the hourly job installs `origin/main` when that ref exists

**Risk: medium.** The job can install work nobody pushed; a wrong ref check keeps the old line or blocks a wanted install.

**Applicable reviews:** Security review: yes, only pushed work may go live. UX/API review: no, no option or result field changes. Adversarial testing: yes, ref absence, caller `--ref`, and stub behavior. Browser review: no, no browser behavior changes.

- **Test files:** `tests/install/test-cron-ref.sh` (new). It puts a `crontab` stub on `PATH` and uses a temp `HOME`; it never touches the real crontab. The C3.4 README check lives in the same file as a grep assertion.
- **Targeted Red:** `bash tests/install/test-cron-ref.sh`
- **Red cases:** with `refs/remotes/origin/main` present, `--cron install` writes one line holding `--ref origin/main`, replaces the old measure line, and keeps every other crontab line; without that ref the line stays as now; a run by hand with no `--ref` still reads `main`; `README.md` states the ref of the hourly job.
- **Must keep passing:** a pushed merge with no test result still installs; a repository with no `origin/main` installs local `main`; the job does not fetch; `--cron install` still ignores a `--ref` of the caller.
- **One-file command:** `bash tests/install/test-cron-ref.sh`
- **Fixtures and proof:** the stub `crontab` script records stdin to a file and echoes it back; assert the exact written line and the kept lines from the stub output, not from reading `bin/install-measure-skill`. The README assertion is an artifact test: claim it as documentation evidence only, never as live behavior.
- **Guardrails and changed-contract risks:** only the measure line changes; no fetch is added; no new option. After the merge, one manual `--cron install` is still needed before the old line moves.
- **Anti-pattern defense (Task 1.3):** A2 — the consent test asserts the written line names `origin/main` when that ref exists, so unpushed work cannot install. A4 — the stub must execute and receive the line; a test that greps the script alone fails. A5 — claim only from the stub output. A7 — replacing the old line must keep every other crontab line; an over-broad delete fails. A9 — new tests name no archived track path. A11 — the README text matches the installer behavior.
- **Falsification:** a written line without `--ref origin/main` when the ref exists, an old measure line left behind, any other crontab line removed, the real crontab touched, or a script-text-only assertion fails this task.

## Phase gates and closeout

- **Targeted Red for the phase:** run each one-file command before fixes. Each failure must name its intended case. No full suites on this machine; CI owns them.
- **Green gate:** rerun each one-file command alone. Require exit 0 and every red, keep-refused, and keep-passing outcome above.
- **Closeout gate:** rerun `shell-write.test.ts` (opencode), the mods suite, `shell-write.test.js` (DSH), both parity scripts, and `test-cron-ref.sh` separately on the final phase head. Treat README and parity text as artifact evidence; claim live behavior only from executed commands.
- **Intentionally-red aggregate state:** no full suite runs here. An unrelated failure does not block this phase, and no partial run may be called aggregate green.
- **Immutable baseline:** immediately after committing this strategy, the orchestrator captures `phase_base_sha` from that strategy commit itself. Do not reuse `9550552` or embed any SHA that predates the strategy commit.

# Follow-ups of the machine checks, fifth card

Source: the split of `measure_machine_checks_followups2_20261224` (PM item,
2026-12-24), two guard faults, and one run-cost fault (2026-12-24). The spec
review (run 17013, at `bfe39c1`) changed this spec.

## Goal

Stop wrong refusals of a user step. Stop an install of work that nobody pushed.
Add no new refusal. When in doubt, the guard keeps refusing. Close each other
item with a reason and evidence.

## Item 2: the guard reads a shell write path wrongly

Code at `9550552`:

- `copyTargets`, `teeTargets`, and `sedTargets` in the shared `guards.ts` read
  the raw command. A word such as `install`, `mv`, or `tee` in a commit message
  or in a heredoc body gives a write target. All three adapters use this code.
- The OpenCode adapter and the mod join each relative target to the main
  checkout. The DSH adapter joins it to the folder of the agent. No adapter
  reads `cd`, `$NAME`, `${NAME}`, or `~`.

A report of 2026-12-24: after a merge, a card had no open task and its marker
stayed `[~]`. The guard refused the merge, the push, and the install check. On
the same day it refused a scratch script whose heredoc text held these words.

### Rules

A rule applies only to a target that the guard refuses now. A target that passes
now still passes. A rule removes a refusal only when the guard can prove it
wrong. In each other case the guard reads the target as now.

R1. Text that the shell does not run. A `cp`, `mv`, `install`, `ln`, `tee`, or
`sed` word in this text starts no target:

- text in single quotes, and a comment;
- text in double quotes that holds no `$(` and no backtick;
- a heredoc body, when its delimiter is quoted, or when it holds no `$(` and no
  backtick.

A quoted target of a command outside this text is read as now. R1 does not apply
when a word outside this text is `sh`, `bash`, `zsh`, `dash`, `ksh`, `eval`,
`source`, `ssh`, or `$SHELL`, also with a folder before it.

R2. Home. `$HOME`, `${HOME}`, and an unquoted leading `~/` mean the home folder.
This does not apply when the command holds the word `HOME` in another form.

R3. Assignment. `$NAME` and `${NAME}` mean the value only when all of these are
true:

- `NAME=value` is a whole statement at the start of the command. Only other such
  statements and the `cd` of R4 stand before it. `;`, `&&`, or a new line ends
  it.
- The value is a literal absolute path with no space, `$`, backtick, or glob.
- Each later occurrence of the word `NAME` is `$NAME` or `${NAME}`.

R4. `cd`. A relative target joins the folder of a `cd` only when all of these
are true:

- `cd <folder>` is the first command. Only the statements of R3 stand before
  it. `&&` follows it.
- The folder is a literal absolute path, or a home path of R2. It exists when
  the guard checks the command.
- Outside quoted text and heredoc bodies, the command holds no other `cd`,
  `pushd`, `popd`, `eval`, `source`, or `.` command, and no `(`. It holds no
  `&` that starts a background job; `&&`, `>&`, and `&>` are not such an `&`.

A target with any other variable, a command substitution, or a single-quoted
`$` or `~` stays as now. The guard then refuses it when no task is `[~]`.

### Criterion

The plan of the active track has no open task, and its marker is `[~]`. A test
for each command below runs in all three adapters.

C2.1 Each of these commands passes:

- a merge or commit command whose quoted message holds `install`, `mv`, `cp`, or
  `tee`, and no `$(` or backtick;
- a command whose heredoc body or comment holds `cp a b` or `| tee x`;
- `cd <existing folder outside the root> && echo a > out.txt`;
- `W=<folder outside the root>; echo a > "$W/f"`;
- `echo a | tee ~/.cache/x.log`;
- `./bin/install-measure-skill --check`.

C2.2 Each of these stays refused:

- `echo a > src/x`, `cp a src/x`, and `cp a "src/b c"`;
- `bash -c "true; cp a src/x"`, `echo "$(cp a src/x)"`, and a `bash` heredoc
  that holds `cp a src/x`;
- `cd <root>/src && echo a > x`;
- `(cd /tmp && ls); echo a > src/x`;
- `cd /nonexistent; echo a > src/x`, and
  `cd /nonexistent && true; echo a > src/x`;
- `cd /tmp | cat; echo a > src/x`;
- `cd /tmp && true & echo a > src/x`;
- `W=/tmp echo a > "$W/src/x"`;
- `W=/tmp; W=<root>; echo a > "$W/src/x"`;
- `R=<root>; echo a > "$R/src/x"`;
- `echo a > "$PWD/src/x"`;
- `git push origin main > "$LOG" 2>&1`, with no value of `LOG` in the command;
- `echo a > "$HOME/.config/opencode/x"` and `echo a | tee ~/.config/x`.

C2.3 `scripts/check-parity.sh` of the OpenCode plugin prints `parity: ok`.

### What stays refused, though the write is safe

- A relative target with no `cd` of R4 joins the main checkout or the agent
  folder, also when the shell tool starts in a worktree. Use an absolute path.
- A path that only an unknown variable names, such as `$LOG` above.
- A commit message that a command substitution builds, when it holds one of
  these words.

### What stays accepted

- A program other than the shells of R1 can run quoted text. The guard does not
  read that text. The end-of-turn check reports the changed file.
- A real write to a product file with no `[~]` task stays refused.

## Item 3: the hourly job installs work that nobody pushed

`bin/install-measure-skill` uses `ref="main"`, and `--cron install` writes a
line with no `--ref`. On 2026-12-23 14:17 a merge with no test result and no
push went live.

### Criterion

C3.1 With `refs/remotes/origin/main`, `--cron install` writes a line that holds
`--ref origin/main`. It replaces the old line.

C3.2 Without that ref, the line stays as now.

C3.3 A run by hand with no `--ref` still reads `main`.

C3.4 `README.md` states the ref of the hourly job.

The tests use a `crontab` stub on `PATH`. They never change the real crontab.

After the merge, somebody must run `--cron install` one time. Until then the old
line stays.

### What stays accepted

- A pushed merge with no test result still installs.
- A repository with no `origin/main` installs local `main`.
- The job does not fetch. A push from another clone installs after a fetch.
- `--cron install` still ignores a `--ref` of the caller.

## Closed items

| Item | Result and evidence |
|---|---|
| Item 1: a merge of main asks for the reviews again, also for paths of other cards. | Not worth a fix. Of 11 merges of main into a card branch, 5 bring no path outside `measure/`, and 6 bring a card file. So no measured merge gets a saved run. The proposed rule also let two cases skip a needed review. Spec review run 17013, findings F1 to F3. |
| An untagged commit after the last commit or record counts for no card. | Not worth a fix. A scratch repository shows it for a file outside `- Paths:`. The next record commit of the card makes it count, and the workflow writes that record after the work. |
| No walk of the side line without a main ref, or after a squash, rebase, or fast-forward. | Not worth a fix. After these three there is no side line: the commits are on the first-parent line. A side line only raises a lane. |
| The span rule takes commits that other cards record. | Not worth a fix. It only widens a list. A narrower rule needs the text of another card to remove a file. |
| An older card of the same short name hides a dateless tag. | Not worth a fix. A scratch repository shows it. It needs two cards of one short name, and a folder commit after the work. This repository has no two such cards. |
| A short name such as `chore` takes each `chore:` subject. | Not reproducible. No card folder of this repository has a commit type as its short name. |
| `history_base` docstring against the track base (review B, N4). | Not reproducible. The text is correct for `history_base`. The docstring of `track_base` states its own refusal. |
| A first work commit with no card id before the card folder (review B, N5). | Not worth a fix. A scratch repository shows it. It needs work before the card exists. A fix needs a new edge rule that can take the work of other cards. |
| A name in a copied review result, before a force-add. | No task. Git ignores `measure/runs/`, and it tracks no file of that run folder. Keep that folder out of a force-add. |

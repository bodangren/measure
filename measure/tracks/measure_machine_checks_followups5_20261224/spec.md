# Follow-ups of the machine checks, fifth card

Source: the split of `measure_machine_checks_followups2_20261224` (PM item,
2026-12-24), two guard faults, and one run-cost fault (2026-12-24).

## Goal

Lower the model runs for each accepted card. Stop two refusals of a user step.
Stop an install of work that nobody pushed. Add no new refusal. Close each other
item with a reason and evidence.

## Terms

- The card files at head `H` are the paths that the card changed from its phase
  base to `H` (`scope_paths`).
- A main ref is a name in `MAINLINE_REFS`.
- An incoming parent is a parent of a merge commit after `H` that does not
  contain `H`, and that is on the first-parent line of a main ref.
- A counted path is a path that makes a passed result at `H` stale.

## Item 1: a merge of main asks for the reviews again

Measured at `9550552`, with the results and the history of this repository:

- Review A and Review B of the fourth card passed at `33aabc3`. After the merge
  of main, `card_changes` counts 7 paths. 1 of them is a card file.
- The final review follow-ups card audited `2694827`. After the merge of main at
  `4ec4902`, `card_changes` counts 16 paths. 4 of them are card files.

Cause: `card_changes` counts each path of `scope_paths(H, head)`. The commits of
other cards that touch the `- Paths:` line of the card are in that set.

### Criterion

C1.1 A path does not count when all of these are true:

1. It is not a card file at `H`.
2. It has the same content and mode at `head` and at an incoming parent.
3. No commit from `H` to `head` that names the card changes it.

The tests use a card with `- Paths: src` and a passed Review A at `H`. Another
card changes `src/other.py` on main. After a merge of main into the branch, the
role check of Review A passes. After a `--no-ff` merge of the branch into main,
it also passes.

C1.2 A sensitive path that only C1.1 removes does not add Review B.

C1.3 At final acceptance, a phase acceptance at `H` uses the same rule for a new
path of the range after `H`. It passes in the C1.1 case.

### What stays counted

Each of these stays refused, as now. Each one has a test.

- Main changes a card file, also when the merge has no conflict.
- A merge resolves a conflict, or a merge commit edits a file. The content then
  differs from the incoming parent.
- A commit that names the card changes the path, also when main holds the same
  content.
- A commit on the branch after `H` changes a path.
- A merged branch that is not on the main line changes a path.
- `--strict-binding`, no phase base, or no main ref: the rule does not apply.

### What stays accepted

- Both measured merges stay refused, because main changed card files. The list
  of paths becomes shorter. The rule saves a run only when main changed no card
  file.
- A file that the card reads and does not change can change on main. The project
  gates still run at HEAD. The review does not run again.
- A commit with no card id that somebody puts on main, and then merges into the
  branch, counts as work of main.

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

A target in a worktree with an absolute path is outside the root, and the guard
allows it now. So the report that the guard reads the plan of the main checkout
for a worktree comes from the same path fault.

### Criterion

The plan of the active track has no open task, and its marker is `[~]`.

C2.1 Each of these commands passes in all three adapters:

- a merge or commit command whose quoted message holds `install`, `mv`, `cp`, or
  `tee`;
- a command whose heredoc body or comment holds `cp a b` or `| tee x`;
- `cd <folder outside the root> && echo a > out.txt`;
- `W=<folder outside the root>; echo a > "$W/f"`;
- `git push origin main > "$LOG" 2>&1`, with no value of `LOG` in the command;
- `echo a | tee ~/.cache/x.log`;
- `./bin/install-measure-skill --check`.

C2.2 Each of these stays refused:

- `echo a > src/x` and `cp a src/x`;
- `cp a "src/b c"`;
- `cd <root>/src && echo a > x`;
- `R=<root>; echo a > "$R/src/x"`;
- `echo a | tee ~/.config/x`.

C2.3 `scripts/check-parity.sh` of the OpenCode plugin prints `parity: ok`.

### What stays accepted

- The guard does not check a target that it cannot resolve: an unknown variable,
  a command substitution, or a relative path after a `cd` that it cannot
  resolve. The end-of-turn check still reports a changed file of the main
  checkout.
- A copy command inside quoted text, such as `sh -c '...'`, is not read. The
  end-of-turn check reports its result.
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

## Closed at planning (2026-12-24, checked at `9550552`)

| Item | Result and evidence |
|---|---|
| An untagged commit after the last commit or record counts for no card. | Not worth a fix. A scratch repository shows it for a file outside `- Paths:`. The next record commit of the card makes it count, and the workflow writes that record after the work. |
| No walk of the side line without a main ref, or after a squash, rebase, or fast-forward. | Not worth a fix. After these three there is no side line: the commits are on the first-parent line. A side line only raises a lane. |
| The span rule takes commits that other cards record. | Not worth a fix. It only widens a list. A narrower rule needs the text of another card to remove a file. Item 1 covers the merged-main form. |
| An older card of the same short name hides a dateless tag. | Not worth a fix. A scratch repository shows it. It needs two cards of one short name, and a folder commit after the work. This repository has no two such cards. |
| A short name such as `chore` takes each `chore:` subject. | Not reproducible. No card folder of this repository has a commit type as its short name. |
| `history_base` docstring against the track base (review B, N4). | Not reproducible. The text is correct for `history_base`. The docstring of `track_base` states its own refusal. |
| A first work commit with no card id before the card folder (review B, N5). | Not worth a fix. A scratch repository shows it. It needs work before the card exists. A fix needs a new edge rule that can take the work of other cards. |
| A name in a copied review result, before a force-add. | No task. Git ignores `measure/runs/`, and it tracks no file of that run folder. Keep that folder out of a force-add. |

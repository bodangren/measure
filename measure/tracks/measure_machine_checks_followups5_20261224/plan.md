# Plan: Follow-ups of the machine checks, fifth card

Status: planned, created 2026-12-24.

- Paths: skills/measure-orchestrator, agents, plugins, mods, tests

Source: split of `measure_machine_checks_followups2_20261224` (PM item, 2026-12-24), and Task 1.4 (a guard fault seen in work on the fourth card). 10 items in 4 tasks.

## Phase 1: Follow-ups

- [ ] Task 1.1: Lane files: untagged commits, side lines, the span rule, dateless tags, and short names.
  - Lane files: an untagged commit after the last commit or record of a card counts for no card.
  - Lane files: there is no walk of the side line without a main or master ref, or after a squash, rebase, or fast-forward.
  - Lane files: the span rule takes commits that other cards record, so a list can be wide and a passed result can go stale. Fix it with no rule that lets the text of another card remove a file.
  - Lane files: with an older card of the same short name, the own dateless tag of a card drops when its folder is committed after that work.
  - Lane files: a card with a short name such as `chore` can still take each `chore:` subject.

- [ ] Task 1.2: The track base: the history_base docstring and the first work commit.
  - Review B at e59b55d, N4: the `history_base` docstring says an exact base takes a commit with no parent; the track base refuses it. Correct the docstring.
  - Review B at e59b55d, N5: a first work commit with no card id, before the commit that adds the card folder, stays outside each range.

- [ ] Task 1.3: The machine and the records: the hourly install job and the route name before a force-add.
  - The hourly install job installs local `main`, so a merge with no test result and no push can go live (2026-12-23 14:17). Test a merge in a worktree before `main` moves, or install pushed commits only.
  - Before any force-add: the copied review B result of the role-edit fold under `measure/runs/` (git-ignored) holds a route name. Keep it out of a force-add.

- [ ] Task 1.4: The guard reads a shell write path against the wrong folder.
  - Reported 2026-12-24, not yet reproduced on this card. The installed spawn and write guard reads a relative path and a variable path of a shell command against the main checkout, and it ignores `cd`. It refused writes inside a worktree, and the refusal named the task of another card.
  - Seen again on 2026-12-24: it refused a shell edit of two records in a worktree. It read the task state from the plan of the main checkout, not from the plan of the worktree.
  - Start at `shellWritePaths` in `plugins/opencode-measure-guard/src/core/guards.ts`. `mods/measure-guard/hooks/guards.ts` holds a function with the same name.


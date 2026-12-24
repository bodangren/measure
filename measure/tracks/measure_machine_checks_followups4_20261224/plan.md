# Plan: Follow-ups of the machine checks, fourth card

Status: planned, created 2026-12-24.

- Paths: skills/measure-orchestrator, agents, tests

Source: split of `measure_machine_checks_followups2_20261224` (PM item, 2026-12-24). 10 items in 2 tasks.

## Phase 1: Follow-ups

- [ ] Task 1.1: The result folder, remaining six notes: non-UTF-8 side files, unreadable results, and the small messages.
  - Review B round 2 N5: a side file that is not UTF-8 refuses the whole gate with exit 2, as on main.
  - Review B round 2 N6: measure_prereq.py:697 and 1093 still refuse close-on-green on any unreadable file of the acceptance role, also a list side file, as on main. The `unread_results` docstring says such a file is not a result, but the function returns it.
  - Review A round 2 N1: the standing return and a role that is not required print no warning for a truncated file. The installed code passes these cases in silence too, so nothing is lost.
  - Review B round 1 N7: `measure_flake.py` no longer prints "needs its own fix card" for a row with a wrong cell count. The line is advisory and no gate state changes.
  - Review B round 1 N8: `load_results` raises `UnicodeDecodeError` for a result that is not UTF-8. The base code did the same; the catch is `ValueError` wide.
  - Review B round 1 N9: the gate-script message prints a file name raw, so a name with a line break can add an output line.

- [ ] Task 1.2: The role text: the exclusion-list size, dsh.md, --tag, and the anti-pattern catalog naming scheme.
  - Role edits, review B F1 (run 15876), also review A F3: no file states the typical size of the exclusion list.
  - Role edits, review A F2: `references/dsh.md` no longer says that `subagent_fork` is untested.
  - Role edits, review A F4: the orchestrator prompt no longer says that the PM report counts accepted tasks by `--tag`.
  - Role edits, review A F5: no text states the naming scheme of the anti-pattern catalog entries.

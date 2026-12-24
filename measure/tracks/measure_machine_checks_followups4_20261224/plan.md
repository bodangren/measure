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

- [ ] Task 1.3: Nonblocking review notes of `measure_machine_checks_followups3_20261224` (Task 1.1 there).
  - Review A N3 (at `d3b529f`): `load_results` refuses each `.json` name that is not UTF-8, also a duel or notes file that the spec keeps accepted. Refuse only a review file that names HEAD, or state the wider rule in the spec.
  - Review A N4 (at `d3b529f`, from the code): `load_results` can raise `RepoError`, and only `main` of `measure_prereq.py` catches it. The light closeout, `lane`, and `acceptance_baselines` then end with a traceback and no pass.
  - Review B F1 (at `27943b0`): the refusal compares only the head under check. A broken file that names the audited product head does not stop the pass after a records-only commit. The spec accepts a different head: fix it or accept it.
  - Review B F3 (at `27943b0`): the last output line escapes only CR and LF. Escape each line separator of a file name. The exit code does not change.

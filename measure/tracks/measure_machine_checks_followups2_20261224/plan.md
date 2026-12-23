# Follow-ups of the machine checks, second card

Source: the items that measure_machine_checks_followups_20261223 kept open on
2026-12-24. That card closes without them, so each one is a line here.

## Phase 1: Follow-ups [phase_base_sha: 2d09055]

- Paths: skills/measure-orchestrator, agents, tests, measure/tracks/measure_machine_checks_followups2_20261224

### Close-on-green

- [ ] Close-on-green limit, closeout: closeout accepts any passing final-acceptance record and does not check the commit that it covers.
  - A check was tried and removed on 2026-12-24: it read every second path, and with correct parsing it still refused 33 of 107 past closeouts. After the archive, `run the final acceptance again` has no path, because measure_prereq.py reads only measure/tracks/<track>.
- [ ] Close-on-green limit, exclusions: an exclusion inside a wrapper script, through another variable, or cut by hand from a gate that only the environment gives is not seen.
- [ ] Close-on-green limit, gate scripts: a script name that a variable or a glob builds is not seen.
- [ ] Close-on-green limit, findings: a blocking finding that only names a listed gate counts as a machine check.
- [ ] Flake rule reach: the adversarial role gate and the final-acceptance lint and checks reruns have no flake rule.

### The result folder

- [ ] Item 15, Close-on-green N2: a verdict line for a dead result link needs every reader of the result files to agree. The round-2 line covered run() only, so closeout still met a dead link with a traceback. A line in one reader is no fix, so the change was reverted and a dead link behaves as the installed code does.
- [ ] Review B round 2 N1: a broken result named for HEAD, also one with `status: fail`, does not stop a readable pass. To tighten, refuse when the unreadable name holds the short sha of HEAD.
- [ ] Review B round 2 N2: the warning is only in the warnings list of the JSON; no plain line shows it, and no role text or SKILL.md names warnings.
- [ ] Review B round 2 N3: a standing pass returns before the warning, so an unreadable file beside it is not named. The comment at measure_prereq.py:507 says "never a silent drop".
- [ ] Review B round 2 N4: a dangling link at a result name ended with a traceback on main. The round-2 fix refuses with a PREREQ line; this line records the choice.
- [ ] Review B round 2 N5: a side file that is not UTF-8 refuses the whole gate with exit 2, as on main.
- [ ] Review B round 2 N6: measure_prereq.py:697 and 1093 still refuse close-on-green on any unreadable file of the acceptance role, also a list side file, as on main. The `unread_results` docstring says such a file is not a result, but the function returns it.
- [ ] Review A round 2 N1: the standing return and a role that is not required print no warning for a truncated file. The installed code passes these cases in silence too, so nothing is lost.
- [ ] Review B round 1 N7: `measure_flake.py` no longer prints "needs its own fix card" for a row with a wrong cell count. The line is advisory and no gate state changes.
- [ ] Review B round 1 N8: `load_results` raises `UnicodeDecodeError` for a result that is not UTF-8. The base code did the same; the catch is `ValueError` wide.
- [ ] Review B round 1 N9: the gate-script message prints a file name raw, so a name with a line break can add an output line.

### The role text

- [ ] Role edits, review B F1 (run 15876), also review A F3: no file states the typical size of the exclusion list.
- [ ] Role edits, review A F2: `references/dsh.md` no longer says that `subagent_fork` is untested.
- [ ] Role edits, review A F4: the orchestrator prompt no longer says that the PM report counts accepted tasks by `--tag`.
- [ ] Role edits, review A F5: no text states the naming scheme of the anti-pattern catalog entries.

### The lane files

- [ ] Lane files: an untagged commit after the last commit or record of a card counts for no card.
- [ ] Lane files: there is no walk of the side line without a main or master ref, or after a squash, rebase, or fast-forward.
- [ ] Lane files: the span rule takes commits that other cards record, so a list can be wide and a passed result can go stale. Fix it with no rule that lets the text of another card remove a file.
- [ ] Lane files: with an older card of the same short name, the own dateless tag of a card drops when its folder is committed after that work.
- [ ] Lane files: a card with a short name such as `chore` can still take each `chore:` subject.
- [ ] Review B at e59b55d, N4: the `history_base` docstring says an exact base takes a commit with no parent; the track base refuses it. Correct the docstring.
- [ ] Review B at e59b55d, N5: a first work commit with no card id, before the commit that adds the card folder, stays outside each range.

### The machine and the records

- [ ] The hourly install job installs local `main`, so a merge with no test result and no push can go live (2026-12-23 14:17). Test a merge in a worktree before `main` moves, or install pushed commits only.
- [ ] Before any force-add: the copied review B result of the role-edit fold under `measure/runs/` (git-ignored) holds a route name. Keep it out of a force-add.

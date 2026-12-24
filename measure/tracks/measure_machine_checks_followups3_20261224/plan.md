# Plan: Follow-ups of the machine checks, third card

Status: planned, created 2026-12-24.

- Paths: skills/measure-orchestrator, agents, tests

Source: split of `measure_machine_checks_followups2_20261224` (PM item, 2026-12-24). 10 items in 2 tasks.

## Phase 1: Follow-ups

- [ ] Task 1.1: Close-on-green limits and the flake rule reach.
  - Close-on-green limit, closeout: closeout accepts any passing final-acceptance record and does not check the commit that it covers.
    - A check was tried and removed on 2026-12-24: it read every second path, and with correct parsing it still refused 33 of 107 past closeouts. After the archive, `run the final acceptance again` has no path, because measure_prereq.py reads only measure/tracks/<track>.
  - Close-on-green limit, exclusions: an exclusion inside a wrapper script, through another variable, or cut by hand from a gate that only the environment gives is not seen.
  - Close-on-green limit, gate scripts: a script name that a variable or a glob builds is not seen.
  - Close-on-green limit, findings: a blocking finding that only names a listed gate counts as a machine check.
  - Flake rule reach: the adversarial role gate and the final-acceptance lint and checks reruns have no flake rule.

- [ ] Task 1.2: The result folder, first five notes: the dead result link, the broken result named for HEAD, and the warnings.
  - Item 15, Close-on-green N2: a verdict line for a dead result link needs every reader of the result files to agree. The round-2 line covered run() only, so closeout still met a dead link with a traceback. A line in one reader is no fix, so the change was reverted and a dead link behaves as the installed code does.
  - Review B round 2 N1: a broken result named for HEAD, also one with `status: fail`, does not stop a readable pass. To tighten, refuse when the unreadable name holds the short sha of HEAD.
  - Review B round 2 N2: the warning is only in the warnings list of the JSON; no plain line shows it, and no role text or SKILL.md names warnings.
  - Review B round 2 N3: a standing pass returns before the warning, so an unreadable file beside it is not named. The comment at measure_prereq.py:507 says "never a silent drop".
  - Review B round 2 N4: a dangling link at a result name ended with a traceback on main. A verdict line was tried and reverted; a dead link behaves as the installed code does, so the revert is the present state.

- [ ] Task 1.3: After two branches each make a valid close receipt and merge, `--close-on-green` refuses the second and asks to run the acceptance again (review A F2 at `797c2ae`). It needs two close receipts from two branches, the gate fails on the safe side, and running the acceptance completes the step. Carried by the Round limit.

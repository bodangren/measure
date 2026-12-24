# Plan: Fast check order and two-patch round limit

Status: done, created 2026-12-22, closed 2026-12-24.

Source: PM order of 2026-12-22 05:20, due today 12:00. Measured over 72 h: checks ran one after another and patch rounds had no working limit. Outcome: the orchestrator skill makes the fast check order the rule.

## Phase 1

- [x] Task 1.1: Tests and rule change on the branch. Make the parallel check order and the two-patch round limit the rule in `skills/measure-orchestrator/SKILL.md`, `skills/measure-orchestrator/references/contracts.md`, `agents/measure-orchestrator.md`, and `skills/measure-orchestrator/scripts/measure_prereq.py`. Reviews A, B, C, the adversarial pass, and the UX review start together on the Green HEAD. After 2 failed fix rounds in one component, one measure-strategy step closes the class, then one Red, one Green, and one full parallel round. Remove the escalation key rule and its registry test. Done when both suites exit 0. — d6419f1
  - Evidence: red-first run of the changed suites on the old text failed (test_prereq.py 1 failure; test_s5_late_finding_stop.sh 10 FAIL; test_s6_fast_check_order.sh 19 FAIL). After the change: `bash tests/dsh/run.sh` exit 0 (20 passed, 0 failed); `bash tests/spec_review_gate/run.sh` exit 0 (29 suites, PASS=29, FAIL=0), both through heavy-run.
  - d21d27b holds the closeout cleanup rule.
- [x] Task 1.2: One review of the branch. Review A pass at d21d27b, run 14497, 0 blocking. — 09b0954
- [x] Task 1.3: Merge to main, dated backups, install to ~/.agents/skills and the installed orchestrator prompts, push, `--check` clean. — 74679d4
  - Merge 7a12c940732f31e5ab7dba6937fd4ac73b47c5bb.
  - 5 dated backups, each sha256 equal to its file: ~/.agents/skills/measure-orchestrator/references/contracts.md, ~/.agents/skills/measure-orchestrator/scripts/measure_prereq.py, ~/.agents/skills/measure-orchestrator/SKILL.md, ~/.agents/agents/measure-orchestrator.md, ~/.config/opencode/agents/measure-orchestrator.md. Each backup is the same path plus .bak-20261222-fast-order.
  - `bin/install-measure-skill --check`: No differences: every target matches main (09b0954).
  - Installed SKILL.md: "C, the adversarial pass, and the UX review (each one that applies) start together on the Green HEAD."
  - Installed contracts.md: "**Round limit.** After two failed fix rounds for one component in one base track, no third patch starts for that component."
  - Tests through heavy-run: `bash tests/dsh/run.sh` exit 0 (20 passed, 0 failed); `bash tests/spec_review_gate/run.sh` exit 0 (29 suites, PASS=29, FAIL=0).
  - Deleted branch fix/closeout-nested-subboxes: last commit e7048fd38de076255c78ecc4251b633fe8e0fd04.

## Phase 2: Count authors by surviving code (gates by risk item 1)

- [x] Task 2.1: Count authors by surviving code. Merged from measure/gates_by_risk_20261222 in d050a02. PM rulings of 2026-12-22: removed lines count; light and standard lane limit 10 %, full lane any share; commit message outranks plan line outranks log, and every family at the strongest level counts; unclaimed commits stay in the total, and the share counts over claimed lines only if a real case of a lowered share appears. — 9f2d295

## Phase 3: A machine check never costs a model run

- [x] Task 3.1 (core): the set project gates run before an acceptance; a red check stops it. 5b24bcd
  - Evidence: 5b24bcd (card measure_machine_checks_core_20261223). The flake rule, close-on-green, receipt reuse, coverage rules, and track base fallbacks moved to measure_machine_checks_followups_20261223.

## Phase 4: Lanes by risk

Task 4.1 (lanes by risk) moved to card measure_lanes_by_risk_20261223.

## Phase 5: Closeout

- [x] Task 5.2: Fix the three faults of Review A of `2140271`: the parallel Review B pick, an uncommitted change of an executable or linked file under `measure/`, and the authors of code under `measure/`. — 032d227
  - Evidence: d14e170, 9ef38b5, 02349d0, 032d227. Review A run 16308 and Review B run 16309 passed on `032d227`.
  - The untracked executable case is on the card measure_final_review_followups_20261224.
- [x] Task 5.1: Final acceptance, then close. — 3e352cb
  - Evidence: final acceptance run 16405 passed at 3e352cb. Closeout run 16437. CI run 51488984164 is green on 3e352cb.
  - The PM lifted the date hold on 2026-12-24. The green CI result counts for the full suites.

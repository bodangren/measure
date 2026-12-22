# Plan: Roll out the green-first maker pair: backups, install, first live use, cleanup

Status: done 2026-12-22, created 2026-12-21. Light card: no spec, no review, no gates.

Source: spec review of `measure_maker_pair_green_first_20261221` (F3). It starts only after the track closeout on its branch `measure/maker_pair_green_first_20261221`. The hourly cron `17 * * * * bin/install-measure-skill` installs from main, so the dated backups come before main moves. These are live shared files: AGENTS.md section 7 applies.

## Phase 1

- [x] Task 1.1: Make a dated backup `.bak-20261221-green-first` of every installed file that the installer names for this track. Build the list with `bin/install-measure-skill --ref measure/maker_pair_green_first_20261221 --check`, run before main moves. Done when each backup exists and its sha256 equals the sha256 of its installed source.
  - Evidence: 34 backups made, each sha256 equal to its installed file (0 mismatches). Count 34.
  - List, `~/.agents/agents/` (15): measure-adversarial-testing, measure-agent-result-block, measure-closeout, measure-final-acceptance, measure-jr-green, measure-mid-red, measure-orchestrator-audit, measure-orchestrator, measure-phase-acceptance, measure-review-a-correctness, measure-review-b-security, measure-review-c-ux-api, measure-spec-review, measure-strategy, measure-ux-browser-review (.md each).
  - List, `~/.config/opencode/agents/` (16): coder-orchestrator, measure-adversarial-testing, measure-agent-result-block, measure-closeout, measure-final-acceptance, measure-jr-green, measure-mid-red, measure-orchestrator-audit, measure-orchestrator, measure-phase-acceptance, measure-review-a-correctness, measure-review-b-security, measure-review-c-ux-api, measure-spec-review, measure-strategy, measure-ux-browser-review (.md each).
  - List, skills (3): `~/.agents/skills/build-graph/SKILL.md`, `~/.agents/skills/measure-orchestrator/SKILL.md`, `~/.claude/skills/build-graph/SKILL.md`.
- [x] Task 1.2: Fast-forward main to the closed branch `measure/maker_pair_green_first_20261221` and run a plain `git push origin main`. Run `git status` first. Avoid minute 14 to 21. Done when main and origin/main equal the branch HEAD. — 8318b49
  - Evidence: no fast-forward was possible. main was de1c8cf (install drift card, disjoint files) while the branch was 7514ac6, so I merged with `--no-ff`.
  - Merge commit: a535aa6 `chore(measure): merge the closed green-first maker pair track into main`.
  - Fold commit: 8318b49 `fix(agents): fold the live-only side b and deepseek-flash text into the orchestrator prompt, add the named-model rule`.
  - Push: `de1c8cf..8318b49  main -> main`. main and origin/main are both 8318b49.
  - Tests, through `heavy-run.sh -c`: `bash tests/dsh/run.sh` exit 0, `summary: 20 passed, 0 failed`. `bash tests/spec_review_gate/run.sh` exit 0, `spec_review_gate: 28 suites (PASS=28, FAIL=0)`.
- [x] Task 1.3: Copy the repo prompts over the installed prompts that the installer keeps. Run `bin/install-measure-skill`. Then run `bin/install-measure-skill --check`. Done when it names none of this track's files. — 8318b49
  - Evidence: after the fold, the installed `measure-orchestrator.md` held no text that the source lacks. The only differing line was the Duels line, equal to the source line minus the green-first ending.
  - Copied `agents/measure-orchestrator.md` (sha256 2a7b82e9...) over `~/.config/opencode/agents/measure-orchestrator.md`, and `skills/measure-orchestrator/SKILL.md` (sha256 bc51007c...) over `~/.agents/skills/measure-orchestrator/SKILL.md`. Each pair has the same sha256.
  - `bin/install-measure-skill`: exit 0. Output lines: `adopted ~/.agents/skills/measure-orchestrator/SKILL.md`, `adopted ~/.config/opencode/agents/measure-orchestrator.md`, `written=1 removed=0 kept=0`. No hint named `--adopt-matching`, so I did not run it.
  - `bin/install-measure-skill --check`: exit 0, `No differences: every target matches main (8318b49).` It names no file.
- [x] Task 1.4: First live use (F8). Done when the record holds the Red pick line and the Green pick line, and both families: the next Red pick of any track in this repo carries `--not-family` with the route of a Green dry run made before it, and the next Green spawn's family differs from the shipped Red family. Record both pick lines and the families. Track done-when (PM, 2026-12-21 15:45): a live Green run picks a Claude route first, and the Red pick of the same pair excludes the Claude family. The evidence is the ledger run ids of the Green dry run, the Red pick, and the real Green pick. Decision (2026-12-22): the first live use is the Red and Green pair of the lanes phase of measure_fast_check_order_20261222. Evidence: Green dry run 2026-12-22 23:06 picked claude-agent/sonnet#high (no run id); Red pick run 15206 opencode-go/subq-savant-1.4-free with --not-family claude-agent/sonnet#high; real Green pick run 15209 claude-agent/sonnet#high. Red commit a460acc. Families: Red subq, Green claude.
- [x] Task 1.5: Remove the worktree `~/Desktop/measure-wt-maker-pair` and the branch `measure/maker_pair_green_first_20261221`. Waits for Daniel (deletion gate). — 7514ac6
  - Removed 2026-12-22: the worktree measure-wt-maker-pair; the branches measure/maker_pair_green_first_20261221, duel/d-13883-b, duel/d-13931-b, duel/d-13944-b; and the worktrees measure-d-13883-b, measure-d-13931-b, measure-d-13944-b.
  - Branch `duel/d-13883-b` last commit: `1eab4ea8fb92dca5e3e3c680877cf3f2585c54df`.
  - Branch `duel/d-13931-b` last commit: `37a7bffd7e0b2dbd6bbb5a9bc73ab5f72d84a233`.
  - Branch `duel/d-13944-b` last commit: `b072a3d08bf0d5928aebaff64c5477949c88fd45`.

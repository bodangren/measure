# Plan: Trial routes run as duel side b

Status: in progress, created 2026-12-20 (PM assignment).

Lane: standard Measure lane. The orchestrator decides at pickup if Review B applies. The change touches a guard, so a security-minded review of the fail-closed rule is likely.

## Phase 1: Trial side b

- [~] Task 1.1: Create the track (this commit).
- [ ] Task 1.2: Red: failing tests for FR-1 (the PM test file `plugins/opencode-measure-guard/tests/trial-side-b.test.ts` is input) and for FR-5 (`bin/install-targets.tsv` installs `coder-orchestrator.md`).
- [ ] Task 1.3: Green: guard implementation in both copies (FR-1, FR-2).
- [ ] Task 1.4: Green: prompts and install targets (FR-3, FR-4, FR-5).
- [ ] Task 1.5: Install with dated backups after final acceptance (FR-6).
- [ ] Task 1.6: Smoke on an open trial duel (FR-7).
- [ ] Task 1.7: Clean up the worktree and the branch; PM handoff for advantage-pr (FR-8).
- [ ] Task 1.8: Closeout and push.

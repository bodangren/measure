# Spec: Board names the next ready card

Track: measure_status_next_ready_20261219. Type: feature. Status: funded 2026-12-19; Phase 1 accepted at 3c5a6ee by runs 12573 and 12579. Source: PM assignment for Daniel, 2026-12-19.

## Problem

Daniel opens the Measure board to find the next product item that somebody can do now. A standing card can wait for a handoff while a different card is ready. The board does not name the ready card.

Fixture (reading-advantage-monorepo, 2026-12-19):

- `www_reel_posts_20261217` (registry `[~]`, standing). Tasks 1 and 2 are `[x]`. Task 3 waits for the next PM handoff.
- `www_blended_levels_20261218` (registry `[ ]`). Task 1 is `[ ]` and needs no input.

## Existing capabilities (checked 2026-12-19 at e1e5ece)

- A `[b]` task with a non-gate owner, for example `deferred:advantage-pr`, gives Waits for PM (`extensions/measure-status/src/board.ts:327-328`). The wait state exists.
- A `[ ]` task gives Next in line (`board.ts:342-345`). The ready state exists.
- `buildBoard` keeps the registry order of the cards (`board.ts:349-352`). The registry order is the priority order (global AGENTS.md, section 5).

## Gap: the first missing behavior

1. No line names one next ready card. The section header shows the repo id and the column counts only (`render.ts:199-231`, README "The board").
2. A column sorts its cards by file time, newest first (`board.ts:357-363`, `columnView`). The registry order is lost. In the fixture, `primary_local_demo_content_20261219` (plan time 2026-12-19 07:34) sorts above `www_blended_levels_20261218` (plan time 2026-12-18 16:20). The registry lists Blended first.

This track closes gap 1. Gap 2 is a later candidate (see plan.md).

## Evidence outside this repo (for the PM)

- The reel plan writes the wait as an indented `deferred:advantage-pr` line under the `[x]` task 1 (plan.md line 16). The open task 3 is `[~] Daily routine` (line 21). The board reads the card as `Running: Task: Daily routine: …` in In progress.
- The fix is one plan line in reading-advantage-monorepo: task 3 is `[b]` with `deferred:advantage-pr` while it waits, and `[~]` while a post is in work. The owner is the reading-advantage-monorepo session, through the PM.
- This track does not depend on that fix. FR-1 names the ready card in both cases.
- The omission is not in advantage-pr. Daniel's board is the measure-status extension of this repo.

## Functional Requirements

- **FR-1 (next ready card).** For each repo board, the next ready card is the first card in registry order that meets all of these conditions: the registry names it; its state is `next`; it is not shelved; it has a current task. A card that the registry does not name never counts.
- **FR-2 (header line).** The section header shows one line under the repo id and the counts: `Next ready: <track title> · <task label>`. The task label is `taskLabel` of the current task (140 characters, then `…`). The line shows when the section is closed. With no next ready card, the line reads `Next ready: none`.
- **FR-3 (no other change).** The columns, states, reasons, sort order, counts, rail badge, and comment flow do not change. The line is plain text. It has no button and sends no message.
- **FR-4 (README).** The README section "The board" states the FR-1 rule and the FR-2 line in plain words.

## Non-Functional Requirements

- **NFR-1.** `nextReady` is a pure function in `board.ts` with no SDK import and no DOM access (`source.test.ts`).
- **NFR-2.** The board reads no new file. The line takes its colours from the `--oc-*` variables. A long title wraps, and the page does not scroll sideways at 390, 980, or 1280 px.
- **NFR-3.** `panel/main.js` and `service/main.js` are rebuilt and committed with their source.

## Out of Scope

- The column sort order (gap 2), the status band, and the rail badge.
- Any new process, report, gate, timer, shared tool, or role.
- Any change in another repo.

## Acceptance Example

Given a registry with these three entries, in this order:

1. `[~] WWW Reel Posts (standing)`. Plan: `[x]`, `[x]`, then `[b] Task: Daily routine: repeat for each weekday reel the PM sends` with `deferred:advantage-pr`.
2. `[ ] WWW Blended Learning Levels (light card)`. Plan: `[ ] Task: Decide and fix the level list of the blended-learning page so no MISSING_MESSAGE is logged in en and th; record the commit sha and a server log check.`
3. `[ ] Primary Local Demo Content (light card)`. Plan: one `[ ]` task. Its files are newer than the files of entry 2.

When the board loads, then:

- The reel card is in Waits for PM. Its reason starts with `Waits for PM: Task: Daily routine`.
- The Blended card is in Planned with `Next in line: Task: Decide and fix …`.
- The header line reads `Next ready: WWW Blended Learning Levels (light card) · Task: Decide and fix the level list of the blended-learning page so no MISSING_MESSAGE is logged in en and th; record the commit sha and a s…`.

Variant A: the reel task 3 is `[~]` (the file of 2026-12-19). The reel card shows Running. The header line is the same.

Variant B: entry 2 is `[x]`. The header line names Primary Local Demo Content.

Variant C: no entry meets FR-1. The header line reads `Next ready: none`.
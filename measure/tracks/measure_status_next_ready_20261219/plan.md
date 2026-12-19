# Plan: Board names the next ready card

Status: planned, not funded. Planning only (PM 2026-12-19). No code before funding.

Lane: standard Measure lane. The orchestrator decides at pickup if Review B applies. The change has no login, no data, no route, and no security scope.

## Phase 1: Next ready line

- [ ] Task 1.1 (Red): Add failing tests for `nextReady(board)` in `extensions/measure-status/src/board.test.ts`. Cover the spec acceptance example and variants A, B, and C. Cover each excluded card: shelved, Done, Waits for PM, Waits for Daniel, no plan, and not in the registry.
- [ ] Task 1.2 (Red): Add failing render tests in `extensions/measure-status/src/render.test.ts`. The header shows the FR-2 line on a closed and on an open section. The line shows `Next ready: none` with no ready card. The title and the task text are HTML-escaped. The line has no button and no `data-action`.
- [ ] Task 1.3 (Green): Implement `nextReady` in `board.ts` and the header line in `render.ts`. Add the line style to `styles.ts` with `--oc-*` variables only.
- [ ] Task 1.4 (Green): Update the README section "The board" (FR-4). Rebuild `panel/main.js` and `service/main.js` with the README Build commands, and commit them with their source.
- [ ] Task 1.5: Look check of the panel at 390, 980, and 1280 px. The reading-advantage-monorepo header names the card that FR-1 selects, and the page does not scroll sideways. Evidence: the screenshot paths and the line text.

## Later candidate (not in this track)

- Sort Planned and In progress by registry order in place of file time (`board.ts:357-363`). Decide after Phase 1.
# Plan: Board names the next ready card

Status: planned, not funded. Planning only (PM 2026-12-19). No code before funding.

Lane: standard Measure lane. The orchestrator decides at pickup if Review B applies. The change has no login, no data, no route, and no security scope.

## Phase 1: Next ready line

- [x] Task 1.1 (Red): Add failing tests for `nextReady(board)` in `extensions/measure-status/src/board.test.ts`. Cover the spec acceptance example and variants A, B, and C. Cover each excluded card: shelved, Done, Waits for PM, Waits for Daniel, no plan, and not in the registry. — 3b36d8b
  Evidence: `cd extensions/measure-status && bunx vitest run src/board.test.ts src/render.test.ts src/source.test.ts` exits 1 at 72e9ce1→3b36d8b. Run 2 in `measure/runs/measure_status_next_ready_20261219/mid-red-72e9ce1.log`: `Tests 19 failed | 92 passed (111)`. All 12 new board tests fail with `TypeError: nextReady is not a function` (the export is missing). The 90 baseline tests still pass.
- [x] Task 1.2 (Red): Add failing render tests in `extensions/measure-status/src/render.test.ts`. The header shows the FR-2 line on a closed and on an open section. The line shows `Next ready: none` with no ready card. The title and the task text are HTML-escaped. The line has no button and no `data-action`. — 3b36d8b
  Evidence: same command and log run. 7 new render tests fail: the FR-2 line is missing from the section header (closed, open, and `none`), `class="next-ready"` is missing, the escaped line is missing, the 140+`…` label line is missing, and `BOARD_CSS` has no `.mb .next-ready` rule. 2 new F2 guard tests pass now (a loading and an error section show no `Next ready:` line) and stay as regression guards. `source.test.ts` stays green (90 baseline tests unchanged and passing).
- [x] Task 1.3 (Green): Implement `nextReady` in `board.ts` and the header line in `render.ts`. Add the line style to `styles.ts` with `--oc-*` variables only. — 0bbaf4a
  Evidence: targeted `cd extensions/measure-status && bunx vitest run src/board.test.ts src/render.test.ts src/source.test.ts` exits 1 before implementation (`Tests 19 failed | 92 passed (111)`) and exits 0 after (`Tests 111 passed (111)`). Full gate `cd extensions/measure-status && bunx tsc -p . --noEmit && bunx vitest run` via heavy-run.sh exits 0 (`Test Files 25 passed`, `Tests 467 passed`) at 1bf3e73→0bbaf4a. Run log `measure/runs/measure_status_next_ready_20261219/jr-green-1bf3e73.log`.
- [x] Task 1.4 (Green): Update the README section "The board" (FR-4). Rebuild `panel/main.js` and `service/main.js` with the README Build commands, and commit them with their source. — 0bbaf4a
  Evidence: the four README fixed-string greps in "The board" exit 0 (`Next ready: <track title> · <task label>`, `Next ready: none`, `registry order`, `current task`). The two README Build commands exit 0; `grep -Fq 'Next ready:' extensions/measure-status/panel/main.js` exits 0. `git diff --exit-code -- extensions/measure-status/service/main.js` exits 0 (no diff, F4). Source and bundle committed together in 0bbaf4a.
- [~] Task 1.5: Look check of the panel at 390, 980, and 1280 px. The reading-advantage-monorepo header names the card that FR-1 selects, and the page does not scroll sideways. Evidence: the screenshot paths and the line text.
- [x] Task 1.6: Adversarial testing: commit the adversarial suite for the next ready line in `extensions/measure-status/src/adversarial-next-ready.test.ts`. — 0a077d8
  Evidence: adversarial role (run 12517) committed the suite unchanged from its checked draft (sha256 7ac917c4…); `bunx vitest run src/adversarial-next-ready.test.ts` 96 passed; full `bunx tsc -p . --noEmit && bunx vitest run` exit 0 (26 files, 563 tests); 23/23 mutants killed; 0 blocking, Nits F1-F3. Result: `measure/runs/measure_status_next_ready_20261219/adversarial-59c51d1.json`.

## Later candidate (not in this track)

- Sort Planned and In progress by registry order in place of file time (`board.ts:357-363`). Decide after Phase 1.
# Test Strategy: Board names the next ready card

Track: `measure_status_next_ready_20261219`. Spec: [spec.md](./spec.md). Plan: [plan.md](./plan.md).
Phase covered: Phase 1, "Next ready line" (P1). Role base: `ab06d79` (pre-strategy; never the `phase_base_sha`).

This strategy settles the five spec-review Nits (F1, F2, F3, F4, F5) for Red and Green. F3 is an external fixture drift note; the acceptance example in `spec.md` is self-contained and is the fixture for this track.

## 1. Decisions for Red and Green

| Finding | Decision |
| --- | --- |
| F2 (loading and error headers) | The `Next ready:` line shows in the header of a **ready** repo board only. A loading or error section header keeps its current markup and shows no `Next ready:` text. A ready section shows the line with the section closed or open, and shows `Next ready: none` when no card qualifies. |
| F5 (`nextReady` shape) | Export `nextReady(board: RepoBoard)` from `extensions/measure-status/src/board.ts` with return type `Card` or `null`. It returns the first card of `board.cards` (registry order) with `registered === true`, `state === 'next'`, `position !== null`, and `taskText !== null`; otherwise `null`. |
| F1 (shelved check) | A shelved card has `state: 'next'`, `position: null`, and `taskText: null` (`board.ts:237-252`). The `position !== null && taskText !== null` condition excludes it. A board test still covers a shelved card so the defense is falsifiable. |
| F4 (bundle rebuild) | Rebuild both bundles with the README Build commands and commit both files with their source (NFR-3). Only `panel/main.js` is expected to change. `service/main.js` is rebuilt and may show no diff; do not fail the gate or hand-edit it for an empty diff. |
| F3 (external fixture drift) | Do not depend on the live reading-advantage-monorepo for the unit tests. Task 1.5 looks at that repo for the browser check; the board rule is proven with the invented fixtures and the self-contained acceptance example. |

## 2. Environment facts and verified commands

Measured at the role base (`ab06d79`), before the strategy commit:

- `extensions/measure-status/package.json` names vitest `5.1.1`, typescript `7.0.2`, and the SDK. `tsconfig.json` exists and includes `src`, `panel`, `preview`, and `service`.
- `extensions/measure-status/node_modules/.bin` holds `vitest`, `tsc`, `esbuild`, and `openchamber-guest-bundle`.
- `extensions/measure-status/README.md` Test section pins `bunx tsc -p . --noEmit` and `bunx vitest run` (lines 281-289). The Build section pins the two bundle commands (lines 258-269).
- Targeted baseline run before any Red test: `cd extensions/measure-status && bunx vitest run src/board.test.ts src/render.test.ts src/source.test.ts` printed 3 files passed, 90 tests passed.
- `measure/gates.json` RED and GREEN commands do not name this extension. Name the commands in this file explicitly and set `RED_TEST_COMMAND` / `GREEN_TEST_COMMAND` for this track when the orchestrator requires them.

## 3. Phase 1: Next ready line (P1)

Risk class: **low**. The phase adds a pure helper, one plain header text line, one CSS rule, one README section edit, and rebuilt bundles. It adds no login, data, route, secret, network call, message, or file read. The residual risks are a wrong card name, a stale panel bundle, and header wrapping at narrow width.

### 3.1 Targeted Red command

Run from the repository root:

```bash
cd extensions/measure-status && bunx vitest run src/board.test.ts src/render.test.ts src/source.test.ts
```

This command runs the targeted files for Task 1.1 (`board.test.ts`), Task 1.2 (`render.test.ts`), and the purity guard (`source.test.ts`). The full aggregate suite stays intentionally red during the Red tasks (section 3.6).

Trace of tests the targeted command must include:

- **Task 1.1, `board.test.ts`:**
  - Acceptance example from `spec.md`: three entries in registry order; `nextReady(board)` returns entry 2 with title `WWW Blended Learning Levels (light card)` and the `taskLabel` of its task (`Task: Decide and fix …` truncated at 140 characters plus `…`).
  - Variant A: entry 1 task 3 is `[~]`; the card is running, and `nextReady(board)` still returns entry 2.
  - Variant B: entry 2 is `[x]`; `nextReady(board)` returns entry 3 (`Primary Local Demo Content`).
  - Variant C: no entry qualifies; `nextReady(board)` is `null` (assert `toBeNull()`, matching F5's `Card` or `null` return).
  - Excluded cards each fail to win: shelved card, Done card (`[x]` marker and `archive/` folder), Waits for PM card (`[b]` task with a non-gate owner and registry marker `[b]`), Waits for Daniel card (`[b]` gate owner with a Task id), card with no plan (`{ kind: 'missing' }` or `{ kind: 'unreadable' }`), and card not in the registry (`registered === false`).
  - Registry order beats column time order: entry 3 has a newer `lastChange` than entry 2; `nextReady` returns entry 2. `columnView` output and sort order stay unchanged (FR-3).
  - Current-task predicate: a `state: 'next'` card with `position === null` or `taskText === null` does not qualify. A shelved card with a done task fixture proves the F1 exclusion.
- **Task 1.2, `render.test.ts`:**
  - Ready section, closed and open: header contains the exact line `Next ready: WWW Blended Learning Levels (light card) · Task: Decide and fix …` from the acceptance example. Compare the exact task label with `taskLabel` output, not a substring of a digit.
  - Ready section with no qualifying card: header contains `Next ready: none`.
  - F2: a loading section and an error section (`code: 'NOT_GRANTED'` and another error code) contain no `Next ready:` line.
  - HTML escape of the new line: hostile title `<img src=x onerror=alert(1)>` and hostile task text `"><script>alert(1)</script>` render escaped (`&lt;img`, `&quot;&gt;&lt;script&gt;`) and no raw `<img` or `<script>`.
  - Long title and long task label: label truncates at 140 characters plus `…`; long title stays present in the escaped text.
  - Plain-text contract: the line sits in a non-interactive element with class `next-ready` inside the section header; that element contains no `<button` and no `data-action` attribute.
  - Style source contract: `BOARD_CSS` contains a `.mb .next-ready` rule that uses `var(--oc-` variables and a wrap rule (`overflow-wrap` or `word-break` with `anywhere`/`break-word`), and no colour literal or remote URL (the existing `render.test.ts` source scan covers the last point).
- **Task 1.2, `source.test.ts` (already present):**
  - `board.ts` and `render.ts` stay free of SDK imports, `document.`, and `window.` (NFR-1). `nextReady` adds no import or host call.

### 3.2 Green gate

Run from the repository root after Task 1.3 and Task 1.4:

```bash
cd extensions/measure-status && bunx tsc -p . --noEmit && bunx vitest run
```

Expected: exit 0. `bunx tsc -p . --noEmit` uses the present `tsconfig.json`; `bunx vitest run` is the full aggregate suite.

Bundle rebuild gate (README Build commands, NFR-3, F4):

```bash
cd extensions/measure-status && bunx esbuild panel/main.ts --bundle --format=iife --platform=browser --outfile=panel/main.js && bunx openchamber-guest-bundle --node service/main.ts service/main.js
```

Then commit `panel/main.js` and `service/main.js` with their source (if either changed), and verify no uncommitted bundle diff remains:

```bash
git diff --exit-code -- extensions/measure-status/panel/main.js extensions/measure-status/service/main.js
grep -Fq 'Next ready:' extensions/measure-status/panel/main.js
```

Expected: both commands exit 0. Only `panel/main.js` is expected to show a diff; an unchanged `service/main.js` passes the diff check (F4).

README documentation gate (FR-4, artifact test):

```bash
awk '/^## The board$/{f=1;next} /^## /{f=0} f' extensions/measure-status/README.md > /tmp/ms-board-section.txt
grep -Fq 'Next ready: <track title> · <task label>' /tmp/ms-board-section.txt
grep -Fq 'Next ready: none' /tmp/ms-board-section.txt
grep -Fq 'registry order' /tmp/ms-board-section.txt
grep -Fq 'current task' /tmp/ms-board-section.txt
```

Expected: all four `grep` commands exit 0. Falsification: deleting or changing any phrase makes the gate exit 1.

Falsification of each gate:

- **Typecheck and aggregate tests:** the new `board.test.ts` and `render.test.ts` cases fail before Task 1.3 when `nextReady` is absent and the line is missing; after Task 1.3 all pass. A missing export fails at import; a missing header line fails the exact `contains` assertions.
- **Bundle gate:** skip Task 1.4 or leave a stale `panel/main.js`, and `grep -Fq 'Next ready:' panel/main.js` exits 1. Rebuild `service/main.js` with no source change and the gate still exits 0; requiring a non-empty `service/main.js` diff would be a false failure (F4).
- **README gate:** remove one fixed phrase from "The board" and the gate exits 1. The check uses fixed strings, not bare English words.

### 3.3 Closeout gate

The orchestrator closes Phase 1 only when all of these hold at the final Phase 1 HEAD:

- Task 1.5 look check is complete and accepted. Evidence: screenshot paths and the header line text for the reading-advantage-monorepo panel at 390, 980, and 1280 px (section 3.5).
- The Green gate commands (typecheck, full aggregate `vitest run`, bundle rebuild, README gate) exit 0 on that HEAD.
- Every Phase 1 plan box is `[x]` with its evidence; no Phase 1 test is skipped, deleted, or left intentionally red.
- The full aggregate suite exits 0. No intentionally-red suite remains.

Falsification: a missing width screenshot, a recorded line that does not name the FR-1 card for reading-advantage-monorepo, a horizontal scrollbar at any of the three widths, or a nonzero gate command blocks closeout.

### 3.4 Fixtures, mocks, and live-behavior proof

- **Unit fixtures:** invented titles, folders, and task text only, matching the existing `board.test.ts` and `render.test.ts` fixtures. Do not paste real reading-advantage-monorepo titles or task text into committed tests.
- **No mocks for the pure layer:** `nextReady`, `classifyTrack`, `buildBoard`, and `renderSection` are pure functions over plain `Card` / `RepoBoard` / `RepoState` values. No host, SDK stub, network, or DOM is needed in the new tests.
- **Purity mock:** `source.test.ts` reads source text through `import.meta.glob` and asserts no SDK import, no `document.`, and no `window.` in the model modules. Keep it in the targeted Red command.
- **Live-behavior proof:** Node tests prove the text, escaping, label boundary, and source contracts. They do not prove browser layout or the live panel. Task 1.5 look check proves the browser behavior at 390, 980, and 1280 px.
- **Live browser evidence:** screenshots at all three widths, the exact `Next ready: ...` line text observed in the reading-advantage-monorepo panel, and a check that the page does not scroll sideways (`scrollWidth <= innerWidth`) at each width. Check a closed section and an open section. A long title must wrap inside the header without sideways overflow.

### 3.5 Reviews and applicability

| Role or review | Applicability | Reason and coverage |
| --- | --- | --- |
| Review B, security | Not applicable | No login, account data, route, secret, new file read, write, network call, or message. The line is rendered from already loaded read-only board data. Escaping remains covered by the new hostile title/task render tests and the aggregate adversarial suites. |
| Review C, UX/API | Applies | The change adds the exported API `nextReady(board)` returning `Card` or `null` and a visible header line. Check the exact line format, the return type, closed/open behavior, `Next ready: none`, loading/error exclusion (F2), and no button or `data-action`. The visual UX check is Task 1.5. |
| Adversarial testing | Applies in scope | Scope: HTML escaping of the new title and task text, long titles and task labels, empty boards, unregistered/shelved/Done/Waits cards, and registry order versus column time order. No new network, file, or send surface. Existing `adversarial.test.ts` and `adversarial-ui.test.ts` run in the aggregate suite. |
| UX browser review | Applies via Task 1.5 | Task 1.5 is the look check of the panel on reading-advantage-monorepo at 390, 980, and 1280 px. It checks the visible line, long-title wrapping, and no sideways scroll. No separate browser-review task exists in the plan. |
| Review A, correctness | Not a separate plan task | The targeted tests pin the FR-1 predicate, FR-2 text, FR-3 exclusions, and FR-4 artifact gate. The orchestrator may run a correctness review if the lane requires one. |

### 3.6 Intentionally-red aggregate-suite handling

- Tasks 1.1 and 1.2 commit failing tests before Task 1.3. During those Red tasks, `cd extensions/measure-status && bunx vitest run` is intentionally red; its failure is expected and proves the tests are real.
- Do not weaken assertions, skip tests, delete tests, or use `.only`/`.skip` to make the suite green. Keep the failing test output in the run log.
- Task 1.3 Green must make the full aggregate suite green; Task 1.4 then updates README and rebuilds the bundles. At the Green gate and closeout gate, the aggregate suite must exit 0 with no red tests left.
- Existing board, render, and source tests must stay unchanged except for the new tests added by this track. FR-3 requires columns, states, reasons, sort order, counts, rail badge, and comment flow to stay unchanged.

## 4. Architecture guardrails and changed-contract risks

- **Purity guardrail (NFR-1):** `nextReady` lives in `board.ts` with no SDK import and no DOM access. `source.test.ts` must stay green. Do not move the predicate into `panel/main.ts` or `render.ts`.
- **Header contract:** keep `.repo-head`, `.repo-toggle`, `data-action="toggle-section"`, `.counts`, `data-repo`, `aria-expanded`, and the existing status line behavior. Add the `.next-ready` line inside the ready section header only (F2). Keep it plain text with no button and no `data-action` (FR-3).
- **Render escape guardrail:** every dynamic value on the new line (title and task text) passes through `escapeHtml`. No raw file text reaches HTML.
- **Style guardrail (NFR-2):** the new rule uses only `--oc-*` variables and adds wrap behavior for long text. `styles.ts` keeps no colour literal and no remote URL.
- **No new file read:** `registry.ts`, `parse.ts`, `load.ts`, `roster.ts`, and package filesystem globs stay unchanged. The line uses only the already built `RepoBoard` cards.
- **Bundle contract (NFR-3, F4):** the host loads `panel/main.js` and `service/main.js` from disk. Rebuild both with the README commands and commit with source. Only `panel/main.js` is expected to change; `service/main.js` may show no diff and still satisfies NFR-3.
- **README contract (FR-4):** the "The board" section states the FR-1 rule and the FR-2 line in plain words. The artifact gate of section 3.2 checks the fixed phrases.
- **Changed-contract risk:** any exact header markup assertion in existing tests or preview tooling. Existing tests use `toContain`/structural checks; do not rewrite them to hide an FR-3 regression. If a genuine conflict appears, report it before changing a test.
- **Out of scope:** column sort order (later candidate), status band, rail badge, and every other repo.

## 5. Anti-pattern coverage (A1 to A11)

Every test and gate in this strategy has a falsification condition: change the pinned text or value, and the test or gate fails.

| Id | Defense in Phase 1 | Falsification condition |
| --- | --- | --- |
| A1 | Retired. None. | Not applicable. |
| A2 | No publish gate, no consent or user data in this phase. Fixtures are invented. | A real title or task text pasted into a test fixture fails the fixture review and privacy intent. |
| A3 | No digit-only count assertions. Exact labeled strings (`Next ready: ...`, `Next ready: none`, `Next in line: ...`) and explicit 140/141-character label boundary assertions. | Changing the title, label, or boundary length changes the matched string and fails the test. |
| A4 | Positive and negative cases: acceptance example returns a card; empty board returns `null`; ready header shows the line; no-card header shows `Next ready: none`; targeted Red fails before implementation. | An implementation that always returns `null` fails the positive case; one that always returns a card fails the empty/no-card case. |
| A5 | Plan notes and handoffs cite actual command exit codes and test output. Do not say checks pass unless the commands exit 0 on the logged HEAD. | Rerun the cited command; a nonzero exit contradicts the claim. |
| A6 | `measure/tracks.md` stays factual until acceptance; no "resolved" or "complete" claim while a gate is red. | Compare the registry note with gate evidence and open task boxes. |
| A7 | Use fixed strings and exact selectors (`grep -Fq`, exact `Next ready:` text, exact escaped tags), not bare English exclusion filters. | Injecting `<script>` or changing a fixed phrase must fail the exact check, not pass through a filter. |
| A8 | Retired. None. | Not applicable. |
| A9 | Tests use invented folders (`tracks/invented_1`) and never reference an archived track path. | Grep tests for `measure/tracks/` or `measure/archive/` path dependencies; none appear. |
| A10 | No `measure/doctor.sh` or `measure/generated/` exists in this repository. Not applicable. | If such a generator appears, add its freshness gate before claiming green. |
| A11 | README FR-4 gate checks the exact stated line and rule phrases; the render tests check the same line in code. Task 1.4 updates README with the implementation. | Remove a README phrase or change the rendered line; the README gate or render test exits 1/fails. |

## 6. Capture point for `phase_base_sha`

The orchestrator captures the immutable `phase_base_sha` **immediately after the strategy commit lands** and **before any Task 1.1 edit** to `plan.md`, tests, or source:

```bash
git rev-parse HEAD
```

Record that value in the run log and phase handoff as `phase_base_sha`. Do not use `ab06d79` or any SHA from before the strategy commit. This file deliberately embeds no `phase_base_sha` value. Do not push.

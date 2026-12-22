// S7: the end-of-turn check.
import { describe, expect, test } from 'claude-code/testing'
import type { Engine } from 'claude-code/testing'
import { REPORT_ONLY, changedDuringTurn, statusLinesOf, unshaTasks } from '../hooks/guards'
import { parsePlan } from '../hooks/parse'
import { BAND, ROOT, START, world } from './world'

/** The report-only line, as a literal. */
const REPORT_ONLY_TEXT = 'Do not edit, commit, or push because of this message. Write these problems in your reply to your orchestrator or the user, and act on them only when they tell you to.'

/** The words that no report-only text may use as an order. */
const ORDER_WORDS = [/\bfix (these|them)\b/i, /\bcommit the\b/i, /\bpush\b(?! because)/i, /\brevert the\b/i, /\bmark the task\b/i]

/** A report text holds the report line and no order word. */
const assertReportOnly = (text: string): void => {
  expect(text).toContain(REPORT_ONLY_TEXT)
  for (const word of ORDER_WORDS) expect(word.test(text)).toBe(false)
}

const M = `${ROOT}/measure`
const PLAN = `${M}/tracks/work_1/plan.md`

const PLAN_MD = `## Phase 1: A

- [x] Task: Old done with no SHA
- [~] Task: Current
- [ ] Task: Next
`

const files = (): Record<string, string> => ({
  [`${M}/tracks.md`]: '- [~] **Track: Work**\n  *Link: [./tracks/work_1/](./tracks/work_1/)*\n',
  [PLAN]: PLAN_MD,
})

const submit = ($: Engine) => $.classic.UserPromptSubmit({ prompt: 'go on' })
const stop = ($: Engine) => $.classic.Stop({ stop_hook_active: false })

/** Marks the current task [x]: with a SHA, or with none. */
const finish = ($: Engine, sha: string | null) =>
  $.tool.call({
    tool: 'Edit',
    file_path: PLAN,
    old_string: '- [~] Task: Current',
    new_string: sha === null ? '- [x] Task: Current' : `- [x] Task: Current \`${sha}\``,
  })

const bandText = async ($: Engine) => {
  const ui = await $.ui.mount({ plugin: 'measure-guard', surface: 'terminal', ...BAND })
  const texts = (await ui.findAll({ type: 'Text' })).map(found => found.text).join('\n')
  await ui.unmount()
  return texts
}

test('advise: a task marked [x] with no SHA shows in the band only', { options: { mode: 'advise' } }, async ($, on) => {
  const w = world(on, files())
  await $.session.start(START)
  await submit($)
  await finish($, null)
  expect((await stop($)).block).toBeUndefined()
  const band = await bandText($)
  expect(band).toContain('Task: Current')
  expect(band).toContain('no commit SHA')
  expect(band).not.toContain('Old done with no SHA')
  expect(w.toasts).toEqual([])
  expect((await submit($)).additionalContext?.join('\n') ?? '').not.toContain('end of the last turn')
})

test('guard: changes with no [~] task give a band line, a toast, and a reminder', async ($, on) => {
  const w = world(on, files())
  await $.session.start(START)
  await submit($)
  w.git = ' M src/a.ts\0'
  await finish($, 'abcdef1')
  expect((await stop($)).block).toBeUndefined()
  expect(await bandText($)).toContain('src/a.ts')
  expect(w.toasts.join('\n')).toContain('src/a.ts')
  const reminder = (await submit($)).additionalContext?.join('\n') ?? ''
  expect(reminder).toContain('end of the last turn')
  expect(reminder).toContain('src/a.ts')
})

test('files that were dirty before the turn, and changes in measure/, are not problems', async ($, on) => {
  const w = world(on, files())
  w.git = ' M src/old.ts\0'
  await $.session.start(START)
  await submit($)
  w.git = ' M src/old.ts\0 M measure/tracks.md\0'
  await finish($, 'abcdef1')
  await stop($)
  expect(w.toasts).toEqual([])
  expect(await bandText($)).not.toContain('End of turn')
})

test('strict: the turn stays open twice, then ends with a report', { options: { mode: 'strict' } }, async ($, on) => {
  const w = world(on, files())
  await $.session.start(START)
  await submit($)
  await finish($, null)
  expect((await stop($)).block).toContain('Task: Current')
  expect((await stop($)).block).toContain('Task: Current')
  expect((await stop($)).block).toBeUndefined()
  expect(w.toasts.join('\n')).toContain('Task: Current')
})

test('strict: a new prompt starts the block count again', { options: { mode: 'strict' } }, async ($, on) => {
  world(on, files())
  await $.session.start(START)
  await submit($)
  await finish($, null)
  await stop($)
  await stop($)
  await stop($)
  await submit($)
  await $.tool.call({ tool: 'Edit', file_path: PLAN, old_string: '- [ ] Task: Next', new_string: '- [x] Task: Next' })
  expect((await stop($)).block).toContain('Task: Next')
})

test('a clean turn has no problem and no block', { options: { mode: 'strict' } }, async ($, on) => {
  const w = world(on, files())
  await $.session.start(START)
  await submit($)
  await finish($, 'abcdef1')
  expect((await stop($)).block).toBeUndefined()
  expect(w.toasts).toEqual([])
})

test('the report line is the export', async () => {
  expect(REPORT_ONLY).toBe(REPORT_ONLY_TEXT)
})

test('guard: names that are not ASCII or hold a line break stay whole', async ($, on) => {
  const w = world(on, files())
  await $.session.start(START)
  await submit($)
  w.git = ' M src/ข้อมูล.ts\0 M src/line\nbreak.ts\0'
  await finish($, 'abcdef1')
  expect((await stop($)).block).toBeUndefined()
  const reminder = (await submit($)).additionalContext?.join('\n') ?? ''
  expect(reminder).toContain('src/ข้อมูล.ts')
  expect(reminder).toContain('src/line\nbreak.ts')
})

test('guard: the reminder is report-only', async ($, on) => {
  const w = world(on, files())
  await $.session.start(START)
  await submit($)
  w.git = ' M src/a.ts\0'
  await finish($, 'abcdef1')
  expect((await stop($)).block).toBeUndefined()
  const reminder = (await submit($)).additionalContext?.join('\n') ?? ''
  expect(reminder).toContain('src/a.ts')
  assertReportOnly(reminder)
})

test('strict: the stop block is report-only', { options: { mode: 'strict' } }, async ($, on) => {
  const w = world(on, files())
  await $.session.start(START)
  await submit($)
  await finish($, null)
  const block = (await stop($)).block ?? ''
  expect(block).toContain('Task: Current')
  assertReportOnly(block)
})

describe('turn helpers', () => {
  test('read NUL-separated porcelain records and the paths that changed in the turn', () => {
    expect(statusLinesOf(' M a.ts\0?? b.ts\0')).toEqual([' M a.ts', '?? b.ts'])
    const records = statusLinesOf(' M src/ข้อมูล.ts\0 M src/line\nbreak.ts\0R  src/new\nname.ts\0src/old.ts\0')
    expect(records).toEqual([' M src/ข้อมูล.ts', ' M src/line\nbreak.ts', 'R  src/new\nname.ts'])
    const start = [' M a.ts']
    const end = [' M a.ts', 'M  c.ts', 'R  new.ts', '?? measure/x.md', ' M sp ace.ts']
    expect(changedDuringTurn(start, end)).toEqual(['c.ts', 'new.ts', 'sp ace.ts'])
  })

  test('list the [x] tasks with no SHA', () => {
    expect(unshaTasks(parsePlan(PLAN_MD))).toEqual(['Task: Old done with no SHA'])
  })
})

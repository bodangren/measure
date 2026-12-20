// The caller and the session id of a trial side b spawn must both be a session id of the form `ses_<alphanumeric>`
// and equal exactly (review-a finding on b2f3e03: JS trim keeps U+0085, so a caller and a session of U+0085 got
// a trial approval). Every case sets the stored caller and the session of the spawn to the same value, so a
// refusal can come only from the form of the value. Every case runs in a temporary HOME.
import { afterEach, beforeEach, describe, expect, test } from 'bun:test'
import { Database } from 'bun:sqlite'
import { mkdirSync, mkdtempSync, rmSync, writeFileSync } from 'node:fs'
import { tmpdir } from 'node:os'
import { join } from 'node:path'
import type { ToolAfterEvent, ToolBeforeEvent } from '../src/hooks/types'
import { makeGuard, tempProject } from './fake'

const TRIAL = 'openkodo/subq-savant-1.4#high'
const REFUSAL = 'not an approved route'
const GOOD = 'ses_abc'

/** Every Unicode White_Space code point. */
const WHITE_SPACE: number[] = [
  ...Array.from({ length: 5 }, (_, i) => 0x09 + i),
  0x20, 0x85, 0xa0, 0x1680,
  ...Array.from({ length: 11 }, (_, i) => 0x2000 + i),
  0x2028, 0x2029, 0x202f, 0x205f, 0x3000,
]

const BAD: Array<[string, string]> = [
  ...WHITE_SPACE.map((cp): [string, string] => [`U+${cp.toString(16).toUpperCase().padStart(4, '0')} alone`, String.fromCodePoint(cp)]),
  ['U+FEFF alone', '\ufeff'],
  ['U+200B alone', '\u200b'],
  ['empty', ''],
  ['prefix only', 'ses_'],
  ['trailing space', 'ses_abc '],
  ['leading space', ' ses_abc'],
  ['upper case prefix', 'SES_abc'],
  ['hyphen inside', 'ses_ab-c'],
  ['trailing newline', 'ses_abc\n'],
  ['double underscore', 'ses__abc'],
  ['trailing underscore', 'ses_abc_'],
  ['empty automation run part', 'ses_aut__1'],
]

describe('a trial side b spawn needs a session id form on the caller and on the session', () => {
  let originalHome: string | undefined
  let home: string
  let root: string

  const writeDuel = (caller: string | null): void => {
    mkdirSync(join(home, '.local/state/ra-quota/duels'), { recursive: true })
    const db = new Database(join(home, '.local/state/ra-quota/duels/duels.sqlite'), { create: true })
    db.exec('CREATE TABLE duel (id TEXT PRIMARY KEY, role TEXT, repo TEXT, b_route TEXT, b_class TEXT, state TEXT, caller TEXT)')
    db.query('INSERT INTO duel (id, role, repo, b_route, b_class, state, caller) VALUES (?, ?, ?, ?, ?, ?, ?)').run(
      'd-100', 'review-c', 'reading-advantage-monorepo', TRIAL, 'trial', 'open', caller,
    )
    db.close()
  }

  const spawn = async (sessionID: string): Promise<{ denied: boolean; message: string }> => {
    const guard = makeGuard(root)
    const event: ToolBeforeEvent = {
      tool: 'subagent', sessionID, agent: 'build', messageID: 'msg_1', id: 'call_1',
      input: { agent: 'measure-review-c-ux-api', model: TRIAL, prompt: 'Duel: d-100 side b\nReview the diff.' },
    }
    try {
      await guard.onToolBefore(event)
    } catch (error) {
      return { denied: true, message: String(error) }
    }
    const done: ToolAfterEvent & { status: 'completed' } = { ...event, status: 'completed', result: { output: 'done' } }
    await guard.onToolAfter(done)
    return { denied: false, message: '' }
  }

  beforeEach(async () => {
    originalHome = process.env.HOME
    home = mkdtempSync(join(tmpdir(), 'measure-guard-session-class-'))
    mkdirSync(join(home, '.config/ra-quota'), { recursive: true })
    writeFileSync(join(home, '.config/ra-quota/routes.json'), JSON.stringify({ roles: { 'review-c': [{ route: 'approved/review-c' }] } }))
    writeFileSync(join(home, '.config/ra-quota/stages.json'), JSON.stringify({ version: 1, routes: { [TRIAL]: { stage: 'trial', repos: 'all' } } }))
    process.env.HOME = home
    root = await tempProject()
  })

  afterEach(() => {
    if (originalHome === undefined) delete process.env.HOME
    else process.env.HOME = originalHome
    rmSync(home, { recursive: true, force: true })
    rmSync(root, { recursive: true, force: true })
  })

  test('control: the same session id on both sides is allowed', async () => {
    writeDuel(GOOD)
    const outcome = await spawn(GOOD)
    expect(outcome.denied ? outcome.message : 'allowed').toBe('allowed')
  })

  // OpenCode 2.3.2 and later name the child session of an automation that targets a subagent
  // `ses_aut_<id>_<run>`; the duel tool keeps that id as the caller.
  test('control: an automation child session id on both sides is allowed', async () => {
    const id = 'ses_aut_29493d48b001vSZDYdteeNhf48_1'
    writeDuel(id)
    const outcome = await spawn(id)
    expect(outcome.denied ? outcome.message : 'allowed').toBe('allowed')
  })

  test('control: two automation runs of one automation are refused', async () => {
    writeDuel('ses_aut_X_1')
    const outcome = await spawn('ses_aut_X_2')
    expect(outcome.denied).toBe(true)
    expect(outcome.message).toContain(REFUSAL)
  })

  test('control: two different session ids are refused', async () => {
    writeDuel('ses_abc')
    const outcome = await spawn('ses_abd')
    expect(outcome.denied).toBe(true)
    expect(outcome.message).toContain(REFUSAL)
  })

  test('the class table holds every White_Space code point', () => {
    expect(WHITE_SPACE.length).toBe(25)
    expect(BAD.length).toBe(25 + 12)
  })

  for (const [label, value] of BAD) {
    test(`refuse a caller and a session of ${label}`, async () => {
      writeDuel(value)
      const outcome = await spawn(value)
      expect(outcome.denied).toBe(true)
      expect(outcome.message).toContain(REFUSAL)
    })
  }
})

// Remediation of the trial side b guard (review round 1 of the track, findings A-F1, A-F3, B-F1, B-F4, C-F3).
// The Red files stay as they are. These cases are implementation-owned tests added during Green.
// Every case runs in a temporary HOME. The duel fixture has a `caller` column set to the session of the spawn.
import { afterEach, beforeEach, describe, expect, test } from 'bun:test'
import { Database } from 'bun:sqlite'
import { execFileSync } from 'node:child_process'
import { mkdirSync, mkdtempSync, readFileSync, rmSync, writeFileSync } from 'node:fs'
import { tmpdir } from 'node:os'
import { join } from 'node:path'
import { duelSideBId } from '../src/core/guards'
import type { ToolAfterEvent, ToolBeforeEvent } from '../src/hooks/types'
import { REPO, makeGuard, tempProject } from './fake'

const TRIAL = 'openkodo/subq-savant-1.4#high'
const REFUSAL = 'not an approved route'
const SESSION = 'ses_1'

const ROUTES = JSON.stringify({
  roles: { 'review-c': [{ route: 'approved/review-c' }], green: [{ route: 'approved/green' }] },
})
const STAGES = JSON.stringify({ version: 1, routes: { [TRIAL]: { stage: 'trial', repos: 'all' } } })

const before = (agent: string, prompt: string): ToolBeforeEvent => ({
  tool: 'subagent',
  sessionID: SESSION,
  agent: 'build',
  messageID: 'msg_1',
  id: 'call_1',
  input: { agent, model: TRIAL, prompt },
})

describe('the side b marker is one whole trimmed line (B-F1)', () => {
  const LINE = 'Duel: d-100 side b'
  test('pure: the marker line alone, trimmed, with CRLF, or with other lines around it, gives the id', () => {
    expect(duelSideBId(LINE)).toBe('d-100')
    expect(duelSideBId(`  ${LINE}\t`)).toBe('d-100')
    expect(duelSideBId(`${LINE}\r\nReview the diff.\r\n`)).toBe('d-100')
    expect(duelSideBId(`Brief.\n${LINE}\nMore.`)).toBe('d-100')
  })
  test('pure: a quoted marker, a longer line, two markers, or a split marker gives null', () => {
    expect(duelSideBId(`> ${LINE}`)).toBeNull()
    expect(duelSideBId(`"${LINE}"`)).toBeNull()
    expect(duelSideBId(`See ${LINE} for the rule.`)).toBeNull()
    expect(duelSideBId(`${LINE} and more`)).toBeNull()
    expect(duelSideBId(`${LINE}\n${LINE}`)).toBeNull()
    expect(duelSideBId(`${LINE}\nDuel: d-200 side b`)).toBeNull()
    expect(duelSideBId(`${LINE}\n> Duel: d-200 side b`)).toBeNull()
    expect(duelSideBId('Duel: d-100\nside b')).toBeNull()
    expect(duelSideBId('Duel:  d-100  side b')).toBeNull()
    expect(duelSideBId('')).toBeNull()
  })
})

describe('the guard spawn hook after the remediation', () => {
  let originalHome: string | undefined
  let home: string
  let root: string

  const writeDuel = (role: string): void => {
    mkdirSync(join(home, '.local/state/ra-quota/duels'), { recursive: true })
    const db = new Database(join(home, '.local/state/ra-quota/duels/duels.sqlite'), { create: true })
    db.exec('CREATE TABLE duel (id TEXT PRIMARY KEY, role TEXT, repo TEXT, b_route TEXT, b_class TEXT, state TEXT, caller TEXT)')
    db.query('INSERT INTO duel (id, role, repo, b_route, b_class, state, caller) VALUES (?, ?, ?, ?, ?, ?, ?)').run(
      'd-100',
      role,
      'reading-advantage-monorepo',
      TRIAL,
      'trial',
      'open',
      SESSION,
    )
    db.close()
  }

  const spawn = async (agent: string, prompt: string): Promise<{ denied: boolean; message: string; output: string }> => {
    const guard = makeGuard(root)
    const event = before(agent, prompt)
    try {
      await guard.onToolBefore(event)
    } catch (error) {
      return { denied: true, message: String(error), output: '' }
    }
    const done: ToolAfterEvent & { status: 'completed' } = { ...event, status: 'completed', result: { output: 'done' } }
    await guard.onToolAfter(done)
    return { denied: false, message: '', output: String(done.result.output) }
  }

  beforeEach(async () => {
    originalHome = process.env.HOME
    home = mkdtempSync(join(tmpdir(), 'measure-guard-trial-fix-'))
    mkdirSync(join(home, '.config/ra-quota'), { recursive: true })
    writeFileSync(join(home, '.config/ra-quota/routes.json'), ROUTES)
    writeFileSync(join(home, '.config/ra-quota/stages.json'), STAGES)
    process.env.HOME = home
    root = await tempProject()
  })

  afterEach(() => {
    if (originalHome === undefined) delete process.env.HOME
    else process.env.HOME = originalHome
    rmSync(home, { recursive: true, force: true })
    rmSync(root, { recursive: true, force: true })
  })

  test('allow control and CRLF: the marker line alone, and with CRLF line ends, starts side b', async () => {
    writeDuel('review-c')
    expect((await spawn('measure-review-c-ux-api', 'Duel: d-100 side b\nReview the diff.')).denied).toBe(false)
    expect((await spawn('measure-review-c-ux-api', 'Duel: d-100 side b\r\nReview the diff.\r\n')).denied).toBe(false)
  })

  test('deny: a quoted marker, a marker inside a longer line, and two markers refuse the spawn', async () => {
    writeDuel('review-c')
    for (const brief of [
      '> Duel: d-100 side b\nReview the diff.',
      'Use the line Duel: d-100 side b here.\nReview the diff.',
      'Duel: d-100 side b\nDuel: d-100 side b\nReview the diff.',
      'Duel: d-100 side b\nDuel: d-200 side b\nReview the diff.',
    ]) {
      const outcome = await spawn('measure-review-c-ux-api', brief)
      expect(outcome.denied).toBe(true)
      expect(outcome.message).toContain(REFUSAL)
    }
  })

  test('note: a review duel note ranks only, and a maker role note says nothing about deciding', async () => {
    writeDuel('review-c')
    const review = await spawn('measure-review-c-ux-api', 'Duel: d-100 side b')
    expect(review.output).toContain('d-100')
    expect(review.output).toMatch(/stage\s+trial\s+route/)
    expect(review.output).toContain('review duel ranks the route only')
    rmSync(join(home, '.local/state/ra-quota/duels/duels.sqlite'))
    writeDuel('green')
    const maker = await spawn('measure-jr-green', 'Duel: d-100 side b')
    expect(maker.denied).toBe(false)
    expect(maker.output).toContain('d-100')
    expect(maker.output).not.toMatch(/decid/i)
  })

  test('deny text: a spawn that is not an approved route names the side b marker line and keeps its old text', async () => {
    const outcome = await spawn('measure-review-c-ux-api', 'Review the diff.')
    expect(outcome.denied).toBe(true)
    expect(outcome.message).toContain(REFUSAL)
    expect(outcome.message).toContain('approved/review-c')
    expect(outcome.message).toContain('ra-quota pick review-c')
    expect(outcome.message).toContain('Duel: d-<id> side b')
    expect(outcome.message).toContain('stage trial route is allowed only as side b')
  })
})

describe('all three guard copies stay in parity (A-F1, A-F3)', () => {
  const mod = readFileSync(join(REPO, 'mods/measure-guard/hooks/guards.ts'), 'utf8')
  const plugin = readFileSync(join(REPO, 'plugins/opencode-measure-guard/src/core/guards.ts'), 'utf8')
  const dsh = readFileSync(join(REPO, 'plugins/dsh-measure-guard/src/core/guards.ts'), 'utf8')

  test('the DSH copy holds the trial symbols and equals the mod copy after the parse import transform', () => {
    expect(dsh).toContain('export const trialSideB')
    expect(dsh).toContain('export const duelSideBId')
    expect(dsh).toBe(mod.replace("from './parse'", "from './parse.ts'"))
    expect(plugin).toBe(mod)
  })

  test('the DSH parity check passes', () => {
    const out = execFileSync('bash', [join(REPO, 'plugins/dsh-measure-guard/scripts/check-parity.sh')], { encoding: 'utf8' })
    expect(out).toContain('parity: ok')
  })
})

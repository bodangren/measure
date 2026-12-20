// A stage `trial` route is approved only as the side b of an open duel (Daniel, 2026-12-20: "Model should be
// tested as soon as possible in as high a rotation early on as possible so that they can be properly ranked.").
import { afterEach, beforeEach, describe, expect, test } from 'bun:test'
import { Database } from 'bun:sqlite'
import { mkdirSync, mkdtempSync, rmSync, writeFileSync } from 'node:fs'
import { tmpdir } from 'node:os'
import { join } from 'node:path'
import { DUEL_DB_FILE, duelSideBId, trialSideB } from '../src/core/guards'
import type { DuelSideRow } from '../src/core/guards'
import type { ToolBeforeEvent } from '../src/hooks/types'
import { makeGuard, tempProject } from './fake'

const TRIAL = 'openkodo/subq-savant-1.4#high'
const OTHER_TRIAL = 'openkodo/beam-1.0-contributor#high'
const ROUTES =
  '{"roles":{"red":[{"route":"opencode-go/deepseek-v4.1-flash"}],"green":[{"route":"opencode-go/glm-5.3#high"}],"review-a":[{"route":"claude-agent/opus#high"}],"review-c":[{"route":"claude-agent/sonnet#xhigh"}]}}'

const stages = (overrides: Record<string, Record<string, unknown>> = {}): string =>
  JSON.stringify({
    version: 1,
    routes: {
      [TRIAL]: { stage: 'trial', repos: 'all' },
      [OTHER_TRIAL]: { stage: 'trial', repos: ['advantage-pr'] },
      'opencode/retired-free': { stage: 'retired', repos: 'all' },
      'opencode/candidate-free': { stage: 'candidate', repos: 'all' },
      ...overrides,
    },
  })

const call = (agent: string, model: string | null, prompt: string | null, id = 'call_1', sessionID = 'ses_1'): ToolBeforeEvent => ({
  tool: 'subagent',
  sessionID,
  agent: 'build',
  messageID: 'msg_1',
  id,
  input: { agent, model, prompt },
})

const row = (over: Partial<DuelSideRow> = {}): DuelSideRow => ({
  id: 'd-100',
  role: 'review-c',
  repo: 'reading-advantage-monorepo',
  bRoute: TRIAL,
  bClass: 'trial',
  state: 'open',
  ...over,
})

describe('trialSideB (pure)', () => {
  const marker = 'Duel: d-100 side b\nReview the diff.'
  test('allow: a trial route, an open duel, the side b marker, the same route and role', () => {
    expect(trialSideB({ stagesText: stages(), duel: row() }, 'review-c', TRIAL, marker)).toBe('d-100')
  })
  test('allow: the state offered', () => {
    expect(trialSideB({ stagesText: stages(), duel: row({ state: 'offered' }) }, 'review-c', TRIAL, marker)).toBe('d-100')
  })
  test('deny: no marker, side a marker, or other duel id', () => {
    const ev = { stagesText: stages(), duel: row() }
    expect(trialSideB(ev, 'review-c', TRIAL, 'Review the diff.')).toBeNull()
    expect(trialSideB(ev, 'review-c', TRIAL, 'Duel: d-100 side a')).toBeNull()
    expect(trialSideB(ev, 'review-c', TRIAL, 'Duel: d-101 side b')).toBeNull()
    expect(trialSideB(ev, 'review-c', TRIAL, null)).toBeNull()
  })
  test('deny: no evidence', () => {
    expect(trialSideB(null, 'review-c', TRIAL, marker)).toBeNull()
    expect(trialSideB({ stagesText: null, duel: row() }, 'review-c', TRIAL, marker)).toBeNull()
    expect(trialSideB({ stagesText: stages(), duel: null }, 'review-c', TRIAL, marker)).toBeNull()
    expect(trialSideB({ stagesText: 'not json', duel: row() }, 'review-c', TRIAL, marker)).toBeNull()
  })
  test('deny: route, role, class, or state differs', () => {
    expect(trialSideB({ stagesText: stages(), duel: row({ bRoute: OTHER_TRIAL }) }, 'review-c', TRIAL, marker)).toBeNull()
    expect(trialSideB({ stagesText: stages(), duel: row() }, 'review-a', TRIAL, marker)).toBeNull()
    expect(trialSideB({ stagesText: stages(), duel: row({ bClass: 'free' }) }, 'review-c', TRIAL, marker)).toBeNull()
    for (const state of ['decided', 'settled', 'shadow', 'void (delivery)']) {
      expect(trialSideB({ stagesText: stages(), duel: row({ state }) }, 'review-c', TRIAL, marker)).toBeNull()
    }
  })
  test('deny: the stage is not trial, or the repo is not covered', () => {
    const bad = row({ bRoute: 'opencode/retired-free' })
    expect(trialSideB({ stagesText: stages(), duel: bad }, 'review-c', 'opencode/retired-free', marker)).toBeNull()
    const cand = row({ bRoute: 'opencode/candidate-free' })
    expect(trialSideB({ stagesText: stages(), duel: cand }, 'review-c', 'opencode/candidate-free', marker)).toBeNull()
    const scoped = row({ bRoute: OTHER_TRIAL })
    expect(trialSideB({ stagesText: stages(), duel: scoped }, 'review-c', OTHER_TRIAL, marker)).toBeNull()
    const covered = row({ bRoute: OTHER_TRIAL, repo: 'advantage-pr' })
    expect(trialSideB({ stagesText: stages(), duel: covered }, 'review-c', OTHER_TRIAL, marker)).toBe('d-100')
    expect(trialSideB({ stagesText: stages({ [TRIAL]: { stage: 'trial' } }), duel: row() }, 'review-c', TRIAL, marker)).toBeNull()
  })
  test('duelSideBId reads the marker line only', () => {
    expect(duelSideBId('x\nDuel: d-12 side b\ny')).toBe('d-12')
    expect(duelSideBId('Duel: d-12 side a')).toBeNull()
    expect(duelSideBId(undefined)).toBeNull()
  })
})

describe('the guard spawn hook', () => {
  let originalHome: string | undefined
  let home: string
  let root: string

  const writeDuel = (over: Partial<Record<string, unknown>> = {}): void => {
    mkdirSync(join(home, '.local/state/ra-quota/duels'), { recursive: true })
    const db = new Database(join(home, DUEL_DB_FILE), { create: true })
    db.exec('CREATE TABLE IF NOT EXISTS duel (id TEXT PRIMARY KEY, role TEXT, repo TEXT, b_route TEXT, b_class TEXT, state TEXT, caller TEXT)')
    const v = { id: 'd-100', role: 'review-c', repo: 'reading-advantage-monorepo', b_route: TRIAL, b_class: 'trial', state: 'open', caller: 'ses_1', ...over }
    db.query('INSERT OR REPLACE INTO duel (id, role, repo, b_route, b_class, state, caller) VALUES (?, ?, ?, ?, ?, ?, ?)').run(
      v.id as string,
      v.role as string,
      v.repo as string,
      v.b_route as string,
      v.b_class as string,
      v.state as string,
      v.caller as string | null,
    )
    db.close()
  }

  beforeEach(async () => {
    originalHome = process.env.HOME
    home = mkdtempSync(join(tmpdir(), 'measure-guard-trial-'))
    mkdirSync(join(home, '.config/ra-quota'), { recursive: true })
    writeFileSync(join(home, '.config/ra-quota/routes.json'), ROUTES)
    writeFileSync(join(home, '.config/ra-quota/stages.json'), stages())
    process.env.HOME = home
    root = await tempProject()
  })

  afterEach(() => {
    if (originalHome === undefined) delete process.env.HOME
    else process.env.HOME = originalHome
    rmSync(home, { recursive: true, force: true })
    rmSync(root, { recursive: true, force: true })
  })

  const brief = 'Duel: d-100 side b\nReview the diff at the base sha.'

  test('allow: review-c side b on a trial route', async () => {
    writeDuel()
    const guard = makeGuard(root)
    await expect(guard.onToolBefore(call('measure-review-c-ux-api', TRIAL, brief))).resolves.toBeUndefined()
  })

  test('allow: review-a, review-b, adversarial, red, and green side b on their duel roles', async () => {
    const cases: Array<[string, string]> = [
      ['measure-review-a-correctness', 'review-a'],
      ['measure-review-b-security', 'review-b'],
      ['measure-adversarial-testing', 'adversarial'],
      ['measure-mid-red', 'red'],
      ['measure-jr-green', 'green'],
    ]
    for (const [agent, role] of cases) {
      writeDuel({ role })
      const guard = makeGuard(root)
      await expect(guard.onToolBefore(call(agent, TRIAL, brief))).resolves.toBeUndefined()
    }
  })

  test('allow: the ux browser review with a picture brief', async () => {
    writeDuel()
    const guard = makeGuard(root)
    await expect(guard.onToolBefore(call('measure-ux-browser-review', TRIAL, `${brief}\nOpen the screenshot.`))).resolves.toBeUndefined()
  })

  test('allow: the duel caller starts the side b (control)', async () => {
    writeDuel({ caller: 'ses_1' })
    const guard = makeGuard(root)
    await expect(guard.onToolBefore(call('measure-review-c-ux-api', TRIAL, brief))).resolves.toBeUndefined()
  })

  test('deny: a spawn from another session than the duel caller is refused', async () => {
    writeDuel({ caller: 'ses_2' })
    const guard = makeGuard(root)
    await expect(guard.onToolBefore(call('measure-review-c-ux-api', TRIAL, brief))).rejects.toThrow(/not an approved route/)
    writeDuel({ caller: 'ses_1' })
    await expect(guard.onToolBefore(call('measure-review-c-ux-api', TRIAL, brief, 'call_2', 'ses_2'))).rejects.toThrow(/not an approved route/)
  })

  test('deny: a duel with a null caller is refused', async () => {
    writeDuel({ caller: null })
    const guard = makeGuard(root)
    await expect(guard.onToolBefore(call('measure-review-c-ux-api', TRIAL, brief))).rejects.toThrow(/not an approved route/)
  })

  test('deny: a duel with an empty caller is refused', async () => {
    writeDuel({ caller: '' })
    const guard = makeGuard(root)
    await expect(guard.onToolBefore(call('measure-review-c-ux-api', TRIAL, brief))).rejects.toThrow(/not an approved route/)
  })

  test('deny: the same trial model as a normal spawn', async () => {
    writeDuel()
    const guard = makeGuard(root)
    await expect(guard.onToolBefore(call('measure-review-c-ux-api', TRIAL, 'Review the diff.'))).rejects.toThrow(/not an approved route/)
  })

  test('deny: the side a marker of the same duel', async () => {
    writeDuel()
    const guard = makeGuard(root)
    await expect(guard.onToolBefore(call('measure-review-c-ux-api', TRIAL, 'Duel: d-100 side a\nReview.'))).rejects.toThrow(/not an approved route/)
  })

  test('deny: a duel that does not exist, or that is not open', async () => {
    writeDuel({ id: 'd-999' })
    const guard = makeGuard(root)
    await expect(guard.onToolBefore(call('measure-review-c-ux-api', TRIAL, brief))).rejects.toThrow(/not an approved route/)
    writeDuel({ state: 'decided' })
    await expect(guard.onToolBefore(call('measure-review-c-ux-api', TRIAL, brief))).rejects.toThrow(/not an approved route/)
  })

  test('deny: another model than the b route of the duel, and another role than the duel role', async () => {
    writeDuel()
    const guard = makeGuard(root)
    await expect(guard.onToolBefore(call('measure-review-c-ux-api', OTHER_TRIAL, brief))).rejects.toThrow(/not an approved route/)
    await expect(guard.onToolBefore(call('measure-review-a-correctness', TRIAL, brief))).rejects.toThrow(/not an approved route/)
  })

  test('deny: the stage is not trial', async () => {
    writeDuel({ b_route: 'opencode/retired-free' })
    const guard = makeGuard(root)
    await expect(guard.onToolBefore(call('measure-review-c-ux-api', 'opencode/retired-free', brief))).rejects.toThrow(/not an approved route/)
  })

  test('deny: the stage file is missing, or no duel database exists', async () => {
    const guard = makeGuard(root)
    await expect(guard.onToolBefore(call('measure-review-c-ux-api', TRIAL, brief))).rejects.toThrow(/not an approved route/)
    writeDuel()
    rmSync(join(home, '.config/ra-quota/stages.json'))
    await expect(guard.onToolBefore(call('measure-review-c-ux-api', TRIAL, brief))).rejects.toThrow(/not an approved route/)
  })

  test('the approved routes still pass without a marker', async () => {
    const guard = makeGuard(root)
    await expect(guard.onToolBefore(call('measure-review-c-ux-api', 'claude-agent/sonnet#xhigh', 'Review.'))).resolves.toBeUndefined()
  })
})

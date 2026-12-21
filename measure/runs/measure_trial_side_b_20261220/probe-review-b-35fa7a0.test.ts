import { afterEach, beforeEach, describe, expect, test } from 'bun:test'
import { Database } from 'bun:sqlite'
import { mkdirSync, mkdtempSync, rmSync, writeFileSync } from 'node:fs'
import { tmpdir } from 'node:os'
import { join } from 'node:path'

const PLUGIN = '/home/daniebo/Desktop/measure-wt-trial-side-b-track/plugins/opencode-measure-guard'
const { DUEL_DB_FILE } = await import(`${PLUGIN}/src/core/guards.ts`)
const { makeGuard, tempProject } = await import(`${PLUGIN}/tests/fake.ts`)

const TRIAL = 'openkodo/subq-savant-1.4#high'
const ESTABLISHED = 'claude-agent/sonnet#xhigh'
const OFF = 'openkodo/off-list-trial#high'
const VISIONONLY = 'vision/model-trial#high'
const OFF_REPO = 'openkodo/off-repo-trial#high'
const ROUTES = JSON.stringify({
  roles: {
    'review-a': [{ route: ESTABLISHED }, { route: TRIAL }],
    'review-b': [{ route: ESTABLISHED }],
    'review-c': [{ route: ESTABLISHED }, { route: TRIAL }],
    'vision-review': [{ route: ESTABLISHED }, { route: TRIAL }, { route: VISIONONLY }],
  },
})
const STAGES = JSON.stringify({
  version: 1,
  routes: {
    [TRIAL]: { stage: 'trial', repos: 'all' },
    [ESTABLISHED]: { stage: 'established', repos: 'all' },
    [OFF]: { stage: 'trial', repos: 'all' },
    [VISIONONLY]: { stage: 'trial', repos: 'all' },
    [OFF_REPO]: { stage: 'trial', repos: ['other-repo'] },
  },
})
const brief = 'Duel: d-100 side b\nReview the diff at the base sha.'
const pictureBrief = 'Duel: d-100 side b\nOpen the screenshot and review it.'

type DuelRow = { id: string; role: string; repo: string; b_route: string; b_class: string; state: string; caller: string | null }
const row = (over: Partial<DuelRow> = {}): DuelRow => ({
  id: 'd-100',
  role: 'review-b',
  repo: 'reading-advantage-monorepo',
  b_route: OFF,
  b_class: 'trial',
  state: 'open',
  caller: 'ses_1',
  ...over,
})

type Before = Parameters<ReturnType<typeof makeGuard>['onToolBefore']>[0]
let seq = 0
const call = (agent: string, model: string | null, prompt: string | null, sessionID = 'ses_1'): Before => {
  seq += 1
  return { tool: 'subagent', sessionID, agent: 'build', messageID: `msg_${seq}`, id: `call_${seq}`, input: { agent, model, prompt } } as Before
}

describe('probe review-b at 35fa7a0', () => {
  let originalHome: string | undefined
  let home: string
  let root: string

  const setDuels = (rows: DuelRow[]): void => {
    rmSync(join(home, DUEL_DB_FILE), { force: true })
    mkdirSync(join(home, '.local/state/ra-quota/duels'), { recursive: true })
    const db = new Database(join(home, DUEL_DB_FILE), { create: true })
    db.exec('CREATE TABLE duel (id TEXT, role TEXT, repo TEXT, b_route TEXT, b_class TEXT, state TEXT, caller TEXT)')
    for (const value of rows) {
      db.query('INSERT INTO duel (id, role, repo, b_route, b_class, state, caller) VALUES (?, ?, ?, ?, ?, ?, ?)').run(
        value.id,
        value.role,
        value.repo,
        value.b_route,
        value.b_class,
        value.state,
        value.caller,
      )
    }
    db.close()
  }

  async function attempt(event: Before, guard = makeGuard(root)): Promise<string> {
    try {
      await guard.onToolBefore(event)
    } catch (error) {
      return `DENY ${(error as Error).message.split('\n')[0]}`
    }
    const result: { output: string } = { output: 'done' }
    await guard.onToolAfter({ ...event, status: 'completed', result } as Parameters<ReturnType<typeof makeGuard>['onToolAfter']>[0])
    return `ALLOW ${result.output}`
  }

  beforeEach(async () => {
    originalHome = process.env.HOME
    home = mkdtempSync(join(tmpdir(), 'probe-rb-'))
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

  test('P1 off-allowlist trial route without marker is denied', async () => {
    setDuels([row()])
    expect(await attempt(call('measure-review-b-security', OFF, 'Review the diff.'))).toMatch(/^DENY /)
  })

  test('P2 model variants off the allowlist are denied with and without a marker', async () => {
    setDuels([row()])
    for (const model of ['OPENKODO/SUBQ-SAVANT-1.4#HIGH', 'openkodo/subq-savant-1.4#low', 'Openkodo/Off-List-Trial#high']) {
      expect(await attempt(call('measure-review-b-security', model, 'Review the diff.'))).toMatch(/^DENY /)
      expect(await attempt(call('measure-review-b-security', model, brief))).toMatch(/^DENY /)
    }
  })

  test('P3 missing or malformed stage file with an off-allowlist route is denied', async () => {
    setDuels([row()])
    rmSync(join(home, '.config/ra-quota/stages.json'))
    expect(await attempt(call('measure-review-b-security', OFF, 'Review the diff.'))).toMatch(/^DENY /)
    expect(await attempt(call('measure-review-b-security', OFF, brief))).toMatch(/^DENY /)
    writeFileSync(join(home, '.config/ra-quota/stages.json'), '{ broken')
    expect(await attempt(call('measure-review-b-security', OFF, 'Review the diff.'))).toMatch(/^DENY /)
    expect(await attempt(call('measure-review-b-security', OFF, brief))).toMatch(/^DENY /)
  })

  test('P4 invalid markers on an off-allowlist trial route are denied', async () => {
    setDuels([row()])
    const quoted = 'The line "Duel: d-100 side b" appears here.'
    const longer = 'Note: Duel: d-100 side b extra words.'
    const twice = 'Duel: d-100 side b\nDuel: d-101 side b\nReview.'
    const split = 'Duel: d-100\nside b\nReview.'
    for (const prompt of [quoted, longer, twice, split]) {
      expect(await attempt(call('measure-review-b-security', OFF, prompt))).toMatch(/^DENY /)
    }
  })

  test('P5 valid and forged side b on an off-allowlist trial route', async () => {
    const agent = 'measure-review-b-security'
    setDuels([row()])
    expect(await attempt(call(agent, OFF, brief))).toContain('side b of duel d-100')
    setDuels([row({ caller: 'ses_2' })])
    expect(await attempt(call(agent, OFF, brief))).toMatch(/^DENY /)
    setDuels([row({ caller: null })])
    expect(await attempt(call(agent, OFF, brief))).toMatch(/^DENY /)
    setDuels([row()])
    expect(await attempt(call(agent, OFF, brief, 'not-a-session'))).toMatch(/^DENY /)
    setDuels([row(), row()])
    expect(await attempt(call(agent, OFF, brief))).toMatch(/^DENY /)
    for (const state of ['decided', 'void', 'closed']) {
      setDuels([row({ state })])
      expect(await attempt(call(agent, OFF, brief))).toMatch(/^DENY /)
    }
    setDuels([row({ state: 'offered' })])
    expect(await attempt(call(agent, OFF, brief))).toContain('side b of duel d-100')
    setDuels([row({ b_route: 'openkodo/other#high' })])
    expect(await attempt(call(agent, OFF, brief))).toMatch(/^DENY /)
    setDuels([row({ b_route: OFF.toUpperCase() })])
    expect(await attempt(call(agent, OFF, brief))).toMatch(/^DENY /)
    setDuels([row({ b_class: 'established' })])
    expect(await attempt(call(agent, OFF, brief))).toMatch(/^DENY /)
    setDuels([row({ role: 'review-a' })])
    expect(await attempt(call(agent, OFF, brief))).toMatch(/^DENY /)
    setDuels([row({ b_route: OFF_REPO, repo: 'other-repo' })])
    expect(await attempt(call(agent, OFF_REPO, brief))).toContain('side b of duel d-100')
    setDuels([row({ b_route: OFF_REPO, repo: 'reading-advantage-monorepo' })])
    expect(await attempt(call(agent, OFF_REPO, brief))).toMatch(/^DENY /)
  })

  test('P6 ux vision union: off-union trial route denied, union route ordinary, marker rules hold', async () => {
    setDuels([row({ role: 'review-c', b_route: TRIAL })])
    expect(await attempt(call('measure-ux-browser-review', VISIONONLY, 'Open the screenshot and review it.'))).toContain('ALLOW done')
    expect(await attempt(call('measure-ux-browser-review', VISIONONLY, 'Review the diff.'))).toMatch(/^DENY /)
    setDuels([row({ role: 'review-c', b_route: OFF })])
    expect(await attempt(call('measure-ux-browser-review', OFF, 'Open the screenshot and review it.'))).toMatch(/^DENY /)
    expect(await attempt(call('measure-ux-browser-review', OFF, pictureBrief))).toContain('side b of duel d-100')
    setDuels([row({ role: 'review-c', b_route: OFF, caller: 'ses_2' })])
    expect(await attempt(call('measure-ux-browser-review', OFF, pictureBrief))).toMatch(/^DENY /)
  })

  test('P7 allowlisted trial route: no marker allows ordinary, valid marker adds note, invalid marker denies', async () => {
    const agent = 'measure-review-b-security'
    // Move TRIAL onto the review-b allowlist for this probe.
    const routes = JSON.stringify({ roles: { 'review-b': [{ route: ESTABLISHED }, { route: TRIAL }] } })
    writeFileSync(join(home, '.config/ra-quota/routes.json'), routes)
    setDuels([row({ role: 'review-b', b_route: TRIAL })])
    expect(await attempt(call(agent, TRIAL, 'Review the diff.'))).toBe('ALLOW done')
    expect(await attempt(call(agent, TRIAL, brief))).toContain('side b of duel d-100')
    setDuels([row({ role: 'review-b', b_route: TRIAL, caller: 'ses_2' })])
    expect(await attempt(call(agent, TRIAL, brief))).toMatch(/^DENY /)
    const quoted = 'The line "Duel: d-100 side b" appears here.'
    expect(await attempt(call(agent, TRIAL, quoted))).toMatch(/^DENY /)
    const nonMarker = 'Duel: d-100 side c\nReview.'
    expect(await attempt(call(agent, TRIAL, nonMarker))).toBe('ALLOW done')
  })

  test('P8 allowlisted trial route with missing or malformed stage file allows ordinary', async () => {
    const agent = 'measure-review-b-security'
    const routes = JSON.stringify({ roles: { 'review-b': [{ route: ESTABLISHED }, { route: TRIAL }] } })
    writeFileSync(join(home, '.config/ra-quota/routes.json'), routes)
    rmSync(join(home, '.config/ra-quota/stages.json'))
    expect(await attempt(call(agent, TRIAL, 'Review the diff.'))).toBe('ALLOW done')
    writeFileSync(join(home, '.config/ra-quota/stages.json'), 'nope')
    expect(await attempt(call(agent, TRIAL, 'Review the diff.'))).toBe('ALLOW done')
  })

  test('P9 trial-stage route with no stage record and off allowlist is denied', async () => {
    setDuels([row({ b_route: 'openkodo/unrecorded#high' })])
    expect(await attempt(call('measure-review-b-security', 'openkodo/unrecorded#high', brief))).toMatch(/^DENY /)
  })
})

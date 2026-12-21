// A stage `trial` route that is also on the approved routes of its role keeps its ordinary approval when the brief
// has no side b marker (FR-1 as narrowed, F13: the routes file decides; the pick hands out such routes). A brief
// with a valid side b marker gets the trial note. A brief with a marker that fails validation is denied. A trial
// route that is not on the allowlist keeps the side b-only rule.
import { afterEach, beforeEach, describe, expect, test } from 'bun:test'
import { Database } from 'bun:sqlite'
import { mkdirSync, mkdtempSync, rmSync, writeFileSync } from 'node:fs'
import { tmpdir } from 'node:os'
import { join } from 'node:path'
import { DUEL_DB_FILE } from '../src/core/guards'
import type { ToolBeforeEvent } from '../src/hooks/types'
import { makeGuard, tempProject } from './fake'

const TRIAL = 'openkodo/subq-savant-1.4#high'
const ESTABLISHED = 'claude-agent/sonnet#xhigh'
const ROUTES = JSON.stringify({
  roles: {
    'review-a': [{ route: 'claude-agent/opus#high' }, { route: TRIAL }],
    'review-c': [{ route: ESTABLISHED }, { route: TRIAL }],
    'vision-review': [{ route: ESTABLISHED }, { route: TRIAL }],
  },
})
const STAGES = JSON.stringify({
  version: 1,
  routes: {
    [TRIAL]: { stage: 'trial', repos: 'all' },
    [ESTABLISHED]: { stage: 'established', repos: 'all' },
  },
})
const DENY = /not an approved route/
const NOTE = 'is a stage trial route and the side b of duel d-100'
const brief = 'Duel: d-100 side b\nReview the diff at the base sha.'
const picture = 'Duel: d-100 side b\nOpen the screenshot and review it.'

type DuelRow = { id: string; role: string; repo: string; b_route: string; b_class: string; state: string; caller: string | null }

const row = (over: Partial<DuelRow> = {}): DuelRow => ({
  id: 'd-100',
  role: 'review-c',
  repo: 'reading-advantage-monorepo',
  b_route: TRIAL,
  b_class: 'trial',
  state: 'open',
  caller: 'ses_1',
  ...over,
})

const call = (agent: string, model: string | null, prompt: string | null, id = 'call_1', sessionID = 'ses_1'): ToolBeforeEvent => ({
  tool: 'subagent',
  sessionID,
  agent: 'build',
  messageID: 'msg_1',
  id,
  input: { agent, model, prompt },
})

describe('trial stage route on the role allowlist', () => {
  let originalHome: string | undefined
  let home: string
  let root: string

  // Writes the duel table with exactly these rows. The table has no key, so a test can hold two rows of one id.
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

  // Runs one spawn through the before and after hooks and returns the output the agent reads.
  async function run(guard: ReturnType<typeof makeGuard>, event: ToolBeforeEvent): Promise<string> {
    await guard.onToolBefore(event)
    const result: { output: string } = { output: 'done' }
    await guard.onToolAfter({ ...event, status: 'completed', result } as Parameters<typeof guard.onToolAfter>[0])
    return result.output
  }

  beforeEach(async () => {
    originalHome = process.env.HOME
    home = mkdtempSync(join(tmpdir(), 'measure-guard-overlap-'))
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

  describe('ordinary role branch (measure-review-a-correctness, role review-a)', () => {
    test('allow with no note: the trial route on the allowlist with no marker', async () => {
      setDuels([row({ role: 'review-a' })])
      const guard = makeGuard(root)
      const output = await run(guard, call('measure-review-a-correctness', TRIAL, 'Review the diff.'))
      expect(output).toBe('done')
    })

    test('allow with no note: the trial route on the allowlist with no marker and no stage file', async () => {
      rmSync(join(home, '.config/ra-quota/stages.json'))
      const guard = makeGuard(root)
      const output = await run(guard, call('measure-review-a-correctness', TRIAL, 'Review the diff.'))
      expect(output).toBe('done')
    })

    test('allow with no note: the trial route on the allowlist with no marker and a malformed stage file', async () => {
      writeFileSync(join(home, '.config/ra-quota/stages.json'), '{ not json')
      const guard = makeGuard(root)
      const output = await run(guard, call('measure-review-a-correctness', TRIAL, 'Review the diff.'))
      expect(output).toBe('done')
    })

    test('deny: the trial route on the allowlist with a marker of the wrong caller', async () => {
      setDuels([row({ role: 'review-a', caller: 'ses_2' })])
      const guard = makeGuard(root)
      await expect(guard.onToolBefore(call('measure-review-a-correctness', TRIAL, brief))).rejects.toThrow(DENY)
    })

    test('deny: the trial route on the allowlist with a marker and two rows of the duel id', async () => {
      setDuels([row({ role: 'review-a' }), row({ role: 'review-a' })])
      const guard = makeGuard(root)
      await expect(guard.onToolBefore(call('measure-review-a-correctness', TRIAL, brief))).rejects.toThrow(DENY)
    })

    test('deny: a trial route that is not on the allowlist, no marker', async () => {
      const OFF = 'openkodo/off-list-trial#high'
      writeFileSync(join(home, '.config/ra-quota/stages.json'), JSON.stringify({ version: 1, routes: { [OFF]: { stage: 'trial', repos: 'all' } } }))
      const guard = makeGuard(root)
      await expect(guard.onToolBefore(call('measure-review-a-correctness', OFF, 'Review the diff.'))).rejects.toThrow(DENY)
    })

    test('allow with the trial note: the trial route on the allowlist as side b of a valid duel', async () => {
      setDuels([row({ role: 'review-a' })])
      const guard = makeGuard(root)
      const output = await run(guard, call('measure-review-a-correctness', TRIAL, brief))
      expect(output).toContain(NOTE)
    })

    test('allow with no note: an established route on the allowlist', async () => {
      const guard = makeGuard(root)
      const output = await run(guard, call('measure-review-a-correctness', 'claude-agent/opus#high', 'Review the diff.'))
      expect(output).toBe('done')
    })
  })

  describe('review-c branch (measure-review-c-ux-api)', () => {
    test('allow with no note: the trial route on the allowlist with no marker', async () => {
      setDuels([row()])
      const guard = makeGuard(root)
      const output = await run(guard, call('measure-review-c-ux-api', TRIAL, 'Review the diff.'))
      expect(output).toBe('done')
    })

    test('allow with no note: the trial route on the allowlist with no marker and a malformed stage file', async () => {
      writeFileSync(join(home, '.config/ra-quota/stages.json'), '[1,')
      const guard = makeGuard(root)
      const output = await run(guard, call('measure-review-c-ux-api', TRIAL, 'Review the diff.'))
      expect(output).toBe('done')
    })

    test('deny: a trial route that is not on the allowlist, no marker', async () => {
      const OFF = 'openkodo/off-list-trial#high'
      writeFileSync(join(home, '.config/ra-quota/stages.json'), JSON.stringify({ version: 1, routes: { [OFF]: { stage: 'trial', repos: 'all' } } }))
      const guard = makeGuard(root)
      await expect(guard.onToolBefore(call('measure-review-c-ux-api', OFF, 'Review the diff.'))).rejects.toThrow(DENY)
    })

    test('allow with the trial note: side b of a valid duel', async () => {
      setDuels([row()])
      const guard = makeGuard(root)
      const output = await run(guard, call('measure-review-c-ux-api', TRIAL, brief))
      expect(output).toContain(NOTE)
    })

    test('deny: the marker with the wrong caller', async () => {
      setDuels([row({ caller: 'ses_2' })])
      const guard = makeGuard(root)
      await expect(guard.onToolBefore(call('measure-review-c-ux-api', TRIAL, brief))).rejects.toThrow(DENY)
    })

    test('deny: the marker with two rows of the duel id', async () => {
      setDuels([row(), row()])
      const guard = makeGuard(root)
      await expect(guard.onToolBefore(call('measure-review-c-ux-api', TRIAL, brief))).rejects.toThrow(DENY)
    })

    test('deny: the marker with a closed duel', async () => {
      setDuels([row({ state: 'decided' })])
      const guard = makeGuard(root)
      await expect(guard.onToolBefore(call('measure-review-c-ux-api', TRIAL, brief))).rejects.toThrow(DENY)
    })

    test('deny: the marker with a duel whose b route is another model', async () => {
      setDuels([row({ b_route: 'openkodo/other-trial#high' })])
      const guard = makeGuard(root)
      await expect(guard.onToolBefore(call('measure-review-c-ux-api', TRIAL, brief))).rejects.toThrow(DENY)
    })

    test('allow with no note: an established route on the allowlist, no marker', async () => {
      const guard = makeGuard(root)
      const output = await run(guard, call('measure-review-c-ux-api', ESTABLISHED, 'Review the diff.'))
      expect(output).toBe('done')
    })

    test('allow with no note: an established route with a marker that names no duel row', async () => {
      const guard = makeGuard(root)
      const output = await run(guard, call('measure-review-c-ux-api', ESTABLISHED, brief))
      expect(output).toBe('done')
    })

    test('allow with no note: the stage file is missing, so the allowlist decides as before', async () => {
      rmSync(join(home, '.config/ra-quota/stages.json'))
      const guard = makeGuard(root)
      const output = await run(guard, call('measure-review-c-ux-api', TRIAL, 'Review the diff.'))
      expect(output).toBe('done')
    })
  })

  describe('ux browser review branches (measure-ux-browser-review)', () => {
    test('text brief: allow the trial route with no marker and no note, allow it as side b with the note, allow an established route with no note', async () => {
      setDuels([row()])
      const noMarker = await run(makeGuard(root), call('measure-ux-browser-review', TRIAL, 'Review the diff.'))
      expect(noMarker).toBe('done')
      const output = await run(makeGuard(root), call('measure-ux-browser-review', TRIAL, brief))
      expect(output).toContain(NOTE)
      const plain = await run(makeGuard(root), call('measure-ux-browser-review', ESTABLISHED, 'Review the diff.'))
      expect(plain).toBe('done')
    })

    test('picture brief: allow the trial route with no marker and no note, allow it as side b with the note, allow an established route with no note', async () => {
      setDuels([row()])
      const noMarker = await run(makeGuard(root), call('measure-ux-browser-review', TRIAL, 'Open the screenshot.'))
      expect(noMarker).toBe('done')
      const output = await run(makeGuard(root), call('measure-ux-browser-review', TRIAL, picture))
      expect(output).toContain(NOTE)
      const plain = await run(makeGuard(root), call('measure-ux-browser-review', ESTABLISHED, 'Open the screenshot.'))
      expect(plain).toBe('done')
    })

    test('text brief: deny the marker with the wrong caller', async () => {
      setDuels([row({ caller: 'ses_2' })])
      await expect(makeGuard(root).onToolBefore(call('measure-ux-browser-review', TRIAL, brief))).rejects.toThrow(DENY)
    })

    test('text brief: allow with no note when the stage file is missing or malformed', async () => {
      rmSync(join(home, '.config/ra-quota/stages.json'))
      expect(await run(makeGuard(root), call('measure-ux-browser-review', TRIAL, 'Review the diff.'))).toBe('done')
      writeFileSync(join(home, '.config/ra-quota/stages.json'), 'oops')
      expect(await run(makeGuard(root), call('measure-ux-browser-review', TRIAL, 'Review the diff.', 'call_2'))).toBe('done')
    })

    test('picture brief: allow with no note when the stage file is missing or malformed', async () => {
      rmSync(join(home, '.config/ra-quota/stages.json'))
      expect(await run(makeGuard(root), call('measure-ux-browser-review', TRIAL, 'Open the screenshot.'))).toBe('done')
      writeFileSync(join(home, '.config/ra-quota/stages.json'), 'oops')
      expect(await run(makeGuard(root), call('measure-ux-browser-review', TRIAL, 'Open the screenshot.', 'call_2'))).toBe('done')
    })

    test('text and picture briefs: deny a trial route that is not on the allowlist, no marker', async () => {
      const OFF = 'openkodo/off-list-trial#high'
      writeFileSync(join(home, '.config/ra-quota/stages.json'), JSON.stringify({ version: 1, routes: { [OFF]: { stage: 'trial', repos: 'all' } } }))
      await expect(makeGuard(root).onToolBefore(call('measure-ux-browser-review', OFF, 'Review the diff.'))).rejects.toThrow(DENY)
      await expect(makeGuard(root).onToolBefore(call('measure-ux-browser-review', OFF, 'Open the screenshot.'))).rejects.toThrow(DENY)
    })

    test('picture brief: deny the marker with the wrong caller', async () => {
      setDuels([row({ caller: 'ses_2' })])
      await expect(makeGuard(root).onToolBefore(call('measure-ux-browser-review', TRIAL, picture))).rejects.toThrow(DENY)
    })
  })
})

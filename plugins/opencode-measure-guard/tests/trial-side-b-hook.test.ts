// The trial side b spawn path of the measure-guard (FR-1) and the parity of the two guard copies (FR-2).
//
// The file imports no new export, so it fails by assertion at the base: the guard refuses a stage `trial`
// route with "not an approved route" where the contract says the side b of an open duel may start.
// Every case runs in a temporary HOME, and the guard writes nothing in it.
import { afterEach, beforeEach, describe, expect, test } from 'bun:test'
import { Database } from 'bun:sqlite'
import { execFileSync } from 'node:child_process'
import { createHash } from 'node:crypto'
import { existsSync, mkdirSync, mkdtempSync, readFileSync, rmSync, writeFileSync } from 'node:fs'
import { tmpdir } from 'node:os'
import { join } from 'node:path'
import { ROLE_OF_AGENT } from '../src/core/guards'
import type { ToolAfterEvent, ToolBeforeEvent } from '../src/hooks/types'
import { REPO, makeGuard, tempProject } from './fake'

/** The stage `trial` route of the fixture. */
const TRIAL = 'openkodo/subq-savant-1.4#high'
/** A second stage `trial` route, for the "another route" cases. */
const OTHER_TRIAL = 'openkodo/beam-1.0-contributor#high'
/** The repository of the fixture duel. */
const FIXTURE_REPO = 'reading-advantage-monorepo'
/** The duel database, relative to the home folder. */
const DUEL_DB = '.local/state/ra-quota/duels/duels.sqlite'
/** The stage file, relative to the home folder. */
const STAGES_FILE = '.config/ra-quota/stages.json'
/** The refusal text of the spawn-route guard. */
const REFUSAL = 'not an approved route'
/** The note of an allowed trial spawn names the stage and the route. */
const TRIAL_NOTE = /stage\s+`?trial`?\s+route/

/** The unique roles of the route map. */
const ROLES = [...new Set(Object.values(ROLE_OF_AGENT))]

/**
 * The approved routes file of the fixture. Every role of the route map holds one approved route, and no
 * role holds the trial route: a trial route is approved by its stage record, not by the routes file.
 */
const routesText = (): string =>
  JSON.stringify({
    roles: {
      ...Object.fromEntries(ROLES.map(role => [role, [{ route: `approved/${role}` }]])),
      'vision-review': [{ route: 'approved/vision-review' }],
    },
  })

/** The stage file of the fixture: the trial route is a stage `trial` route for every repository. */
const stagesText = (routes: Record<string, unknown> = { [TRIAL]: { stage: 'trial', repos: 'all' } }): string =>
  JSON.stringify({ version: 1, routes })

/** One row of the duel table. */
type DuelRow = { id: string; role: string; repo: string; b_route: string; b_class: string; state: string; caller: string | null }

/** The duel row of the fixture: the side b of an open trial duel for the role `review-c`. */
const row = (over: Partial<DuelRow> = {}): DuelRow => ({
  id: 'd-100',
  role: 'review-c',
  repo: FIXTURE_REPO,
  b_route: TRIAL,
  b_class: 'trial',
  state: 'open',
  caller: 'ses_1',
  ...over,
})

/** The brief of a trial side b spawn. */
const BRIEF = 'Duel: d-100 side b\nReview the diff at the base sha.'

const before = (agent: string, model: string, prompt: string, id = 'call_1', sessionID = 'ses_1'): ToolBeforeEvent => ({
  tool: 'subagent',
  sessionID,
  agent: 'build',
  messageID: 'msg_1',
  id,
  input: { agent, model, prompt },
})

type CompletedEvent = ToolAfterEvent & { status: 'completed' }

const after = (event: ToolBeforeEvent, output = 'done'): CompletedEvent => ({
  tool: event.tool,
  sessionID: event.sessionID,
  agent: event.agent,
  messageID: event.messageID,
  id: event.id,
  input: event.input,
  status: 'completed',
  result: { output },
})

/** The outcome of one spawn call. */
type Outcome = { denied: boolean; message: string; output: string }

/** The error texts of a crash, not of a refusal. */
const CRASH = /SQLITE|ENOENT|EISDIR|no such table|is not a function|TypeError|ReferenceError|Cannot find/

describe('the trial side b spawn path', () => {
  let originalHome: string | undefined
  let home: string
  let root: string

  const writeStages = (text: string): void => {
    mkdirSync(join(home, '.config/ra-quota'), { recursive: true })
    writeFileSync(join(home, STAGES_FILE), text)
  }

  const writeDuel = (rows: readonly DuelRow[]): void => {
    mkdirSync(join(home, '.local/state/ra-quota/duels'), { recursive: true })
    const db = new Database(join(home, DUEL_DB), { create: true })
    db.exec('CREATE TABLE IF NOT EXISTS duel (id TEXT PRIMARY KEY, role TEXT, repo TEXT, b_route TEXT, b_class TEXT, state TEXT, caller TEXT)')
    for (const item of rows) {
      db.query('INSERT OR REPLACE INTO duel (id, role, repo, b_route, b_class, state, caller) VALUES (?, ?, ?, ?, ?, ?, ?)').run(
        item.id,
        item.role,
        item.repo,
        item.b_route,
        item.b_class,
        item.state,
        item.caller,
      )
    }
    db.close()
  }

  const sha256 = (path: string): string => createHash('sha256').update(readFileSync(path)).digest('hex')

  /** Runs one spawn call and reports the decision and the tool output. */
  const runSpawn = async (agent: string, model: string, prompt: string, sessionID = 'ses_1'): Promise<Outcome> => {
    const guard = makeGuard(root)
    const event = before(agent, model, prompt, 'call_1', sessionID)
    let denied = false
    let message = ''
    try {
      await guard.onToolBefore(event)
    } catch (error) {
      denied = true
      message = String(error)
    }
    let output = ''
    if (!denied) {
      const done = after(event)
      await guard.onToolAfter(done)
      output = String(done.result.output)
    }
    return { denied, message, output }
  }

  /** Asserts that the spawn is allowed. The message of a refusal is the failure text. */
  const expectAllowed = (outcome: Outcome): void => {
    expect(outcome.denied ? outcome.message : 'allowed').toBe('allowed')
  }

  /** Asserts that the spawn is refused with the refusal text of the spawn-route guard. */
  const expectRefused = (outcome: Outcome): void => {
    expect(outcome.denied).toBe(true)
    expect(outcome.message).toContain(REFUSAL)
    expect(outcome.message).not.toMatch(CRASH)
  }

  beforeEach(async () => {
    originalHome = process.env.HOME
    home = mkdtempSync(join(tmpdir(), 'measure-guard-trial-hook-'))
    mkdirSync(join(home, '.config/ra-quota'), { recursive: true })
    writeFileSync(join(home, '.config/ra-quota/routes.json'), routesText())
    writeStages(stagesText())
    process.env.HOME = home
    root = await tempProject()
  })

  afterEach(() => {
    if (originalHome === undefined) delete process.env.HOME
    else process.env.HOME = originalHome
    rmSync(home, { recursive: true, force: true })
    rmSync(root, { recursive: true, force: true })
  })

  test('allow: a duel of the same role starts every Measure agent on the trial route', async () => {
    expect(Object.keys(ROLE_OF_AGENT).length).toBeGreaterThanOrEqual(12)
    for (const [agent, role] of Object.entries(ROLE_OF_AGENT)) {
      writeDuel([row({ role })])
      expectAllowed(await runSpawn(agent, TRIAL, BRIEF))
    }
  })

  test('allow: the ux browser review starts with and without a picture brief', async () => {
    expect(ROLE_OF_AGENT['measure-ux-browser-review']).toBe('review-c')
    writeDuel([row({ role: 'review-c' })])
    expectAllowed(await runSpawn('measure-ux-browser-review', TRIAL, BRIEF))
    expectAllowed(await runSpawn('measure-ux-browser-review', TRIAL, `${BRIEF}\nOpen the screenshot.`))
  })

  test('allow: the duel caller starts the side b (control)', async () => {
    writeDuel([row({ caller: 'ses_1' })])
    expectAllowed(await runSpawn('measure-review-c-ux-api', TRIAL, BRIEF, 'ses_1'))
  })

  test('deny: a spawn from another session than the duel caller is refused', async () => {
    writeDuel([row({ caller: 'ses_2' })])
    expectRefused(await runSpawn('measure-review-c-ux-api', TRIAL, BRIEF, 'ses_1'))
    writeDuel([row({ caller: 'ses_1' })])
    expectRefused(await runSpawn('measure-review-c-ux-api', TRIAL, BRIEF, 'ses_2'))
  })

  test('deny: a duel row with a null caller is refused', async () => {
    writeDuel([row({ caller: null })])
    expectRefused(await runSpawn('measure-review-c-ux-api', TRIAL, BRIEF, 'ses_1'))
  })

  test('deny: a duel row with an empty caller is refused', async () => {
    writeDuel([row({ caller: '' })])
    expectRefused(await runSpawn('measure-review-c-ux-api', TRIAL, BRIEF, 'ses_1'))
  })

  test('deny: a duel of another role refuses the spawn', async () => {
    for (const [agent, role] of Object.entries(ROLE_OF_AGENT)) {
      const other = ROLES.find(name => name !== role)
      if (other === undefined) throw new Error(`no other role for ${role}`)
      writeDuel([row({ role: other })])
      expectRefused(await runSpawn(agent, TRIAL, BRIEF))
    }
  })

  test('deny: a marker that is absent, side a, side bravo, or names another duel', async () => {
    const markers = [
      'Review the diff at the base sha.',
      'Duel: d-100 side a\nReview the diff.',
      'Duel: d-100 side bravo\nReview the diff.',
      'Duel: d-1000 side b\nReview the diff.',
    ]
    for (const marker of markers) {
      writeDuel([row()])
      expectRefused(await runSpawn('measure-review-c-ux-api', TRIAL, marker))
    }
  })

  test('deny: a duel row of another route, another model, another class, or another state', async () => {
    const rows: DuelRow[] = [
      row({ b_route: OTHER_TRIAL }),
      row({ b_class: 'free' }),
      row({ b_class: 'candidate' }),
      row({ b_class: 'approved' }),
      row({ b_class: '' }),
      row({ b_class: 'TRIAL' }),
      row({ state: 'decided' }),
      row({ state: 'settled' }),
      row({ state: 'void' }),
      row({ state: 'shadow' }),
      row({ state: '' }),
      row({ state: 'OPEN' }),
    ]
    for (const item of rows) {
      writeDuel([item])
      expectRefused(await runSpawn('measure-review-c-ux-api', TRIAL, BRIEF))
    }
    writeDuel([row()])
    expectRefused(await runSpawn('measure-review-c-ux-api', OTHER_TRIAL, BRIEF))
  })

  test('allow: the state offered starts the side b', async () => {
    writeDuel([row({ state: 'offered' })])
    expectAllowed(await runSpawn('measure-review-c-ux-api', TRIAL, BRIEF))
  })

  test('deny: a stage record that is not trial, or a repository the duel does not cover', async () => {
    const records: Record<string, unknown>[] = [
      { stage: 'candidate', repos: 'all' },
      { stage: 'retired', repos: 'all' },
      { stage: 'approved', repos: 'all' },
      { stage: 'TRIAL', repos: 'all' },
      { stage: 'trial' },
      { stage: 'trial', repos: [] },
      { stage: 'trial', repos: ['other-repo'] },
      { stage: 'trial', repos: ['reading'] },
      { stage: 'trial', repos: FIXTURE_REPO },
      { stage: 'trial', repos: 'all ' },
    ]
    for (const record of records) {
      writeStages(stagesText({ [TRIAL]: record }))
      writeDuel([row()])
      expectRefused(await runSpawn('measure-review-c-ux-api', TRIAL, BRIEF))
    }
  })

  test('deny: a stage file that is not usable', async () => {
    const texts = ['', '{', '[]', 'null', '{"routes":[]}', '{"routes":null}', '{"version":1}']
    for (const text of texts) {
      writeStages(text)
      writeDuel([row()])
      expectRefused(await runSpawn('measure-review-c-ux-api', TRIAL, BRIEF))
    }
  })

  test('deny: broken trial evidence refuses the spawn and throws no other error', async () => {
    // No duel database.
    writeDuel([row()])
    rmSync(join(home, DUEL_DB))
    expectRefused(await runSpawn('measure-review-c-ux-api', TRIAL, BRIEF))

    // A database of garbage bytes.
    mkdirSync(join(home, '.local/state/ra-quota/duels'), { recursive: true })
    writeFileSync(join(home, DUEL_DB), 'this is not a sqlite database')
    expectRefused(await runSpawn('measure-review-c-ux-api', TRIAL, BRIEF))

    // A database without the table `duel`.
    rmSync(join(home, DUEL_DB))
    {
      const db = new Database(join(home, DUEL_DB), { create: true })
      db.exec('CREATE TABLE other (id TEXT)')
      db.close()
    }
    expectRefused(await runSpawn('measure-review-c-ux-api', TRIAL, BRIEF))

    // A database whose `duel` table lacks a column the guard reads.
    rmSync(join(home, DUEL_DB))
    {
      const db = new Database(join(home, DUEL_DB), { create: true })
      db.exec('CREATE TABLE duel (id TEXT PRIMARY KEY)')
      db.close()
    }
    expectRefused(await runSpawn('measure-review-c-ux-api', TRIAL, BRIEF))

    // A stage file that is a folder.
    rmSync(join(home, STAGES_FILE))
    mkdirSync(join(home, STAGES_FILE))
    expectRefused(await runSpawn('measure-review-c-ux-api', TRIAL, BRIEF))
  })

  test('no home folder: the guard reads no route and writes no note that names a trial route', async () => {
    writeDuel([row()])
    delete process.env.HOME
    const outcome = await runSpawn('measure-review-c-ux-api', TRIAL, BRIEF)
    expect(outcome.denied).toBe(false)
    expect(outcome.output).toContain('cannot read the approved routes')
    expect(outcome.output).not.toMatch(TRIAL_NOTE)

    process.env.HOME = home
    rmSync(join(home, '.config/ra-quota/routes.json'))
    const empty = await runSpawn('measure-review-c-ux-api', TRIAL, BRIEF)
    expect(empty.denied).toBe(false)
    expect(empty.output).toContain('cannot read the approved routes')
    expect(empty.output).not.toMatch(TRIAL_NOTE)
  })

  test('read only: the duel database and the stage file keep their hash', async () => {
    writeDuel([row()])
    const dbBefore = sha256(join(home, DUEL_DB))
    const stagesBefore = sha256(join(home, STAGES_FILE))
    expectAllowed(await runSpawn('measure-review-c-ux-api', TRIAL, BRIEF))
    expectRefused(await runSpawn('measure-review-c-ux-api', TRIAL, 'Review the diff.'))
    expect(sha256(join(home, DUEL_DB))).toBe(dbBefore)
    expect(sha256(join(home, STAGES_FILE))).toBe(stagesBefore)
  })

  test('read only: a missing duel database stays missing', async () => {
    writeDuel([row()])
    rmSync(join(home, DUEL_DB))
    await runSpawn('measure-review-c-ux-api', TRIAL, BRIEF)
    await runSpawn('measure-review-c-ux-api', TRIAL, 'Review the diff.')
    expect(existsSync(join(home, DUEL_DB))).toBe(false)
  })

  test('the note of an allowed trial spawn names the duel and the stage', async () => {
    writeDuel([row()])
    const outcome = await runSpawn('measure-review-c-ux-api', TRIAL, BRIEF)
    expectAllowed(outcome)
    expect(outcome.output).toContain('d-100')
    expect(outcome.output).toMatch(TRIAL_NOTE)
  })

  test('no regression: an approved route stays allowed and carries no trial note', async () => {
    writeDuel([row()])
    const outcome = await runSpawn('measure-review-c-ux-api', 'approved/review-c', BRIEF)
    expect(outcome.denied).toBe(false)
    expect(outcome.output).not.toMatch(TRIAL_NOTE)
  })

  test('no regression: an approved route stays allowed when the duel database is missing', async () => {
    const outcome = await runSpawn('measure-review-c-ux-api', 'approved/review-c', BRIEF)
    expect(outcome.denied).toBe(false)
  })

  test('no regression: the refusal of an unapproved normal spawn is unchanged', async () => {
    const outcome = await runSpawn('measure-review-c-ux-api', 'other/model#high', 'Review the diff.')
    expect(outcome.denied).toBe(true)
    expect(outcome.message).toContain(REFUSAL)
    expect(outcome.message).toContain('approved/review-c')
    expect(outcome.message).toContain('ra-quota pick review-c')
  })

  test('deny: a prototype key of the spawn model refuses the spawn', async () => {
    writeStages(stagesText({}))
    for (const model of ['__proto__', 'constructor', 'toString']) {
      writeDuel([row({ b_route: model })])
      expectRefused(await runSpawn('measure-review-c-ux-api', model, BRIEF))
    }
  })

  test('parity: both guard copies hold the trial symbols and stay equal', () => {
    const mod = readFileSync(join(REPO, 'mods/measure-guard/hooks/guards.ts'), 'utf8')
    const plugin = readFileSync(join(REPO, 'plugins/opencode-measure-guard/src/core/guards.ts'), 'utf8')
    expect(mod).toContain('export const trialSideB')
    expect(mod).toContain('export const duelSideBId')
    expect(plugin).toContain('export const trialSideB')
    expect(plugin).toContain('export const duelSideBId')
    expect(plugin).toBe(mod)
  })

  test('parity: the parity check of the plugin passes', () => {
    let failed = false
    try {
      execFileSync('bash', [join(REPO, 'plugins/opencode-measure-guard/scripts/check-parity.sh')], { stdio: 'pipe' })
    } catch {
      failed = true
    }
    expect(failed).toBe(false)
  })
})

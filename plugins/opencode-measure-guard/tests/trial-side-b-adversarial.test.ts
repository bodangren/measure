import { Database } from 'bun:sqlite'
import { afterEach, beforeEach, describe, expect, test } from 'bun:test'
import { createHash } from 'node:crypto'
import { existsSync, mkdirSync, mkdtempSync, readFileSync, rmSync, symlinkSync, writeFileSync } from 'node:fs'
import { tmpdir } from 'node:os'
import { dirname, join } from 'node:path'
import { Guard } from '../src/guard'
import type { ToolBeforeEvent } from '../src/hooks/types'
import { Bypass, Sessions } from '../src/state'
import { fakeStorage, tempProject } from './fake'

const model = 'fixture/trial#high'
const caller = 'ses_trial'
const marker = 'Duel: d-100 side b'
const ux = 'measure-ux-browser-review'
const picture = `${marker}\nRead the screenshot.`
const stage = (repos: unknown, value = 'trial') =>
  JSON.stringify({ routes: { [model]: { stage: value, repos } } })

describe('trial side b: evidence at the spawn hooks', () => {
  let oldHome: string | undefined
  let home: string
  let root: string
  let database: string
  let stages: string
  let guard: Guard
  let sequence = 0

  function change(sql: string, ...values: string[]) {
    const db = new Database(database, { create: true })
    try {
      db.run(sql, ...values)
    } finally {
      db.close()
    }
  }

  function event(prompt = marker, agent = ux, route = model): ToolBeforeEvent {
    return {
      tool: 'subagent', sessionID: caller, agent: 'build', messageID: 'msg_trial',
      id: `call_${++sequence}`, input: { agent, model: route, prompt },
    }
  }

  const hash = () => existsSync(database) ? createHash('sha256').update(readFileSync(database)).digest('hex') : null

  // Use one guard per test. A prior success must not cache authorization or leak a note.
  async function spawn(call: ToolBeforeEvent) {
    const before = hash()
    try {
      await guard.onToolBefore(call)
      const result = { output: 'done' }
      await guard.onToolAfter({ ...call, status: 'completed', result })
      return result.output
    } finally {
      expect(hash()).toBe(before)
    }
  }

  async function refuse(call = event(), role = 'role "review-c"') {
    const input = call.input as { agent?: string; subagent_type?: string }
    const agent = input.agent ?? input.subagent_type
    const firstLine = `measure-guard: "${agent}" names the model "${model}", which is not an approved route of ${role}.`
    const outcome = await spawn(call).catch((error: unknown) => error)
    if (!(outcome instanceof Error)) throw new Error(`Expected a refusal, got: ${outcome}`)
    expect(outcome.message.split('\n').slice(0, 2)).toEqual([firstLine, 'The approved routes are:'])
  }

  async function allow(call = event(), id = 'd-100') {
    expect(await spawn(call)).toContain(`"${model}" is a stage trial route and the side b of duel ${id}, so the guard allowed it.`)
  }

  beforeEach(async () => {
    oldHome = process.env.HOME
    home = mkdtempSync(join(tmpdir(), 'measure-trial-adversarial-'))
    process.env.HOME = home
    root = await tempProject()
    guard = new Guard(root, 'strict', new Sessions(), new Bypass(fakeStorage()), join(home, 'state'))
    stages = join(home, '.config/ra-quota/stages.json')
    database = join(home, '.local/state/ra-quota/duels/duels.sqlite')
    mkdirSync(dirname(database), { recursive: true })
    mkdirSync(dirname(stages), { recursive: true })
    const roles = Object.fromEntries(['review-c', 'vision-review', 'red', 'green', 'record'].map(
      role => [role, [{ route: `approved/${role}` }]],
    ))
    writeFileSync(join(dirname(stages), 'routes.json'), JSON.stringify({ roles }))
    writeFileSync(stages, stage(['measure']))
    change('CREATE TABLE duel (id TEXT PRIMARY KEY, role TEXT, repo TEXT, b_route TEXT, b_class TEXT, state TEXT, caller TEXT)')
    change("INSERT INTO duel VALUES ('d-100', 'review-c', 'measure', ?, 'trial', 'open', ?)", model, caller)
    await allow()
  })

  afterEach(() => {
    if (oldHome === undefined) delete process.env.HOME
    else process.env.HOME = oldHome
    rmSync(home, { recursive: true, force: true })
    rmSync(root, { recursive: true, force: true })
  })

  for (const [label, prompt] of [
    ['text before', `Never use ${marker}`],
    ['text after', `${marker} (example)`],
    ['lookalike colon', 'Duel： d-100 side b'],
    ['lookalike digit', 'Duel: d-1０0 side b'],
    ['zero-width space', `\u200b${marker}`],
    ['zero-width joiner', 'Duel: d-100 side b\u200d'],
    ['internal BOM', 'Duel: \ufeffd-100 side b'],
    ['leading BOM', `\ufeff${marker}`],
    ['trailing BOM on a middle line', `Review.\n${marker}\ufeff\nEnd.`],
    ['internal tab', 'Duel: d-100\tside b'],
    ['wrong case', 'Duel: d-100 side B'],
    ['two fenced markers', `\`\`\`text\n${marker}\nDuel: d-101 side b\n\`\`\``],
    ['zero-padded alias', 'Duel: d-0100 side b'],
    ['overflow', `Duel: d-${'9'.repeat(400)} side b`],
  ] as const) {
    test(`reject the marker: ${label}`, async () => {
      await refuse(event(prompt))
    })
  }

  test('task uses the same caller and marker rules as subagent', async () => {
    const task = { ...event(), tool: 'task', input: { subagent_type: ux, model, prompt: `Review.\r\n\t${marker}\t\r\n` } }
    await allow(task)
    await refuse({ ...task, id: 'other', sessionID: 'ses_other' })
    const { sessionID: _, ...missing } = task
    await refuse({ ...missing, id: 'missing' } as ToolBeforeEvent)
  })

  test('do not trim a stored caller into a match', async () => {
    for (const value of [' ', ` ${caller}`, `${caller}\t`]) {
      change('UPDATE duel SET caller = ?', value)
      await refuse()
    }
  })

  test('a blank caller and a blank event do not identify a session', async () => {
    change("UPDATE duel SET caller = ' '")
    await refuse({ ...event(), sessionID: ' ' })
  })

  test('marker edge whitespace cannot hide a BOM on either side', async () => {
    const padded = (line: string) => event(`Review.\r\n\u0085\t${line}\u3000\r\nEnd.`)
    await allow(padded(marker))
    await refuse(padded(`\ufeff${marker}`))
    await refuse(padded(`${marker}\ufeff`))
  })

  test('concurrent automation calls require the exact caller, including case and run digits', async () => {
    const sessionID = 'ses_aut_A9z_001'
    change('UPDATE duel SET caller = ?', sessionID)
    await Promise.all([
      allow({ ...event(), sessionID }),
      refuse({ ...event(), sessionID: 'ses_aut_A9z_002' }),
      refuse({ ...event(), sessionID: 'ses_aut_A9z_1' }),
      refuse({ ...event(), sessionID: 'ses_aut_a9z_001' }),
    ])
  })

  test('equal automation IDs with invalid segments do not identify a caller', async () => {
    for (const sessionID of ['ses_aut__001', 'ses_aut_A9z_001_', 'ses_aut_A9z_\u0085001', 'ses_aut_A9z_０01']) {
      change('UPDATE duel SET caller = ?', sessionID)
      await refuse({ ...event(), sessionID })
    }
  })

  test('a picture allows an approved vision model but cannot change the trial role', async () => {
    await allow(event(picture))
    change("UPDATE duel SET role = 'vision-review'")
    await refuse()
    await refuse(event(picture), 'roles "review-c" and "vision-review"')
    expect(await spawn(event(picture, ux, 'approved/vision-review'))).toBe('done')
  })

  test('an unknown Measure agent keeps the warning instead of a trial note', async () => {
    expect(await spawn(event(marker, 'measure-unknown'))).toBe(
      'done\n\nmeasure-guard: "measure-unknown" is not in the route map, so the guard did not check its model.',
    )
  })

  for (const [agent, role] of [
    ['measure-mid-red', 'red'], ['measure-jr-green', 'green'], ['measure-closeout', 'record'],
  ] as const) {
    test(`only a matching maker duel admits ${role}`, async () => {
      await refuse(event(marker, agent), `role "${role}"`)
      change('UPDATE duel SET role = ?', role)
      await allow(event(marker, agent))
      await refuse()
    })
  }

  test('another open row cannot supply the state of the named row', async () => {
    change("INSERT INTO duel SELECT 'd-101', role, repo, b_route, b_class, 'offered', caller FROM duel")
    for (const state of ['decided', 'void', 'unknown']) {
      change("UPDATE duel SET state = ? WHERE id = 'd-100'", state)
      await Promise.all([refuse(), allow(event('Duel: d-101 side b'), 'd-101')])
    }
    change("UPDATE duel SET repo = 'other' WHERE id = 'd-101'")
    await refuse(event('Duel: d-101 side b'))
  })

  test('a malformed table with conflicting rows for one id gives no approval', async () => {
    change('ALTER TABLE duel RENAME TO original')
    change('CREATE TABLE duel AS SELECT * FROM original')
    change("INSERT INTO duel SELECT id, role, repo, b_route, b_class, 'void', caller FROM original")
    await refuse()
  })

  test('count matching IDs before checking the caller, even for identical rows', async () => {
    change('ALTER TABLE duel RENAME TO original')
    change('CREATE TABLE duel AS SELECT * FROM original')
    await allow()
    change('INSERT INTO duel SELECT * FROM original')
    await refuse()
    change("UPDATE duel SET caller = 'ses_other' WHERE rowid = 2")
    await refuse()
    await refuse({ ...event(), sessionID: 'ses_other' })
    change("UPDATE duel SET id = 'd-101' WHERE rowid = 2")
    await allow()
    await allow({ ...event('Duel: d-101 side b'), sessionID: 'ses_other' }, 'd-101')
  })

  for (const [label, text] of [
    ['wrong stage', stage('all', 'approved')],
    ['different repo', stage(['measure-other', 'other'])],
    ['uppercase ALL', stage('ALL')],
    ['malformed JSON', stage('all').slice(0, -1)],
    ['missing route', stage('all').replace(model, `${model}-other`)],
  ] as const) {
    test(`a changed stages file revokes the trial allow: ${label}`, async () => {
      writeFileSync(stages, text)
      await refuse()
      expect(readFileSync(stages, 'utf8')).toBe(text)
    })
  }

  test('an unreadable stages file denies even with a valid database', async () => {
    rmSync(stages)
    symlinkSync(stages, stages) // ELOOP also works for a privileged test process.
    await refuse()
  })

  test('a missing database stays absent and non-SQLite bytes stay intact', async () => {
    rmSync(database)
    await refuse()
    expect(existsSync(database)).toBe(false)
    writeFileSync(database, 'not a SQLite database')
    await refuse()
    expect(await spawn(event(marker, ux, 'approved/review-c'))).toBe('done')
  })

  test('a table without the required columns cannot supply a duel', async () => {
    change('DROP TABLE duel')
    change('CREATE TABLE duel (id TEXT PRIMARY KEY)')
    change("INSERT INTO duel VALUES ('d-100')")
    await refuse()
  })

  test('an exclusive lock denies the trial only until rollback', async () => {
    const writer = new Database(database)
    try {
      writer.exec('PRAGMA journal_mode = DELETE; BEGIN EXCLUSIVE')
      await refuse()
      writer.exec('ROLLBACK')
    } finally {
      writer.close()
    }
    await allow()
  })
})

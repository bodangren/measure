// S1: the shared core parses this repository's Measure files and decides like the mod.
import { describe, expect, test } from 'bun:test'
import { readFileSync } from 'node:fs'
import { fixturePlan, fixtureTracks } from './fake'
import { join } from 'node:path'
import { bandLine, parsePlan, parseTracks, position, selectActive, statusLines, taskNote } from '../src/core/parse'
import { editDecision, unshaTasks } from '../src/core/guards'
import type { GuardContext, Plan, Snapshot } from '../src/types'

const REPO = join(import.meta.dir, '..', '..', '..')
// The fixtures: the real files with this track in progress and one [~] task, whatever the repository state.
const TRACKS = fixtureTracks()
const PLAN = fixturePlan()

const snapshotOf = (plan: Plan): Snapshot => {
  const tracks = parseTracks(TRACKS)
  const plans = new Map<string, Plan>([['opencode_plugin_20261021', plan]])
  const entry = selectActive(tracks, plans)
  if (entry === null) throw new Error('no active track')
  return {
    root: REPO,
    hasMeasure: true,
    isRepo: true,
    tracksPath: `${REPO}/measure/tracks.md`,
    tracks,
    active: { entry, planPath: `${REPO}/measure/tracks/opencode_plugin_20261021/plan.md`, plan },
    inProgressCount: tracks.filter(t => t.marker === '~').length,
    parseError: null,
    allow: { folders: [], ignored: [] },
  }
}

describe('parse', () => {
  test('tracks.md lists the OpenCode plugin track as in progress', () => {
    const track = parseTracks(TRACKS).find(t => t.id === 'opencode_plugin_20261021')
    expect(track?.marker).toBe('~')
    expect(track?.folder).toBe('tracks/opencode_plugin_20261021')
  })

  test('plan.md has nine story phases and a [~] task', () => {
    const plan = parsePlan(PLAN)
    expect(plan.phases.length).toBe(9)
    expect(plan.phases[0]?.title).toContain('Phase S1')
    const pos = position(plan)
    expect(pos.phases).toBe(9)
    expect(pos.current?.marker).toBe('~')
  })

  test('the band and the note name the active track and task', () => {
    const snapshot = snapshotOf(parsePlan(PLAN))
    const band = bandLine(snapshot, null)
    expect(band).toContain('OpenCode plugin: measure-guard')
    expect(band).toContain('Phase ')
    expect(taskNote(snapshot, 'guard')).toContain('[~]')
    expect(statusLines(snapshot, null).length).toBeGreaterThan(2)
  })
})

describe('task SHA', () => {
  const plan = parsePlan(
    [
      '## Phase 1: Work',
      '',
      '- [x] Task: Seven plain abcdef0',
      '- [x] Task: Seven backticks `abcdef0`',
      '- [x] Task: Run `PROJECT_TSC` and the scoped lint of Phase 1. Code commit: 80ac5763',
      '- [x] Task: Eight backticks Code commit: `80ac5763`',
      '- [x] Task: Forty plain Records commit: fc4b12038b2f06c4998c7caa69725ca545da4dcd',
      '- [x] Task: Forty backticks Records commit: `fc4b12038b2f06c4998c7caa69725ca545da4dcd`',
      '- [x] Task: Six hex abcdef',
      '- [x] Task: Forty-one hex 0123456789abcdef0123456789abcdef012345678',
      '- [x] Task: Uppercase hex ABCDEF12',
      '- [x] Task: Hex in middle abcdef0 more text',
    ].join('\n'),
  )
  const tasks = plan.phases[0]?.tasks ?? []

  test('a 7-character SHA plain is the sha', () => {
    expect(tasks[0]?.sha).toBe('abcdef0')
  })

  test('a 7-character SHA in backticks is the sha', () => {
    expect(tasks[1]?.sha).toBe('abcdef0')
  })

  test('an 8-character SHA plain after Code commit is the sha', () => {
    expect(tasks[2]?.sha).toBe('80ac5763')
  })

  test('an 8-character SHA in backticks is the sha', () => {
    expect(tasks[3]?.sha).toBe('80ac5763')
  })

  test('a 40-character SHA plain after Records commit is the sha', () => {
    expect(tasks[4]?.sha).toBe('fc4b12038b2f06c4998c7caa69725ca545da4dcd')
  })

  test('a 40-character SHA in backticks is the sha', () => {
    expect(tasks[5]?.sha).toBe('fc4b12038b2f06c4998c7caa69725ca545da4dcd')
  })

  test('6 hex characters at the end give a null sha', () => {
    expect(tasks[6]?.sha).toBeNull()
  })

  test('41 hex characters at the end give a null sha', () => {
    expect(tasks[7]?.sha).toBeNull()
  })

  test('an upper-case hex word of 8 characters gives a null sha', () => {
    expect(tasks[8]?.sha).toBeNull()
  })

  test('a hex word that is not at the end of the line gives a null sha', () => {
    expect(tasks[9]?.sha).toBeNull()
  })

  test('unshaTasks is empty when [x] tasks end with 7, 8, and 40 characters', () => {
    const withShas = parsePlan(
      [
        '## Phase 1: Work',
        '',
        '- [x] Task: Seven abcdef0',
        '- [x] Task: Eight Code commit: 80ac5763',
        '- [x] Task: Forty Records commit: fc4b12038b2f06c4998c7caa69725ca545da4dcd',
      ].join('\n'),
    )
    expect(unshaTasks(withShas)).toEqual([])
  })

  test('unshaTasks holds only the text of an [x] task with no SHA', () => {
    const withShas = parsePlan(
      [
        '## Phase 1: Work',
        '',
        '- [x] Task: Seven abcdef0',
        '- [x] Task: Eight Code commit: 80ac5763',
        '- [x] Task: Forty Records commit: fc4b12038b2f06c4998c7caa69725ca545da4dcd',
        '- [x] Task: No SHA yet',
      ].join('\n'),
    )
    expect(unshaTasks(withShas)).toEqual(['Task: No SHA yet'])
  })
})

describe('guards', () => {
  test('an edit outside measure/ passes with a [~] task and is denied without one', () => {
    const withTask: GuardContext = { snapshot: snapshotOf(parsePlan(PLAN)), mode: 'guard', setupChoice: null, guardsOff: null }
    expect(editDecision(withTask, join(REPO, 'plugins/x.ts'))).toBeNull()
    const noTask = parsePlan(PLAN.replace('- [~] Task', '- [ ] Task'))
    const without: GuardContext = { ...withTask, snapshot: snapshotOf(noTask) }
    const decision = editDecision(without, join(REPO, 'plugins/x.ts'))
    expect(decision?.deny).toContain('[~]')
    expect(editDecision({ ...without, mode: 'advise' }, join(REPO, 'plugins/x.ts'))).toBeNull()
  })
})

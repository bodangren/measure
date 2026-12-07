// S1: the parse rules, on real data and on the edge-case fixtures.
import { describe, expect, test } from 'claude-code/testing'
import {
  currentTask,
  isOpen,
  joinPath,
  parseMode,
  parsePlan,
  parseTracks,
  selectActive,
} from '../hooks/parse'
import { unshaTasks } from '../hooks/guards'
import type { Plan } from '../types'
import { EDGE_PLAN, MEDIARR_REGISTRY, PLAN_ACTIVE_TASK, PLAN_NO_ACTIVE_TASK, TWO_ACTIVE_TRACKS } from './fixtures/plans'
import { BENCHMARK_PLAN, GUARD_PLAN, TRACKS } from './fixtures/real'

const allTasks = (plan: Plan) => plan.phases.flatMap(phase => phase.tasks)

describe('parseMode', () => {
  test('is guard when unset or unknown', () => {
    expect(parseMode(undefined)).toBe('guard')
    expect(parseMode('bogus')).toBe('guard')
    expect(parseMode('advise')).toBe('advise')
    expect(parseMode('strict')).toBe('strict')
  })
})

describe('joinPath', () => {
  test('resolves . and .. segments', () => {
    expect(joinPath('/repo/measure', './tracks/a_1/')).toBe('/repo/measure/tracks/a_1')
    expect(joinPath('/repo/measure/tracks/a_1', '../../workflow.md')).toBe('/repo/measure/workflow.md')
  })
})

describe('parseTracks', () => {
  test('reads numbered entries and a same-line link (the Mediarr registry)', () => {
    const tracks = parseTracks(MEDIARR_REGISTRY)
    expect(tracks.map(t => t.id)).toEqual([
      'chore_home_network_deployment_hardening_20260712',
      'database_migration_strategy_20260713',
      'feature_adult_library_20261107',
      'feature_tv_browse_playback_20261003',
    ])
    expect(tracks.map(t => t.marker)).toEqual(['~', '~', ' ', 'x'])
    expect(tracks[0]).toMatchObject({
      name: 'Home Network Deployment Hardening',
      folder: 'tracks/chore_home_network_deployment_hardening_20260712',
      // The numbered line is line 4 of the fixture (0-based).
      line: 4,
    })
  })

  test('reads both entry formats in the real tracks.md', () => {
    const tracks = parseTracks(TRACKS)
    expect(tracks.map(t => t.id)).toEqual([
      'lessons_learned_20260307',
      'visual_refresh_20260425',
      'scrum_tracks_20260525',
      'graph_integration_20260525',
      'daily_automation_dashboard_20260527',
      'track_dependency_graph_20260527',
      'multi_project_portfolio_view_20260527',
      'agent_performance_benchmarking_20260527',
      'measure_guard_20261004',
    ])
    const visual = tracks.find(t => t.id === 'visual_refresh_20260425')
    expect(visual).toMatchObject({ marker: 'x', name: 'Visual Refresh: Define Unique Identity', folder: 'archive/visual_refresh_20260425' })
    const guard = tracks.find(t => t.id === 'measure_guard_20261004')
    expect(guard).toMatchObject({ marker: '~', folder: 'tracks/measure_guard_20261004' })
    expect(guard?.name).toStartWith('measure-guard')
  })

  test('reads a Link line that sits more than three lines below the track line', () => {
    const md = [
      '- [~] **Track: Long description**',
      '  *One description line.*',
      '  *A second description line.*',
      '  *A third description line.*',
      '  *Link: [./tracks/long_description_20261115/](./tracks/long_description_20261115/)*',
    ].join('\n')
    const tracks = parseTracks(md)
    expect(tracks.map(t => t.id)).toEqual(['long_description_20261115'])
    expect(tracks[0]).toMatchObject({
      marker: '~',
      folder: 'tracks/long_description_20261115',
    })
  })

  test('gives no entry for a track whose Link line belongs to the next track', () => {
    const md = [
      '- [~] **Track: First**',
      '- [x] **Track: Second**',
      '  *Link: [./archive/second_20261115/](./archive/second_20261115/)*',
    ].join('\n')
    const tracks = parseTracks(md)
    expect(tracks.map(t => t.id)).toEqual(['second_20261115'])
    expect(tracks[0]).toMatchObject({ marker: 'x' })
  })

  test('stops the scan at a heading line', () => {
    const md = [
      '- [~] **Track: First**',
      '## Archived Tracks',
      '  *Link: [./archive/first_20261115/](./archive/first_20261115/)*',
    ].join('\n')
    const tracks = parseTracks(md)
    expect(tracks).toEqual([])
  })
})

describe('parsePlan', () => {
  test('counts only top-level lines under Phase headings in the real benchmarking plan', () => {
    const plan = parsePlan(BENCHMARK_PLAN)
    expect(plan.phases.map(p => p.title)).toEqual([
      'Phase 1: Harness',
      'Phase 2: Scoring',
      'Phase 3: Reporting',
      'Phase 4: Verification',
    ])
    expect(plan.phases.map(p => p.tasks.length)).toEqual([3, 3, 3, 3])
    expect(plan.phases[0]?.tasks[0]?.sha).toBe('82b9e67')
    expect(currentTask(plan)).toBeNull()
  })

  test('reads SHAs, checkpoints, and [b] owners in the edge plan', () => {
    const plan = parsePlan(EDGE_PLAN)
    expect(plan.phases.map(p => p.tasks.length)).toEqual([4, 2])
    expect(plan.phases[0]?.checkpoint).toBe('8e8d3fc')
    expect(plan.phases[1]?.checkpoint).toBeNull()
    const tasks = allTasks(plan)
    expect(tasks.map(t => t.sha)).toEqual(['aa591f4', '82b9e67', null, null, null, null])
    expect(tasks[2]?.deferredOwner).toBe('user')
    expect(tasks[3]?.deferredOwner).toBeNull()
    expect(currentTask(plan)?.text).toBe('Task: Write the parser')
  })

  test('a [b] task is open until it has a deferred:<owner> field', () => {
    const tasks = allTasks(parsePlan(EDGE_PLAN))
    expect(tasks.map(isOpen)).toEqual([false, false, false, true, true, true])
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
  const tasks = allTasks(plan)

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

describe('selectActive', () => {
  test('prefers the [~] track whose plan has a [~] task (real data)', () => {
    const plans = new Map([
      ['agent_performance_benchmarking_20260527', parsePlan(BENCHMARK_PLAN)],
      ['measure_guard_20261004', parsePlan(GUARD_PLAN)],
    ])
    expect(selectActive(parseTracks(TRACKS), plans)?.id).toBe('measure_guard_20261004')
  })

  test('selects the second track when only its plan has a [~] task', () => {
    const plans = new Map([
      ['first_1', parsePlan(PLAN_NO_ACTIVE_TASK)],
      ['second_2', parsePlan(PLAN_ACTIVE_TASK)],
    ])
    expect(selectActive(parseTracks(TWO_ACTIVE_TRACKS), plans)?.id).toBe('second_2')
  })

  test('falls back to the first [~] track when no plan has a [~] task', () => {
    const plans = new Map([
      ['first_1', parsePlan(PLAN_NO_ACTIVE_TASK)],
      ['second_2', parsePlan(PLAN_NO_ACTIVE_TASK)],
    ])
    expect(selectActive(parseTracks(TWO_ACTIVE_TRACKS), plans)?.id).toBe('first_1')
  })

  test('is null when no track has [~]', () => {
    const tracks = parseTracks(TWO_ACTIVE_TRACKS).map(t => ({ ...t, marker: 'x' as const }))
    expect(selectActive(tracks, new Map())).toBeNull()
  })
})

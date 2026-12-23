// FR-4, FR-5, FR-8: the column rules, the card, the column view, and the badge.
// Every fixture here is invented text.
import { describe, expect, test } from 'vitest'
import {
  COLUMN_CAP,
  COLUMN_LABELS,
  COLUMNS,
  DONE_SHOWN,
  DONE_WINDOW_DAYS,
  blockedTracks,
  buildBoard,
  cardLabel,
  classifyTrack,
  columnView,
  currentIndex,
  doneSummary,
  nextReady,
  type TrackInput,
} from './board'
import { hasTaskId, parsePlan, taskLabel, tasksOf } from './parse'
import type { Plan } from './types'

const NOW = 1_800_000_000_000
const DAY = 86_400_000

const plan = (md: string): Plan => parsePlan(md)
const tasks = (md: string) => tasksOf(parsePlan(md))

const input = (over: Partial<TrackInput> = {}): TrackInput => ({
  repo: 'invented-repo',
  title: 'Invented track',
  registryMarker: ' ',
  folder: 'tracks/invented_1',
  plan: { kind: 'plan', plan: plan('## Phase 1: Work\n\n- [ ] Task: One\n') },
  lastChange: NOW - 2 * DAY,
  doneDate: null,
  doneSource: null,
  now: NOW,
  ...over,
})

const card = (over: Partial<TrackInput> = {}) => classifyTrack(input(over))

describe('the column contract', () => {
  test('keeps the column order of FR-8', () => {
    expect(COLUMNS).toEqual(['planned', 'in-progress', 'blocked', 'waiting', 'done'])
  })

  test('gives each column its label', () => {
    expect(COLUMN_LABELS).toEqual({
      planned: 'Planned',
      'in-progress': 'In progress',
      blocked: 'Waits for PM',
      waiting: 'Waits for Daniel',
      done: 'Done',
    })
  })

  test('caps a column at 8 cards and the Done group at 5', () => {
    expect(COLUMN_CAP).toBe(8)
    expect(DONE_SHOWN).toBe(5)
  })
})

describe('currentIndex', () => {
  test('takes the first [~] task', () => {
    expect(currentIndex(tasks('## Phase 1: A\n\n- [x] Task: One\n- [~] Task: Two\n- [ ] Task: Three\n'))).toBe(1)
  })

  test('takes the first [~] task even when it sits before the last done task', () => {
    expect(currentIndex(tasks('## Phase 1: A\n\n- [~] Task: One\n- [x] Task: Two\n'))).toBe(0)
  })

  test('takes the first open task that is ahead when no task is [~]', () => {
    expect(currentIndex(tasks('## Phase 1: A\n\n- [x] Task: One\n- [ ] Task: Two\n- [ ] Task: Three\n'))).toBe(1)
  })

  test('never takes a skipped task', () => {
    const md = '## Phase 1: A\n\n- [ ] Task: One\n- [x] Task: Two\n- [ ] Task: Three\n'
    expect(currentIndex(tasks(md))).toBe(2)
    expect(currentIndex(tasks('## Phase 1: A\n\n- [ ] Task: One\n- [x] Task: Two\n'))).toBeNull()
  })

  test('is null when every task is closed', () => {
    expect(currentIndex(tasks('## Phase 1: A\n\n- [x] Task: One\n'))).toBeNull()
  })
})

describe('R1: a done track', () => {
  test('is Done from the registry marker x', () => {
    const done = card({ registryMarker: 'x', doneDate: '2026-03-04', doneSource: 'registry' })
    expect(done).toMatchObject({
      column: 'done',
      position: null,
      marker: null,
      taskText: null,
      note: null,
      line: null,
      doneDate: '2026-03-04',
      doneSource: 'registry',
    })
  })

  test('is Done from an archive folder', () => {
    const done = card({ folder: 'archive/invented_2', doneDate: '2026-03-03', doneSource: 'folder' })
    expect(done.column).toBe('done')
    expect(done.doneSource).toBe('folder')
  })
})

describe('R2: a track with no readable task', () => {
  test('is Planned with the note No plan.', () => {
    const track = card({ plan: { kind: 'missing' } })
    expect(track).toMatchObject({ column: 'planned', note: 'No plan.', line: null, position: null })
  })

  test('is In progress with the note No plan. when the marker is ~', () => {
    const track = card({ plan: { kind: 'missing' }, registryMarker: '~' })
    expect(track).toMatchObject({ column: 'in-progress', note: 'No plan.' })
  })

  test('is Blocked with the registry line when the marker is b', () => {
    const track = card({ plan: { kind: 'missing' }, registryMarker: 'b' })
    expect(track).toMatchObject({ column: 'blocked', note: 'No plan.', line: 'Registry marker [b].' })
  })

  test('is In progress with the note Plan unreadable when the read fails', () => {
    const track = card({ plan: { kind: 'unreadable' }, registryMarker: '~' })
    expect(track).toMatchObject({ column: 'in-progress', note: 'Plan unreadable', line: null })
  })

  test('is Planned for a plan with no task under a Phase heading', () => {
    const track = card({ plan: { kind: 'plan', plan: plan('# Plan: prose only\n\n- [x] Not a task\n') } })
    expect(track.column).toBe('planned')
    expect(track.position).toBeNull()
  })
})

describe('User Manual Verification and GATE text make no Daniel card', () => {
  const gate = '## Phase 1: A\n\n- [x] Task: One\n- [ ] Task: End User Manual Verification\n'

  test('a User Manual Verification task is an ordinary next task', () => {
    const track = card({ plan: { kind: 'plan', plan: plan(gate) }, lastChange: NOW - 14 * DAY })
    expect(track).toMatchObject({
      column: 'planned',
      line: null,
      marker: ' ',
      note: null,
    })
    expect(track.position).toMatchObject({ phase: 1, phases: 1, task: 2, tasks: 2 })
    expect(track.reason).toBe('Next in line: Task: End User Manual Verification')
    expect(cardLabel(track)).toBeNull()
  })

  test('is ordinary for a GATE body', () => {
    const md = '## Phase 1: A\n\n- [x] Task: One\n- [ ] Task 1.5: GATE. PM look, then Daniel accepts the look.\n'
    const track = card({ plan: { kind: 'plan', plan: plan(md) } })
    expect(track.column).toBe('planned')
    expect(track.reason).toContain('Next in line:')
    expect(cardLabel(track)).toBeNull()
  })

  test('gives an ordinary card at 14 days plus one millisecond', () => {
    const track = card({ plan: { kind: 'plan', plan: plan(gate) }, lastChange: NOW - 14 * DAY - 1 })
    expect(track).toMatchObject({ column: 'planned', line: null })
  })

  test('gives an ordinary card with an older or unknown age', () => {
    expect(card({ plan: { kind: 'plan', plan: plan(gate) }, lastChange: NOW - 20 * DAY }).column).toBe('planned')
    expect(card({ plan: { kind: 'plan', plan: plan(gate) }, lastChange: null }).column).toBe('planned')
  })

  test('wins no Daniel card over an open [b] task', () => {
    const md = [
      '## Phase 1: A',
      '',
      '- [x] Task: One',
      '- [b] Task: Two',
      '- [ ] Task: Three User Manual Verification',
      '',
    ].join('\n')
    expect(card({ plan: { kind: 'plan', plan: plan(md) } }).column).toBe('blocked')
  })

  test('does not skip a User Manual Verification task', () => {
    const md = [
      '## Phase 1: A',
      '',
      '- [ ] Task: One User Manual Verification',
      '- [x] Task: Two',
      '- [ ] Task: Three',
      '',
    ].join('\n')
    const track = card({ plan: { kind: 'plan', plan: plan(md) } })
    expect(track.column).toBe('planned')
    expect(track.line).toBeNull()
  })
})

describe('R3b: an open [b] task', () => {
  test('keeps a [~] task on a [ ] track line out of In progress', () => {
    const md = '## Phase 1: A\n\n- [x] Task: One\n- [b] Task: Two\n- [~] Task: Three\n'
    const track = card({ plan: { kind: 'plan', plan: plan(md) } })
    expect(track).toMatchObject({
      column: 'planned',
      state: 'running',
      line: null,
      marker: '~',
      reason: 'Running: Task: Three',
    })
    expect(track.position).toMatchObject({ task: 3 })
  })

  test('is Blocked with no position when the [b] task is skipped', () => {
    const md = '## Phase 1: A\n\n- [b] Task: One\n- [x] Task: Two\n'
    const track = card({ plan: { kind: 'plan', plan: plan(md) } })
    expect(track).toMatchObject({
      column: 'blocked',
      line: 'Task: One',
      position: null,
      marker: null,
      taskText: null,
      note: '1 open task, no current task.',
    })
  })

  test('does not apply to a closed [b] task', () => {
    const md = '## Phase 1: A\n\n- [x] Task: One\n- [b] Task: Two deferred:later-track\n- [~] Task: Three\n'
    expect(card({ plan: { kind: 'plan', plan: plan(md) } }).column).toBe('planned')
  })
})

describe('R3c and R3d: the current task decides', () => {
  test('is Planned for a [~] current task on a [ ] track line', () => {
    const md = '## Phase 1: A\n\n- [x] Task: One\n- [~] Task: Two\n'
    const track = card({ plan: { kind: 'plan', plan: plan(md) } })
    expect(track).toMatchObject({ column: 'planned', marker: '~', line: null, note: null })
  })

  test('is Blocked with the registry line when the current task is [ ] and the marker is b', () => {
    const md = '## Phase 1: A\n\n- [ ] Task: One\n'
    expect(card({ plan: { kind: 'plan', plan: plan(md) }, registryMarker: 'b' })).toMatchObject({
      column: 'blocked',
      line: 'Registry marker [b].',
    })
  })

  test('is In progress when the current task is [ ] and the marker is ~', () => {
    const md = '## Phase 1: A\n\n- [ ] Task: One\n'
    expect(card({ plan: { kind: 'plan', plan: plan(md) }, registryMarker: '~' }).column).toBe('in-progress')
  })

  test('is Planned when the current task is [ ] and a task is [x] on a [ ] track line', () => {
    const md = '## Phase 1: A\n\n- [x] Task: One\n- [ ] Task: Two\n'
    expect(card({ plan: { kind: 'plan', plan: plan(md) } }).column).toBe('planned')
  })

  test('is Planned when the current task is [ ] and no task is [x]', () => {
    const md = '## Phase 1: A\n\n- [ ] Task: One\n- [ ] Task: Two\n'
    expect(card({ plan: { kind: 'plan', plan: plan(md) } }).column).toBe('planned')
  })

  test('never puts a [ ] track line in In progress', () => {
    const done = '## Phase 1: A\n\n- [x] Task: One\n- [ ] Task: Two\n'
    expect(card({ plan: { kind: 'plan', plan: plan(done) } }).column).toBe('planned')
    const tilde = '## Phase 1: A\n\n- [x] Task: One\n- [~] Task: Two\n'
    expect(card({ plan: { kind: 'plan', plan: plan(tilde) } }).column).toBe('planned')
  })
})

describe('R4: no current task', () => {
  const closed = (owner: string) => `## Phase 1: A\n\n- [x] Task: One \`aaaaaaa\`\n- [b] Task: Two deferred:${owner}\n`

  test('a four-gate owner without a Task id is Waits for PM with the gate reason', () => {
    const track = card({ plan: { kind: 'plan', plan: plan(closed('spend')) } })
    expect(track).toMatchObject({
      column: 'blocked',
      line: 'Task: Two deferred:spend',
      position: null,
      note: 'All tasks closed.',
      reason: 'Waits for PM: gate without a Task: open the Task or decide it',
    })
  })

  test('no owner token makes a Daniel card without a Task id', () => {
    for (const owner of ['spend', 'thai', 'deletion', 'public', 'daniel-deploy', 'manual', 'paid', 'public-date', 'proof', 'sudo']) {
      expect(card({ plan: { kind: 'plan', plan: plan(closed(owner)) } }).column).toBe('blocked')
    }
  })

  test('is Blocked for a closed [b] task with another token', () => {
    for (const owner of ['pm', 'phikul', 'later-track', 'track-owner']) {
      const track = card({ plan: { kind: 'plan', plan: plan(closed(owner)) } })
      expect(track.column).toBe('blocked')
      expect(track.line).toBe(`Task: Two deferred:${owner}`)
    }
  })

  test('is Waits for PM with the note All tasks closed. when no task is open', () => {
    const track = card({ plan: { kind: 'plan', plan: plan('## Phase 1: A\n\n- [x] Task: One\n') } })
    expect(track).toMatchObject({
      column: 'blocked',
      state: 'waits-pm',
      reason: 'Waits for PM: All tasks closed.',
      position: null,
      note: 'All tasks closed.',
    })
  })
})

describe('the two real plan shapes', () => {
  const daily = [
    '## Phase 1: A',
    '',
    '- [x] Task: One',
    '',
    '## Phase 2: B',
    '',
    '- [x] Task: Two',
    '',
    '## Phase 3: C',
    '',
    '- [x] Task: Three',
    '',
    '## Phase 4: D',
    '',
    '- [x] Task: Four',
    '',
    '## Phase 5: E',
    '',
    '- [x] Task: Five',
    '',
    '## Phase 6: F',
    '',
    '- [x] Task: Six',
    '- [b] Task: Seven',
    '',
    '## Phase 7: G',
    '',
    '- [x] Task: Eight',
    '- [ ] Task: Nine',
    '',
    '## Phase 8: H',
    '',
    '- [x] Task: Ten',
    '- [ ] Task: Eleven',
    '- [x] Task: Twelve',
    '',
  ].join('\n')


  test('an open [b] behind the last done task gives Blocked with no position', () => {
    const track = card({ plan: { kind: 'plan', plan: plan(daily) } })
    expect(track).toMatchObject({
      column: 'blocked',
      line: 'Task: Seven',
      position: null,
      marker: null,
      taskText: null,
      note: '3 open tasks, no current task.',
    })
  })
})

  const mastery = [
    '## Phase 1: A',
    '',
    '- [x] Task: One',
    '- [ ] Task: End User Manual Verification one',
    '',
    '## Phase 2: B',
    '',
    '- [x] Task: Two',
    '- [ ] Task: End User Manual Verification two',
    '',
    '## Phase 3: C',
    '',
    '- [x] Task: Three',
    '- [ ] Task: End User Manual Verification three',
    '',
    '## Phase 4: D',
    '',
    '- [x] Task: Four',
    '- [ ] Task: End User Manual Verification four',
    '',
    '## Phase 5: E',
    '',
    '- [x] Task: Five',
    '- [ ] Task: End User Manual Verification five',
    '',
    '## Phase 6: F',
    '',
    '- [x] Task: Six',
    '',
  ].join('\n')

describe('skipped verification tasks stay ordinary', () => {
  test('five skipped verification tasks give In progress with the count note', () => {
    const track = card({ plan: { kind: 'plan', plan: plan(mastery) }, registryMarker: '~' })
    expect(track).toMatchObject({
      column: 'in-progress',
      position: null,
      line: null,
      note: '5 open tasks, no current task.',
    })
  })

  test('the same plan with the registry marker x is Done', () => {
    expect(card({ plan: { kind: 'plan', plan: plan(mastery) }, registryMarker: 'x' }).column).toBe('done')
  })
})

describe('the four gates with a Task id', () => {
  const TASK_ID = 'NjBxVXEzVDVVQzJzZ0pKTg'

  test.each([
    ['spend', 'paid spend'],
    ['thai', 'Thai check'],
    ['deletion', 'deletion'],
    ['public', 'public date'],
  ])('[b] deferred:%s with a Task id makes a Daniel card', (owner, gate) => {
    const track = card({
      plan: {
        kind: 'plan',
        plan: plan(`## Phase 1: A\n\n- [x] Task: One \`aaaaaaa\`\n- [b] Task: Wait deferred:${owner} Task ${TASK_ID}\n`),
      },
    })
    expect(track.column).toBe('waiting')
    expect(track.state as string).toBe('waits-daniel')
    expect(track.reason).toContain(`Waits for Daniel: ${gate}`)
    expect(track.reason).not.toContain('undefined')
  })

  const gateCard = (lines: string) =>
    card({
      plan: { kind: 'plan', plan: plan(`## Phase 1: A\n\n- [x] Task: One \`aaaaaaa\`\n${lines}\n`) },
    })

  test.each([
    ['a mixed-case id with no digit', 'bjhDdTFPeFMwTGltYzBRWA'],
    ['a short id with a digit', 'abcde12345'],
  ])('%s makes a Daniel card', (_name, id) => {
    expect(gateCard(`- [b] Task: Wait deferred:spend Task ${id}`).state as string).toBe('waits-daniel')
  })

  test('a mixed-case id with no digit on an indented continuation line counts', () => {
    expect(hasTaskId('Task: Wait deferred:thai\n  Task bjhDdTFPeFMwTGltYzBRWA')).toBe(true)
  })

  test.each(['some-long-lowercase-name-here', 'some_long_lowercase_name_here', 'Implementation'])(
    'Task %s is not a Task id',
    word => {
      const track = gateCard(`- [b] Task: Wait deferred:spend Task ${word}`)
      expect(track.reason).toBe('Waits for PM: gate without a Task: open the Task or decide it')
    },
  )

  test('a gate line without a Task id is Waits for PM with the gate reason', () => {
    const track = card({
      plan: {
        kind: 'plan',
        plan: plan('## Phase 1: A\n\n- [x] Task: One `aaaaaaa`\n- [b] Task: Wait deferred:spend\n'),
      },
    })
    expect(track.column).toBe('blocked')
    expect(track.reason).toBe('Waits for PM: gate without a Task: open the Task or decide it')
  })

  test('[b] deferred:deploy with a Task id is Waits for PM, not Daniel', () => {
    const track = card({
      plan: {
        kind: 'plan',
        plan: plan(`## Phase 1: A\n\n- [x] Task: One \`aaaaaaa\`\n- [b] Task: Deploy deferred:deploy Task ${TASK_ID}\n`),
      },
    })
    expect(track.column).toBe('blocked')
    expect(track.reason).not.toContain('Daniel')
  })

  test('a plan number with deferred:spend and no id is Waits for PM', () => {
    const track = card({
      plan: {
        kind: 'plan',
        plan: plan('## Phase 1: A\n\n- [x] Task: One `aaaaaaa`\n- [b] Task 1.5: Wait deferred:spend\n'),
      },
    })
    expect(track.column).toBe('blocked')
    expect(track.reason).toBe('Waits for PM: gate without a Task: open the Task or decide it')
  })

  test('a lone User Manual Verification task makes no Daniel card and no Daniel total', () => {
    const umv = input({
      plan: {
        kind: 'plan',
        plan: plan('## Phase 1: A\n\n- [x] Task: One `aaaaaaa`\n- [ ] Task: Two User Manual Verification\n'),
      },
      lastChange: NOW,
    })
    const boards = [buildBoard('invented-a', [umv])]
    expect(classifyTrack(umv).column).not.toBe('waiting')
    expect(blockedTracks(boards)).toBe(0)
  })
})

describe('a folder with no registry entry', () => {
  test('follows the plan and is not registered', () => {
    const md = '## Phase 1: A\n\n- [x] Task: One\n- [ ] Task: Two\n'
    const track = card({ plan: { kind: 'plan', plan: plan(md) }, registryMarker: null })
    expect(track).toMatchObject({ column: 'in-progress', registered: false, title: 'Invented track' })
  })

  test('is Planned for a plan with no task', () => {
    const track = card({ plan: { kind: 'plan', plan: plan('# Plan: prose only\n') }, registryMarker: null })
    expect(track.column).toBe('planned')
  })
})

describe('buildBoard', () => {
  test('keeps the input order and sets the repo', () => {
    const board = buildBoard('invented-repo', [
      input({ title: 'First' }),
      input({ title: 'Second', registryMarker: 'x' }),
    ])
    expect(board.repo).toBe('invented-repo')
    expect(board.cards.map(one => one.title)).toEqual(['First', 'Second'])
  })
})

describe('columnView', () => {
  const boardOf = (count: number, over: (index: number) => Partial<TrackInput> = () => ({})) =>
    buildBoard(
      'invented-repo',
      Array.from({ length: count }, (_value, index) =>
        input({ title: `Card ${index}`, lastChange: NOW - index * DAY, ...over(index) }),
      ),
    )

  test('caps the shown cards at 8 and counts the hidden ones', () => {
    const view = columnView(boardOf(10), 'planned', false, false, NOW)
    expect(view).toMatchObject({ column: 'planned', label: 'Planned', total: 10, hidden: 2 })
    expect(view.shown.length).toBe(8)
  })

  test('shows every card when expanded', () => {
    const view = columnView(boardOf(10), 'planned', true, false, NOW)
    expect(view).toMatchObject({ total: 10, hidden: 0 })
    expect(view.shown.length).toBe(10)
  })

  test('sorts the newest card first and an unknown change last', () => {
    const board = buildBoard('invented-repo', [
      input({ title: 'Old', lastChange: NOW - 5 * DAY }),
      input({ title: 'Unknown', lastChange: null }),
      input({ title: 'New', lastChange: NOW - DAY }),
      input({ title: 'Tie', lastChange: NOW - DAY }),
    ])
    const view = columnView(board, 'planned', true, false, NOW)
    expect(view.shown.map(one => one.title)).toEqual(['New', 'Tie', 'Old', 'Unknown'])
  })

  test('holds the stale cards of Planned and In progress in their own group', () => {
    const board = buildBoard('invented-repo', [
      ...Array.from({ length: 10 }, (_value, index) => input({ title: `Live ${index}`, lastChange: NOW - index * DAY })),
      input({ title: 'Stale one', lastChange: NOW - 31 * DAY }),
      input({ title: 'Stale two', lastChange: NOW - 40 * DAY }),
    ])
    const view = columnView(board, 'planned', false, true, NOW)
    expect(view.stale.map(one => one.title)).toEqual(['Stale one', 'Stale two'])
    expect(view.staleOpen).toBe(true)
    expect(view).toMatchObject({ total: 12, hidden: 2 })
    expect(view.shown.length).toBe(8)
  })

  test('keeps a card at exactly 30 days out of the stale group', () => {
    const board = buildBoard('invented-repo', [
      input({ title: 'At the line', lastChange: NOW - 30 * DAY }),
      input({ title: 'Just over', lastChange: NOW - 30 * DAY - 1 }),
    ])
    const view = columnView(board, 'planned', false, false, NOW)
    expect(view.stale.map(one => one.title)).toEqual(['Just over'])
  })

  test('gives an empty column no card', () => {
    const view = columnView(buildBoard('invented-repo', [input({ registryMarker: 'x' })]), 'planned', false, false, NOW)
    expect(view).toMatchObject({ total: 0, hidden: 0 })
    expect(view.shown).toEqual([])
    expect(view.stale).toEqual([])
  })

  test('keeps Done out of the stale group and ignores expanded', () => {
    const board = buildBoard('invented-repo', [
      input({ title: 'Done one', registryMarker: 'x', folder: 'archive/done_1', lastChange: null }),
      input({ title: 'Done two', registryMarker: 'x', folder: 'archive/done_2', lastChange: null }),
    ])
    const closed = columnView(board, 'done', false, false, NOW)
    const open = columnView(board, 'done', true, false, NOW)
    expect(closed.total).toBe(2)
    expect(closed.stale).toEqual([])
    expect(open.total).toBe(closed.total)
    expect(open.hidden).toBe(0)
  })
})

describe('blockedTracks', () => {
  test('counts the Waits for Daniel cards of every board', () => {
    const waiting = input({
      plan: {
        kind: 'plan',
        plan: plan(
          '## Phase 1: A\n\n- [x] Task: One `aaaaaaa`\n- [b] Task: Wait deferred:spend Task NjBxVXEzVDVVQzJzZ0pKTg\n',
        ),
      },
      lastChange: NOW,
    })
    const boards = [
      buildBoard('invented-a', [waiting, input({ registryMarker: 'x' })]),
      buildBoard('invented-b', [waiting, waiting]),
    ]
    expect(blockedTracks(boards)).toBe(3)
  })

  test('ignores ordinary tasks that are not the four gates', () => {
    const ordinary = input({
      plan: {
        kind: 'plan',
        plan: plan('## Phase 1: A\n\n- [x] Task: One `aaaaaaa`\n- [ ] Task: Two User Manual Verification\n'),
      },
      lastChange: NOW,
    })
    expect(blockedTracks([buildBoard('invented-a', [ordinary])])).toBe(0)
  })
})

describe('cardLabel', () => {
  test('gives no label to any card (FR-13)', () => {
    const blocked = card({ plan: { kind: 'missing' }, registryMarker: 'b' })
    const manual = card({
      plan: {
        kind: 'plan',
        plan: plan('## Phase 1: A\n\n- [x] Task: One\n- [ ] Task: Two User Manual Verification\n'),
      },
    })
    const gate = card({
      plan: { kind: 'plan', plan: plan('## Phase 1: A\n\n- [x] Task: One\n- [ ] Task 1.5: GATE. PM look\n') },
    })
    expect(cardLabel(blocked)).toBeNull()
    expect(cardLabel(manual)).toBeNull()
    expect(cardLabel(gate)).toBeNull()
    expect(cardLabel(card({ registryMarker: 'x' }))).toBeNull()
    expect(cardLabel(card())).toBeNull()
  })
})

describe('FR-16, D2: the Done group', () => {
  const utcDate = (ms: number) => new Date(ms).toISOString().slice(0, 10)

  const done = (title: string, days: number | null, over: Partial<TrackInput> = {}) =>
    input({
      title,
      registryMarker: 'x',
      folder: 'archive/done_1',
      lastChange: days === null ? null : NOW - days * DAY,
      ...over,
    })

  test('holds the window of 14 days', () => {
    expect(DONE_WINDOW_DAYS).toBe(14)
  })

  test('marks a Done track under tracks/ as not archived', () => {
    const kept = classifyTrack(input({ registryMarker: 'x', folder: 'tracks/kept_1' }))
    const moved = classifyTrack(input({ registryMarker: 'x', folder: 'archive/moved_2' }))
    expect(kept).toMatchObject({ column: 'done', archived: false })
    expect(moved).toMatchObject({ column: 'done', archived: true })
  })

  test('marks a Done card with no folder as not archived', () => {
    const none = classifyTrack(input({ registryMarker: 'x', folder: null }))
    expect(none).toMatchObject({ column: 'done', archived: false })
  })

  test('shows the 5 newest closed tracks, newest first', () => {
    const board = buildBoard(
      'invented-repo',
      [7, 1, 3, 5, 2, 4, 6].map(days => done(`Done ${days}`, days)),
    )
    const summary = doneSummary(board, NOW)
    expect(summary.shown.map(one => one.title)).toEqual(['Done 1', 'Done 2', 'Done 3', 'Done 4', 'Done 5'])
    expect(summary.more).toBe(2)
  })

  test('keeps a track closed exactly 14 days ago and drops one at 15 days', () => {
    const board = buildBoard('invented-repo', [done('Inside', 14), done('Outside', 15)])
    expect(doneSummary(board, NOW).shown.map(one => one.title)).toEqual(['Inside'])
  })

  test('keeps out a Done track with no closed date', () => {
    const board = buildBoard('invented-repo', [done('No date', null)])
    const summary = doneSummary(board, NOW)
    expect(summary.shown).toEqual([])
    expect(summary.more).toBe(1)
  })

  test('takes the closed date of the card from doneDate when no file time is known', () => {
    const board = buildBoard('invented-repo', [
      done('Recent', null, { doneDate: utcDate(NOW - 3 * DAY), doneSource: 'folder' }),
      done('Old', null, { doneDate: utcDate(NOW - 40 * DAY), doneSource: 'folder' }),
    ])
    expect(doneSummary(board, NOW).shown.map(one => one.title)).toEqual(['Recent'])
  })

  test('keeps card order for an equal closed time', () => {
    const board = buildBoard('invented-repo', [done('First', 2), done('Second', 2)])
    expect(doneSummary(board, NOW).shown.map(one => one.title)).toEqual(['First', 'Second'])
  })

  test('counts the archived and the not archived Done tracks', () => {
    const board = buildBoard('invented-repo', [
      done('Archive one', 1),
      done('Archive two', 2, { folder: 'archive/other_2' }),
      done('Kept', 3, { folder: 'tracks/kept_3' }),
    ])
    const summary = doneSummary(board, NOW)
    expect(summary.archived).toBe(2)
    expect(summary.notArchived).toBe(1)
    expect(summary.more).toBe(0)
  })

  test('counts only the Done cards', () => {
    const board = buildBoard('invented-repo', [done('Done', 1), input({ title: 'Planned' })])
    const summary = doneSummary(board, NOW)
    expect(summary.archived).toBe(1)
    expect(summary.notArchived).toBe(0)
    expect(summary.more).toBe(0)
  })
})

describe('shelved tracks', () => {
  test('a shelved track with done tasks is planned, not In progress, Waits for PM, or Done', () => {
    const shelved = card({
      shelved: 'shelved, not done',
      plan: { kind: 'plan', plan: plan('## Phase 1: Work\n\n- [x] Task: One\n- [b] Task: Two deferred:forge\n') },
    })
    expect(shelved.column).toBe('planned')
    expect(shelved.state).toBe('next')
    expect(shelved.reason).toBe('Shelved: shelved, not done')
  })

  test('a done track under the Shelved heading stays done', () => {
    expect(card({ shelved: 'shelved', registryMarker: 'x' }).column).toBe('done')
  })
})

describe('nextReady (FR-1)', () => {
  const READY_TASK =
    'Task: Decide and fix the invented level list of the test page so no MISSING_MESSAGE is logged in en and th; record the commit sha and a server log check.'

  const standing = (over: Partial<TrackInput> = {}): TrackInput =>
    input({
      title: 'Invented Standing Track',
      registryMarker: '~',
      plan: {
        kind: 'plan',
        plan: plan(
          '## Phase 1: Work\n\n- [x] Task: One\n- [x] Task: Two\n- [b] Task: Daily routine: repeat invented work deferred:invented-owner\n',
        ),
      },
      lastChange: NOW - 3 * DAY,
      ...over,
    })

  const running = (over: Partial<TrackInput> = {}): TrackInput =>
    input({
      title: 'Invented Standing Track',
      registryMarker: '~',
      plan: {
        kind: 'plan',
        plan: plan(
          '## Phase 1: Work\n\n- [x] Task: One\n- [x] Task: Two\n- [~] Task: Daily routine: repeat invented work\n',
        ),
      },
      lastChange: NOW - 3 * DAY,
      ...over,
    })

  const ready = (over: Partial<TrackInput> = {}): TrackInput =>
    input({
      title: 'Invented Ready Track',
      registryMarker: ' ',
      plan: { kind: 'plan', plan: plan(`## Phase 1: Work\n\n- [ ] ${READY_TASK}\n`) },
      lastChange: NOW - 5 * DAY,
      ...over,
    })

  const later = (over: Partial<TrackInput> = {}): TrackInput =>
    input({
      title: 'Invented Later Track',
      registryMarker: ' ',
      plan: { kind: 'plan', plan: plan('## Phase 1: Work\n\n- [ ] Task: Write the invented summary.\n') },
      lastChange: NOW,
      ...over,
    })

  const daniel = () =>
    input({
      title: 'Invented Gate Track',
      plan: {
        kind: 'plan',
        plan: plan(
          '## Phase 1: Work\n\n- [x] Task: One `aaaaaaa`\n- [b] Task: Wait deferred:spend Task NjBxVXEzVDVVQzJzZ0pKTg\n',
        ),
      },
      lastChange: NOW - 2 * DAY,
    })

  const winner = (inputs: readonly TrackInput[]) => nextReady(buildBoard('invented-repo', inputs))

  test('returns the second entry of the acceptance example, with its task label', () => {
    const board = buildBoard('invented-repo', [standing(), ready(), later()])
    const found = nextReady(board)
    expect(found).not.toBeNull()
    expect(found?.title).toBe('Invented Ready Track')
    expect(found?.state).toBe('next')
    expect(found?.taskText).toBe(taskLabel(READY_TASK))
    expect(taskLabel(READY_TASK).length).toBe(141)
    expect(taskLabel(READY_TASK).endsWith('…')).toBe(true)
  })

  test('variant A: a running first entry does not win, the second entry still does', () => {
    const first = running()
    const board = buildBoard('invented-repo', [first, ready(), later()])
    expect(classifyTrack(first).state).toBe('running')
    expect(nextReady(board)?.title).toBe('Invented Ready Track')
  })

  test('variant B: a Done second entry does not win, the third entry does', () => {
    const closed = ready({ registryMarker: 'x', folder: 'archive/ready_1' })
    const board = buildBoard('invented-repo', [standing(), closed, later()])
    expect(classifyTrack(closed).state).toBe('done')
    expect(nextReady(board)?.title).toBe('Invented Later Track')
  })

  test('variant C: no entry qualifies and an empty board gives null', () => {
    expect(nextReady(buildBoard('invented-repo', [standing()]))).toBeNull()
    expect(nextReady(buildBoard('invented-repo', []))).toBeNull()
    expect(nextReady(buildBoard('invented-repo', [standing(), ready({ registryMarker: 'x' })]))).toBeNull()
  })

  test('skips a shelved card that keeps the state next', () => {
    const shelvedInput = ready({ shelved: 'shelved, not done' })
    const shelved = classifyTrack(shelvedInput)
    expect(shelved.state).toBe('next')
    expect(shelved.position).toBeNull()
    expect(shelved.taskText).toBeNull()
    expect(winner([shelvedInput, later()])?.title).toBe('Invented Later Track')
  })

  test('skips a Done card', () => {
    const closedInput = ready({ registryMarker: 'x', folder: 'archive/ready_1' })
    const closed = classifyTrack(closedInput)
    expect(closed.state).toBe('done')
    expect(winner([closedInput, later()])?.title).toBe('Invented Later Track')
  })

  test('skips a Waits for PM card', () => {
    const blocked = standing()
    expect(classifyTrack(blocked).state).toBe('waits-pm')
    expect(winner([blocked, later()])?.title).toBe('Invented Later Track')
  })

  test('skips a Waits for Daniel card', () => {
    const waiting = daniel()
    expect(classifyTrack(waiting).state).toBe('waits-daniel')
    expect(winner([waiting, later()])?.title).toBe('Invented Later Track')
  })

  test('skips a card with no plan', () => {
    const noPlanInput = ready({ plan: { kind: 'missing' } })
    const noPlan = classifyTrack(noPlanInput)
    expect(noPlan.state).toBe('next')
    expect(noPlan.position).toBeNull()
    expect(noPlan.taskText).toBeNull()
    expect(winner([noPlanInput, later()])?.title).toBe('Invented Later Track')
  })

  test('skips a card the registry does not name', () => {
    const unregisteredInput = ready({ registryMarker: null })
    const unregistered = classifyTrack(unregisteredInput)
    expect(unregistered.registered).toBe(false)
    expect(unregistered.state).toBe('next')
    expect(unregistered.position).not.toBeNull()
    expect(unregistered.taskText).not.toBeNull()
    expect(winner([unregisteredInput, later()])?.title).toBe('Invented Later Track')
  })

  test('keeps registry order when the later entry has the newer file time', () => {
    const board = buildBoard('invented-repo', [standing(), ready(), later()])
    expect(nextReady(board)?.title).toBe('Invented Ready Track')
    const view = columnView(board, 'planned', true, false, NOW)
    expect(view.shown.map(one => one.title)).toEqual(['Invented Later Track', 'Invented Ready Track'])
  })

  test('rejects a state next card with no current task, even with done tasks in the plan', () => {
    const shelvedInput = ready({
      shelved: 'shelved, not done',
      plan: { kind: 'plan', plan: plan('## Phase 1: Work\n\n- [x] Task: One\n- [x] Task: Two\n') },
    })
    const shelved = classifyTrack(shelvedInput)
    expect(shelved.state).toBe('next')
    expect(shelved.position).toBeNull()
    expect(shelved.taskText).toBeNull()
    expect(winner([shelvedInput, later()])?.title).toBe('Invented Later Track')
  })
})

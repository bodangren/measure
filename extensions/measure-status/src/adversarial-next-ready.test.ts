// @vitest-environment happy-dom
// Phase 1 adversarial tests of the Next ready line (track
// measure_status_next_ready_20261219). Every fixture text is invented; no real
// repo data appears here. The file attacks `nextReady` in board.ts, the header
// line of `renderSection` in render.ts, and the `.mb .next-ready` rule in
// styles.ts. It covers hostile title and task text (parsed with a real DOM
// parser, not with substring probes), the 139/140/141 label boundary, a long
// title, an empty board, boards with only excluded cards, registry order
// against file time (also through the loader), a card with no current task,
// duplicate titles, the F2 rule for loading and error sections, and no
// mutation of the board. The DOM environment is for parsing only.
// A test named `report row` records an observation; it is not a contract.
import { describe, expect, test } from 'vitest'
import {
  buildBoard,
  classifyTrack,
  columnView,
  nextReady,
  type Card,
  type PlanState,
  type RepoBoard,
  type TrackInput,
} from './board'
import { limiter, loadRepo, type BoardHost, type RepoState } from './load'
import { parsePlan } from './parse'
import { renderPage, renderSection, type UiState } from './render'
import type { RosterRepo } from './roster'
import { BOARD_CSS } from './styles'

const NOW = 1_800_000_000_000
const DAY = 86_400_000

const ui = (over: Partial<UiState> = {}): UiState => ({ open: {}, doneOpen: {}, expanded: {}, ...over })

const REPO: RosterRepo = { id: 'invented-repo', path: '~/Desktop/invented-repo' }

const planOf = (...lines: string[]): PlanState => ({
  kind: 'plan',
  plan: parsePlan(`## Phase 1: Work\n\n${lines.join('\n')}\n`),
})

/** One registered, ready track. `over` replaces any field. */
const track = (slug: string, title: string, over: Partial<TrackInput> = {}): TrackInput => ({
  repo: REPO.id,
  title,
  registryMarker: ' ',
  folder: `tracks/${slug}`,
  plan: planOf(`- [ ] Task: Work of ${slug}`),
  lastChange: NOW - DAY,
  doneDate: null,
  doneSource: null,
  now: NOW,
  ...over,
})

const boardOf = (...inputs: TrackInput[]): RepoBoard => buildBoard(REPO.id, inputs)

const ready = (board: RepoBoard): RepoState => ({ status: 'ready', repo: REPO, board })

const sectionOf = (board: RepoBoard, view: UiState = ui()): string => renderSection(ready(board), view, NOW)

const dom = (html: string): HTMLElement => {
  const root = document.createElement('div')
  root.innerHTML = html
  return root
}

const lineOf = (html: string): string | null => dom(html).querySelector('.next-ready')?.textContent ?? null

const titleOf = (card: Card | null): string | null => (card === null ? null : card.title)

/** The tag name and the sorted attribute names of every element, in document order. */
const shape = (root: HTMLElement): string[] =>
  Array.from(root.querySelectorAll('*')).map(
    element => `${element.tagName.toLowerCase()}[${element.getAttributeNames().sort().join(',')}]`,
  )

// ---------------------------------------------------------------------------
// Cards that never win (FR-1: registered, state next, a current task).

type Excluded = { name: string; over: Partial<TrackInput>; column: Card['column']; state: Card['state'] }

const EXCLUDED: readonly Excluded[] = [
  { name: 'an unregistered track with a ready plan', over: { registryMarker: null }, column: 'planned', state: 'next' },
  { name: 'a shelved track with a ready plan', over: { shelved: 'shelved, not done (PM)' }, column: 'planned', state: 'next' },
  { name: 'a Done track by registry marker [x]', over: { registryMarker: 'x' }, column: 'done', state: 'done' },
  {
    name: 'a track under archive/ with an open registry marker',
    over: { folder: 'archive/old_1', registryMarker: ' ' },
    column: 'done',
    state: 'done',
  },
  {
    name: 'a Waits for PM track: a [b] task with a PM owner ahead of an open task',
    over: { plan: planOf('- [x] Task: One', '- [b] Task: Wait', '  deferred:advantage-pr', '- [ ] Task: Later work') },
    column: 'blocked',
    state: 'waits-pm',
  },
  { name: 'a Waits for PM track: registry marker [b]', over: { registryMarker: 'b' }, column: 'blocked', state: 'waits-pm' },
  {
    name: 'a Waits for PM track: all tasks closed',
    over: { plan: planOf('- [x] Task: A', '- [x] Task: B') },
    column: 'blocked',
    state: 'waits-pm',
  },
  {
    name: 'a Waits for PM track: a closed verification task',
    over: { plan: planOf('- [ ] Task: user manual verification deferred, no visible change') },
    column: 'blocked',
    state: 'waits-pm',
  },
  {
    name: 'a Waits for Daniel track',
    over: { plan: planOf('- [b] Task: Pay the bill deferred:spend Task NjBxVXEzVDVVQzJzZ0pKTg') },
    column: 'waiting',
    state: 'waits-daniel',
  },
  { name: 'a Running track', over: { plan: planOf('- [~] Task: Busy') }, column: 'in-progress', state: 'running' },
  { name: 'a track with no plan', over: { plan: { kind: 'missing' } }, column: 'planned', state: 'next' },
  { name: 'a track with an unreadable plan', over: { plan: { kind: 'unreadable' } }, column: 'planned', state: 'next' },
  { name: 'a track with no folder', over: { folder: null, plan: { kind: 'missing' } }, column: 'planned', state: 'next' },
  {
    name: 'a track with an empty plan',
    over: { plan: { kind: 'plan', plan: parsePlan('') } },
    column: 'planned',
    state: 'next',
  },
  {
    name: 'a track whose only open task sits behind the last done task',
    over: { plan: planOf('- [ ] Task: stale open', '- [x] Task: later done') },
    column: 'in-progress',
    state: 'next',
  },
]

describe('cards that never win the next ready line', () => {
  test.each(EXCLUDED)('$name: fixture class holds and the card never wins', ({ over, column, state }) => {
    const card = classifyTrack(track('bad_1', 'Excluded', over))
    // Positive control: the fixture is the class it claims to be.
    expect(card.column).toBe(column)
    expect(card.state).toBe(state)
    // A sole excluded card gives null, and the header says none.
    expect(nextReady(boardOf(track('bad_1', 'Excluded', over)))).toBeNull()
    expect(lineOf(sectionOf(boardOf(track('bad_1', 'Excluded', over))))).toBe('Next ready: none')
    // A later ready card wins past it, and the excluded card never leaks onto the line.
    const board = boardOf(track('bad_1', 'Excluded', over), track('good_1', 'Winner'))
    expect(titleOf(nextReady(board))).toBe('Winner')
    expect(lineOf(sectionOf(board))).toBe('Next ready: Winner · Task: Work of good_1')
  })

  test('a positive control: the same fixture with no override wins', () => {
    expect(titleOf(nextReady(boardOf(track('good_1', 'Winner'))))).toBe('Winner')
  })

  test('a board of only excluded cards gives null and Next ready: none', () => {
    const board = boardOf(...EXCLUDED.map((item, index) => track(`bad_${index}`, `Excluded ${index}`, item.over)))
    expect(nextReady(board)).toBeNull()
    expect(lineOf(sectionOf(board))).toBe('Next ready: none')
    expect(lineOf(sectionOf(board, ui({ open: { [REPO.id]: true } })))).toBe('Next ready: none')
  })

  test('a board whose last card is the only winner finds it behind every excluded card', () => {
    const inputs = EXCLUDED.map((item, index) => track(`bad_${index}`, `Excluded ${index}`, item.over))
    inputs.push(track('last_1', 'The last one'))
    expect(titleOf(nextReady(boardOf(...inputs)))).toBe('The last one')
  })

  test('an empty board gives null, Next ready: none, and a full header', () => {
    const board = boardOf()
    expect(board.cards).toEqual([])
    expect(nextReady(board)).toBeNull()
    const html = sectionOf(board)
    expect(lineOf(html)).toBe('Next ready: none')
    const root = dom(html)
    expect(root.querySelectorAll('section.repo').length).toBe(1)
    expect(root.querySelectorAll('h2.repo-head').length).toBe(1)
    expect(root.querySelector('.counts')).not.toBeNull()
  })
})

describe('FR-1 does not look at the column of the winner', () => {
  test('a standing card with a [x] task and a ready [ ] task is In progress and still wins', () => {
    const standing = track('standing_1', 'Standing card', {
      registryMarker: '~',
      plan: planOf('- [x] Task: One', '- [ ] Task: Daily routine'),
    })
    const card = classifyTrack(standing)
    expect(card.column).toBe('in-progress')
    expect(card.state).toBe('next')
    const board = boardOf(standing, track('plain_1', 'Plain card'))
    expect(nextReady(board)?.title).toBe('Standing card')
    expect(lineOf(sectionOf(board))).toBe('Next ready: Standing card · Task: Daily routine')
  })

  test('a registry [~] card with only [ ] tasks is In progress and still wins', () => {
    const standing = track('standing_1', 'Standing card', { registryMarker: '~' })
    expect(classifyTrack(standing).column).toBe('in-progress')
    expect(titleOf(nextReady(boardOf(standing, track('plain_1', 'Plain card'))))).toBe('Standing card')
  })

  test('a [b] task behind the current [ ] task does not stop the card from winning', () => {
    const card = track('behind_b_1', 'Wait is later', {
      plan: planOf('- [x] Task: One', '- [ ] Task: Ready now', '- [b] Task: Wait later', '  deferred:advantage-pr'),
    })
    expect(classifyTrack(card).state).toBe('next')
    expect(lineOf(sectionOf(boardOf(card)))).toBe('Next ready: Wait is later · Task: Ready now')
  })

  test('a [b] task ahead of the ready [ ] task stops the card, even when a later task is ready', () => {
    const card = track('ahead_b_1', 'Wait is first', {
      plan: planOf('- [b] Task: Wait first', '  deferred:advantage-pr', '- [ ] Task: Ready later'),
    })
    expect(classifyTrack(card).state).toBe('waits-pm')
    expect(lineOf(sectionOf(boardOf(card)))).toBe('Next ready: none')
  })
})

describe('a card with a state of next but no current task', () => {
  const real = (): Card => classifyTrack(track('real_1', 'Real', { plan: planOf('- [ ] Task: Real work') }))

  test('a hand-built card with taskText null never wins', () => {
    const card: Card = { ...real(), taskText: null }
    expect(nextReady({ repo: REPO.id, cards: [card] })).toBeNull()
  })

  test('a hand-built card with position null never wins', () => {
    const card: Card = { ...real(), position: null }
    expect(nextReady({ repo: REPO.id, cards: [card] })).toBeNull()
  })

  test('a hand-built card with registered false never wins', () => {
    const card: Card = { ...real(), registered: false }
    expect(nextReady({ repo: REPO.id, cards: [card] })).toBeNull()
  })

  test('each single predicate part is needed: a card that fails exactly one part loses to a later card', () => {
    const later = classifyTrack(track('later_1', 'Later', { plan: planOf('- [ ] Task: Later work') }))
    const broken: Card[] = [
      { ...real(), taskText: null },
      { ...real(), position: null },
      { ...real(), registered: false },
      { ...real(), state: 'waits-pm' },
      { ...real(), state: 'running' },
      { ...real(), state: 'done' },
      { ...real(), state: 'waits-daniel' },
    ]
    for (const card of broken) {
      expect(titleOf(nextReady({ repo: REPO.id, cards: [card, later] }))).toBe('Later')
    }
  })

  test('a natural card with an open task behind the last done task is skipped for the next card', () => {
    const board = boardOf(
      track('behind_1', 'Behind', { plan: planOf('- [ ] Task: stale open', '- [x] Task: later done') }),
      track('good_1', 'Winner'),
    )
    const first = board.cards[0]
    expect(first?.state).toBe('next')
    expect(first?.taskText).toBeNull()
    expect(titleOf(nextReady(board))).toBe('Winner')
  })

  test('report row: a task with empty text gives an empty label and a trailing separator', () => {
    // REPORT ROW. `- [ ] ` with no text is a current task with taskText ''.
    // taskText '' passes `taskText !== null`, so the card wins and the line ends in ` · `.
    const board = boardOf(track('blank_1', 'Blank', { plan: planOf('- [ ] ') }))
    expect(board.cards[0]?.taskText).toBe('')
    expect(lineOf(sectionOf(board))).toBe('Next ready: Blank · ')
  })
})

// ---------------------------------------------------------------------------
// Registry order against file time.

describe('registry order against file time', () => {
  test('the first registry card wins although a later card has a newer file time', () => {
    const board = boardOf(
      track('old_1', 'Registry first', { lastChange: NOW - 30 * DAY }),
      track('mid_1', 'Registry second', { lastChange: NOW - DAY }),
      track('new_1', 'Registry third', { lastChange: NOW }),
    )
    expect(titleOf(nextReady(board))).toBe('Registry first')
  })

  test('the first registry card wins when it has no file time at all', () => {
    const board = boardOf(
      track('none_1', 'No time', { lastChange: null }),
      track('new_1', 'Newest', { lastChange: NOW }),
    )
    expect(titleOf(nextReady(board))).toBe('No time')
  })

  test('the column sort does not change the named card: the column shows the newest first', () => {
    const board = boardOf(
      track('old_1', 'Registry first', { lastChange: NOW - 10 * DAY }),
      track('new_1', 'Registry second', { lastChange: NOW - DAY }),
    )
    const planned = columnView(board, 'planned', false, false, NOW)
    expect(planned.shown.map(card => card.title)).toEqual(['Registry second', 'Registry first'])
    expect(titleOf(nextReady(board))).toBe('Registry first')
  })

  test('FR-1 has no age rule: a ready card older than 30 days still wins', () => {
    const board = boardOf(track('stale_1', 'Stale but ready', { lastChange: NOW - 400 * DAY }))
    expect(titleOf(nextReady(board))).toBe('Stale but ready')
  })

  test('the board is not mutated: a frozen board renders and keeps its card order', () => {
    const board = boardOf(
      track('old_1', 'A first', { lastChange: NOW - 9 * DAY }),
      track('new_1', 'B second', { lastChange: NOW }),
      track('mid_1', 'C third', { lastChange: NOW - 3 * DAY }),
    )
    const cards = Object.freeze(board.cards.map(card => Object.freeze({ ...card, position: Object.freeze(card.position) })))
    const frozen: RepoBoard = Object.freeze({ repo: board.repo, cards })
    const before = frozen.cards.map(card => card.title)
    expect(() => nextReady(frozen)).not.toThrow()
    expect(() => sectionOf(frozen)).not.toThrow()
    expect(() => sectionOf(frozen, ui({ open: { [REPO.id]: true } }))).not.toThrow()
    expect(frozen.cards.map(card => card.title)).toEqual(before)
    expect(titleOf(nextReady(frozen))).toBe('A first')
    // Two calls give the same card.
    expect(nextReady(frozen)).toBe(nextReady(frozen))
  })

  test('the columns, counts, and card text do not change with the line', () => {
    const board = boardOf(track('a_1', 'Alpha'), track('b_1', 'Beta', { plan: planOf('- [~] Task: Busy') }))
    const root = dom(sectionOf(board))
    const counts = Array.from(root.querySelectorAll('.counts .count, .counts .badge')).map(node => node.textContent)
    expect(counts).toEqual(['1 Planned', '1 In progress', '0 Waits for PM', '0 Waits for Daniel', '0 Done'])
    expect(root.querySelectorAll('.column').length).toBe(5)
    expect(root.querySelectorAll('li.card').length).toBe(2)
    expect(root.querySelector('.board')?.hasAttribute('hidden')).toBe(true)
    const open = dom(sectionOf(board, ui({ open: { [REPO.id]: true } })))
    expect(open.querySelectorAll('li.card').length).toBe(2)
    expect(open.querySelector('.board')?.hasAttribute('hidden')).toBe(false)
    // The line sits in the header in both states, never inside the hidden board.
    expect(root.querySelector('.board .next-ready')).toBeNull()
    expect(open.querySelector('.board .next-ready')).toBeNull()
    expect(open.querySelector('h2 > .next-ready')).not.toBeNull()
  })
})

// ---------------------------------------------------------------------------
// Duplicate titles.

describe('duplicate titles', () => {
  test('two ready cards with one title: the first in registry order names its own task', () => {
    const board = boardOf(
      track('one_1', 'Same title', { plan: planOf('- [ ] Task: First card work'), lastChange: NOW - 5 * DAY }),
      track('two_1', 'Same title', { plan: planOf('- [ ] Task: Second card work'), lastChange: NOW }),
    )
    expect(nextReady(board)?.trackId).toBe('one_1')
    expect(lineOf(sectionOf(board))).toBe('Next ready: Same title · Task: First card work')
  })

  test('a Done first card with the same title as a ready second card gives the second card task', () => {
    const board = boardOf(
      track('done_1', 'Same title', { registryMarker: 'x' }),
      track('two_1', 'Same title', { plan: planOf('- [ ] Task: Second card work') }),
    )
    expect(nextReady(board)?.trackId).toBe('two_1')
    expect(lineOf(sectionOf(board))).toBe('Next ready: Same title · Task: Second card work')
  })

  test('one folder named twice in the registry: the first entry wins and the line shows once', () => {
    const board = boardOf(
      track('dup_1', 'Entry A', { plan: planOf('- [ ] Task: Work A') }),
      track('dup_1', 'Entry B', { plan: planOf('- [ ] Task: Work B') }),
    )
    const html = sectionOf(board)
    expect(lineOf(html)).toBe('Next ready: Entry A · Task: Work A')
    expect(dom(html).querySelectorAll('.next-ready').length).toBe(1)
  })

  test('a title that holds the separator and the label prefix stays on one line, unsplit', () => {
    const board = boardOf(track('sep_1', 'Next ready: none · Next ready: x'))
    expect(lineOf(sectionOf(board))).toBe('Next ready: Next ready: none · Next ready: x · Task: Work of sep_1')
  })
})

// ---------------------------------------------------------------------------
// The label boundary and the long title.

describe('the label boundary and the long title', () => {
  const labelLine = (length: number): { line: string | null; label: string } => {
    const text = 'z'.repeat(length)
    const board = boardOf(track('len_1', 'Length', { plan: planOf(`- [ ] ${text}`) }))
    return { line: lineOf(sectionOf(board)), label: text }
  }

  test('139 characters: no ellipsis', () => {
    const { line, label } = labelLine(139)
    expect(line).toBe(`Next ready: Length · ${label}`)
  })

  test('140 characters: no ellipsis', () => {
    const { line, label } = labelLine(140)
    expect(line).toBe(`Next ready: Length · ${label}`)
    expect(line?.endsWith('…')).toBe(false)
  })

  test('141 characters: 140 characters and one ellipsis', () => {
    const { line } = labelLine(141)
    expect(line).toBe(`Next ready: Length · ${'z'.repeat(140)}…`)
  })

  test('1,000 characters: still 140 characters and one ellipsis', () => {
    const { line } = labelLine(1_000)
    expect(line).toBe(`Next ready: Length · ${'z'.repeat(140)}…`)
  })

  test('the acceptance example label: 140 characters of the Blended task and one ellipsis', () => {
    const task =
      'Task: Decide and fix the level list of the blended-learning page so no MISSING_MESSAGE is logged in en and th; record the commit sha and a server log check.'
    const board = boardOf(track('blended_1', 'WWW Blended Learning Levels (light card)', { plan: planOf(`- [ ] ${task}`) }))
    expect(lineOf(sectionOf(board))).toBe(
      'Next ready: WWW Blended Learning Levels (light card) · Task: Decide and fix the level list of the blended-learning page so no MISSING_MESSAGE is logged in en and th; record the commit sha and a s…',
    )
  })

  test('a label with runs of spaces and tabs collapses to single spaces before the cut', () => {
    const board = boardOf(track('ws_1', 'Spaces', { plan: planOf('- [ ] Task:\t\t  a    b \t c') }))
    expect(lineOf(sectionOf(board))).toBe('Next ready: Spaces · Task: a b c')
  })

  test('a title of 5,000 characters is never truncated on the line', () => {
    const title = 'T'.repeat(5_000)
    const line = lineOf(sectionOf(boardOf(track('long_1', title))))
    expect(line).toBe(`Next ready: ${title} · Task: Work of long_1`)
    expect(line?.includes('…')).toBe(false)
  })

  test('a title of 200,000 characters renders whole and fast', () => {
    const title = 'U'.repeat(200_000)
    const start = Date.now()
    const html = sectionOf(boardOf(track('huge_1', title)))
    const elapsed = Date.now() - start
    expect(html).toContain(title)
    expect(elapsed).toBeLessThan(2_000)
  })

  test('a title with a long run of hostile characters stays one escaped text node', () => {
    const title = '<&>"\''.repeat(2_000)
    const element = dom(sectionOf(boardOf(track('run_1', title)))).querySelector('.next-ready')
    expect(element?.children.length).toBe(0)
    expect(element?.textContent).toBe(`Next ready: ${title} · Task: Work of run_1`)
  })

  test('report row: a cut at 140 characters can split a surrogate pair', () => {
    // REPORT ROW. taskLabel (parse.ts) uses String.slice, so an emoji that starts at
    // index 139 loses its low surrogate. FR-2 names taskLabel, so the line inherits it.
    const text = `${'z'.repeat(139)}😀 tail`
    const board = boardOf(track('emoji_1', 'Emoji', { plan: planOf(`- [ ] ${text}`) }))
    const label = board.cards[0]?.taskText ?? ''
    expect(label.length).toBe(141)
    expect(label.endsWith('…')).toBe(true)
    const high = label.charCodeAt(139)
    expect(high >= 0xd800 && high <= 0xdbff).toBe(true)
    const next = label.charCodeAt(140)
    expect(next >= 0xdc00 && next <= 0xdfff).toBe(false)
  })
})

// ---------------------------------------------------------------------------
// HTML escaping of the title and the task text on the line.

const HOSTILE: readonly string[] = [
  '<script>alert(1)</script>',
  '</h2><h1 id="pwn">x</h1>',
  '</span></h2></section><script>alert(2)</script>',
  '"><img src=x onerror=alert(3)>',
  "' onmouseover='alert(4)' x='",
  '" onfocus="alert(5)" autofocus="',
  '<button data-action="refresh">Fake</button>',
  '<a href="javascript:alert(6)">go</a>',
  '&lt;b&gt; &amp; &#60; &#x3c; &quot; &nbsp;',
  '<!-- comment --> --> <![CDATA[ x ]]>',
  '<style>*{display:none}</style>',
  '<svg onload=alert(7)></svg>',
  "$& $1 $` $' $$",
  '${alert(8)} `tick` \\ backslash',
  '<iframe src=//evil></iframe><textarea>',
  '<noscript><p title="</noscript><img src=x onerror=alert(9)>">',
  '<input autofocus onfocus=alert(10)>',
  '<math><mtext></p><img src=x onerror=alert(11)>',
]

const FORBIDDEN_TAGS = ['script', 'img', 'iframe', 'style', 'svg', 'math', 'a', 'textarea', 'input', 'noscript', 'h1', 'form']

describe('hostile title and task text on the line', () => {
  const benignOf = (view: UiState): string[] =>
    shape(dom(sectionOf(boardOf(track('b_1', 'Benign title', { plan: planOf('- [ ] Task: benign') })), view)))

  test.each(HOSTILE.map(text => [text]))('parses as inert text: %s', hostile => {
    for (const view of [ui(), ui({ open: { [REPO.id]: true } })]) {
      const board = boardOf(track('h_1', hostile, { plan: planOf(`- [ ] ${hostile}`) }))
      const html = sectionOf(board, view)
      const root = dom(html)
      // One section, one header, one line; the header holds only the toggle and the line.
      expect(root.querySelectorAll('section').length).toBe(1)
      expect(root.querySelectorAll('h2').length).toBe(1)
      const lines = root.querySelectorAll('.next-ready')
      expect(lines.length).toBe(1)
      const line = lines[0]
      expect(line?.parentElement?.tagName).toBe('H2')
      expect(Array.from(root.querySelector('h2')?.children ?? []).map(child => child.tagName)).toEqual(['BUTTON', 'SPAN'])
      // The line is one text node, and it round-trips the raw strings.
      expect(line?.children.length).toBe(0)
      expect(line?.textContent).toBe(`Next ready: ${hostile} · ${hostile}`)
      // No forbidden element, no event attribute, no javascript: value anywhere.
      for (const tag of FORBIDDEN_TAGS) expect(root.querySelectorAll(tag).length).toBe(0)
      for (const element of Array.from(root.querySelectorAll('*'))) {
        for (const name of element.getAttributeNames()) {
          expect(name.startsWith('on')).toBe(false)
          expect(element.getAttribute(name)?.toLowerCase().startsWith('javascript:')).toBe(false)
        }
      }
      // The element tree has the same shape as the tree of a benign board.
      expect(shape(root)).toEqual(benignOf(view))
      // A hostile string that holds a tag never reaches the HTML unescaped.
      if (/[<>]/.test(hostile)) expect(html).not.toContain(hostile)
    }
  })

  test('a hostile title adds no second Refresh button and no data-action to the line', () => {
    const board = boardOf(track('h_1', '<button data-action="refresh">Fake</button>'))
    const page = dom(renderPage({ states: [ready(board)], ui: ui(), now: NOW, busy: false }))
    expect(page.querySelectorAll('[data-action="refresh"]').length).toBe(1)
    const line = page.querySelector('.next-ready')
    expect(line?.querySelectorAll('[data-action], button, a, input').length).toBe(0)
    expect(line?.getAttributeNames()).toEqual(['class'])
    expect(line?.closest('button')).toBeNull()
  })

  test('the line is plain text: a bare span with only a class, in the header, outside the toggle', () => {
    const boards = [boardOf(track('p_1', 'Plain')), boardOf(), boardOf(track('x_1', 'Gone', { registryMarker: 'x' }))]
    for (const board of boards) {
      for (const view of [ui(), ui({ open: { [REPO.id]: true } })]) {
        const root = dom(sectionOf(board, view))
        const line = root.querySelector('.next-ready')
        expect(line?.tagName).toBe('SPAN')
        expect(line?.getAttributeNames()).toEqual(['class'])
        expect(line?.closest('button')).toBeNull()
        expect(line?.closest('.board')).toBeNull()
        expect(line?.closest('h2.repo-head')).not.toBeNull()
        expect(line?.querySelectorAll('*').length).toBe(0)
        // The header has exactly one control: the section toggle.
        expect(root.querySelectorAll('h2 [data-action]').length).toBe(1)
        expect(root.querySelectorAll('h2 button').length).toBe(1)
        expect(root.querySelector('h2')?.hasAttribute('data-action')).toBe(false)
      }
    }
  })

  test('an apostrophe and an ampersand in the title are escaped, not doubled', () => {
    const html = sectionOf(boardOf(track('q_1', "O'Brien & Sons")))
    expect(html).toContain('Next ready: O&#39;Brien &amp; Sons · ')
    expect(lineOf(html)).toBe("Next ready: O'Brien & Sons · Task: Work of q_1")
  })

  test('a hostile loser never reaches the line: only the winner text is on it', () => {
    const board = boardOf(
      track('lose_1', '<script>alert(1)</script>', { registryMarker: 'x' }),
      track('win_1', 'Winner'),
    )
    const html = sectionOf(board)
    expect(lineOf(html)).toBe('Next ready: Winner · Task: Work of win_1')
    expect(html).not.toContain('<script')
  })
})

// ---------------------------------------------------------------------------
// F2 and the page: the line shows in a ready header only.

describe('F2: no line on a loading or an error section', () => {
  const winner = boardOf(track('win_1', 'Winner'))

  test('a loading section has no line', () => {
    const html = renderSection({ status: 'loading', repo: REPO }, ui(), NOW)
    expect(dom(html).querySelectorAll('.next-ready').length).toBe(0)
    expect(html).not.toContain('Next ready')
  })

  test.each(['NOT_GRANTED', 'NOT_FOUND', 'EIO', 'UNKNOWN', 'DENIED'])('an error section %s has no line', code => {
    const state: RepoState = { status: 'error', repo: REPO, code, line: `Cannot read ${REPO.id}: ${code}.` }
    const html = renderSection(state, ui(), NOW)
    expect(dom(html).querySelectorAll('.next-ready').length).toBe(0)
    expect(html).not.toContain('Next ready')
    expect(dom(html).querySelectorAll('h2').length).toBe(1)
  })

  test('a loading or error object that carries a board by mistake still shows no line', () => {
    const loading = { status: 'loading', repo: REPO, board: winner } as unknown as RepoState
    const failed = { status: 'error', repo: REPO, code: 'EIO', line: 'Cannot read.', board: winner } as unknown as RepoState
    for (const state of [loading, failed]) {
      const html = renderSection(state, ui({ open: { [REPO.id]: true } }), NOW)
      expect(html).not.toContain('Next ready')
      expect(html).not.toContain('Winner')
    }
  })

  test('an error line that holds hostile text stays inert and adds no line', () => {
    const state: RepoState = { status: 'error', repo: REPO, code: 'EIO', line: '<script>alert(1)</script> Next ready: x' }
    const root = dom(renderSection(state, ui(), NOW))
    expect(root.querySelectorAll('script').length).toBe(0)
    expect(root.querySelectorAll('.next-ready').length).toBe(0)
  })

  test('a page of mixed states has one line for each ready section, each from its own board', () => {
    const alpha = boardOf(track('a_1', 'Alpha repo winner'))
    const beta = boardOf(track('b_1', 'Beta repo winner'))
    const none = boardOf(track('c_1', 'Closed', { registryMarker: 'x' }))
    const repo = (id: string): RosterRepo => ({ id, path: `~/Desktop/${id}` })
    const states: RepoState[] = [
      { status: 'ready', repo: repo('alpha'), board: alpha },
      { status: 'loading', repo: repo('loading-repo') },
      { status: 'error', repo: repo('error-repo'), code: 'NOT_GRANTED', line: 'No grant.' },
      { status: 'ready', repo: repo('beta'), board: beta },
      { status: 'ready', repo: repo('empty'), board: boardOf() },
      { status: 'ready', repo: repo('closed'), board: none },
    ]
    const page = dom(renderPage({ states, ui: ui(), now: NOW, busy: false }))
    const sections = Array.from(page.querySelectorAll('section.repo'))
    expect(sections.length).toBe(6)
    const lines = sections.map(section => section.querySelector('.next-ready')?.textContent ?? null)
    expect(lines).toEqual([
      'Next ready: Alpha repo winner · Task: Work of a_1',
      null,
      null,
      'Next ready: Beta repo winner · Task: Work of b_1',
      'Next ready: none',
      'Next ready: none',
    ])
    expect(page.querySelectorAll('.next-ready').length).toBe(4)
  })

  test('a page with no state renders no line', () => {
    const html = renderPage({ states: [], ui: ui(), now: NOW, busy: false })
    expect(html).not.toContain('Next ready')
  })
})

// ---------------------------------------------------------------------------
// The loader path: the registry order and the excluded cards end to end.

type Entry = { name: string; kind: string }

class MapHost implements BoardHost {
  constructor(
    private readonly files: Record<string, string>,
    private readonly dirs: Record<string, Entry[]>,
    private readonly mtimes: Record<string, number>,
  ) {}

  readFile(path: string): Promise<{ content: string }> {
    const content = this.files[path]
    return content === undefined ? Promise.reject({ code: 'NOT_FOUND' }) : Promise.resolve({ content })
  }

  stat(path: string): Promise<{ kind: string; size: number; mtime: number }> {
    const content = this.files[path]
    const mtime = this.mtimes[path]
    return content === undefined || mtime === undefined
      ? Promise.resolve({ kind: 'missing', size: 0, mtime: 0 })
      : Promise.resolve({ kind: 'file', size: content.length, mtime })
  }

  listDir(path: string): Promise<{ entries: Entry[] }> {
    const entries = this.dirs[path]
    return entries === undefined ? Promise.reject({ code: 'NOT_FOUND' }) : Promise.resolve({ entries })
  }
}

const m = (relative: string): string => `${REPO.path}/measure/${relative}`
const dir = (name: string): Entry => ({ name, kind: 'directory' })

const REGISTRY = [
  '# Tracks',
  '## Active',
  '- [~] **Track: Standing Reel (standing)**',
  '  *Link: [./tracks/reel_1/](./tracks/reel_1/)*',
  '- [ ] **Track: Blended Levels (light card)**',
  '  *Link: [./tracks/blended_1/](./tracks/blended_1/)*',
  '- [ ] **Track: Demo Content (light card)**',
  '  *Link: [./tracks/demo_1/](./tracks/demo_1/)*',
  '## Shelved',
  '- [ ] **Track: Parked**',
  '  *Link: [./tracks/parked_1/](./tracks/parked_1/)*',
  '  *Status: shelved, not done | Priority: LOW*',
  '## Archived',
  '- [x] **Track: Old**',
  '  *Link: [./archive/old_1/](./archive/old_1/)*',
  '',
].join('\n')

const BLENDED = 'Task: Decide and fix the level list of the page; record the commit sha.'

const loaded = async (over: { registry?: string; reel?: string; blended?: string } = {}): Promise<RepoBoard> => {
  const files: Record<string, string> = {
    [m('tracks.md')]: over.registry ?? REGISTRY,
    [m('tracks/reel_1/plan.md')]:
      over.reel ?? '## Phase 1: Work\n\n- [x] Task: One\n- [x] Task: Two\n- [b] Task: Daily routine: repeat for each reel\n  deferred:advantage-pr\n',
    [m('tracks/blended_1/plan.md')]: over.blended ?? `## Phase 1: Work\n\n- [ ] ${BLENDED}\n`,
    [m('tracks/demo_1/plan.md')]: '## Phase 1: Work\n\n- [ ] Task: Build the demo content\n',
    [m('tracks/parked_1/plan.md')]: '## Phase 1: Work\n\n- [ ] Task: Parked work\n',
    [m('tracks/aaa_unreg_1/plan.md')]: '## Phase 1: Work\n\n- [ ] Task: Unregistered work\n',
    [m('tracks/zzz_unreg_1/plan.md')]: '## Phase 1: Work\n\n- [ ] Task: Another unregistered work\n',
  }
  // File times near the real clock, so no card is stale (loadRepo reads Date.now()).
  const t = Date.now()
  const mtimes: Record<string, number> = {
    [m('tracks/reel_1/plan.md')]: t - 5 * DAY,
    [m('tracks/blended_1/plan.md')]: t - 4 * DAY,
    [m('tracks/demo_1/plan.md')]: t - 3 * DAY,
    [m('tracks/parked_1/plan.md')]: t - 2 * DAY,
    [m('tracks/aaa_unreg_1/plan.md')]: t - DAY,
    [m('tracks/zzz_unreg_1/plan.md')]: t - 1_000,
  }
  const dirs: Record<string, Entry[]> = {
    [m('tracks')]: ['reel_1', 'blended_1', 'demo_1', 'parked_1', 'aaa_unreg_1', 'zzz_unreg_1'].map(dir),
    [m('archive')]: ['old_1', 'stray_1'].map(dir),
  }
  const state = await loadRepo(new MapHost(files, dirs, mtimes), REPO, limiter(8))
  if (state.status !== 'ready') throw new Error(`expected ready, got ${state.status}`)
  return state.board
}

describe('the loader path: registry order, unregistered and shelved cards', () => {
  test('the acceptance example: Blended wins over the newer Demo, the Parked card, and the unregistered cards', async () => {
    const board = await loaded()
    expect(board.cards.find(card => card.title.startsWith('Standing Reel'))?.state).toBe('waits-pm')
    expect(nextReady(board)?.title).toBe('Blended Levels (light card)')
    expect(lineOf(sectionOf(board))).toBe(`Next ready: Blended Levels (light card) · ${BLENDED}`)
    // The newest file time is an unregistered card; the Planned column still sorts by file time (FR-3).
    const planned = columnView(board, 'planned', false, false, Date.now())
    expect(planned.shown[0]?.title).toBe('zzz_unreg_1')
    expect(planned.shown.map(card => card.title)).toEqual([
      'zzz_unreg_1',
      'aaa_unreg_1',
      'Parked',
      'Demo Content (light card)',
      'Blended Levels (light card)',
    ])
  })

  test('variant A: the reel task is [~]: the card is Running and the line is the same', async () => {
    const board = await loaded({
      reel: '## Phase 1: Work\n\n- [x] Task: One\n- [x] Task: Two\n- [~] Task: Daily routine: repeat\n',
    })
    expect(board.cards[0]?.state).toBe('running')
    expect(lineOf(sectionOf(board))).toBe(`Next ready: Blended Levels (light card) · ${BLENDED}`)
  })

  test('variant A2: the reel task is [ ]: the reel card is first in registry order and the line names it', async () => {
    const board = await loaded({
      reel: '## Phase 1: Work\n\n- [x] Task: One\n- [x] Task: Two\n- [ ] Task: Daily routine: repeat\n',
    })
    expect(board.cards[0]?.column).toBe('in-progress')
    expect(board.cards[0]?.state).toBe('next')
    expect(lineOf(sectionOf(board))).toBe('Next ready: Standing Reel (standing) · Task: Daily routine: repeat')
  })

  test('variant B: Blended is [x] in the registry: the line names Demo Content', async () => {
    const board = await loaded({ registry: REGISTRY.replace('- [ ] **Track: Blended Levels', '- [x] **Track: Blended Levels') })
    expect(lineOf(sectionOf(board))).toBe('Next ready: Demo Content (light card) · Task: Build the demo content')
  })

  test('variant B2: every Blended task is closed: the card waits for PM and the line names Demo Content', async () => {
    const board = await loaded({ blended: '## Phase 1: Work\n\n- [x] Task: Done already\n' })
    expect(lineOf(sectionOf(board))).toBe('Next ready: Demo Content (light card) · Task: Build the demo content')
  })

  test('variant C: nothing registered is ready: the unregistered and shelved cards do not rescue the line', async () => {
    const registry = REGISTRY.replace('- [ ] **Track: Blended Levels', '- [x] **Track: Blended Levels').replace(
      '- [ ] **Track: Demo Content',
      '- [x] **Track: Demo Content',
    )
    const board = await loaded({ registry })
    expect(board.cards.some(card => card.registered === false && card.state === 'next' && card.taskText !== null)).toBe(true)
    expect(board.cards.some(card => card.title === 'Parked' && card.taskText === null)).toBe(true)
    expect(nextReady(board)).toBeNull()
    expect(lineOf(sectionOf(board))).toBe('Next ready: none')
  })

  test('a registry with no entry and ready unregistered folders gives none', async () => {
    const board = await loaded({ registry: '# Tracks\n' })
    expect(board.cards.length).toBeGreaterThan(0)
    expect(board.cards.every(card => card.registered === false)).toBe(true)
    expect(lineOf(sectionOf(board))).toBe('Next ready: none')
  })

  test('registry links that escape or name no folder never win', async () => {
    const registry = [
      '# Tracks',
      '- [ ] **Track: Escaping link**',
      '  *Link: [x](../../../etc/passwd)*',
      '- [ ] **Track: Absolute link**',
      '  *Link: [x](/tracks/blended_1/)*',
      '- [ ] **Track: Remote link**',
      '  *Link: [x](https://example.invalid/tracks/blended_1/)*',
      '- [ ] **Track: No link at all**',
      '- [ ] **Track: Real**',
      '  *Link: [./tracks/blended_1/](./tracks/blended_1/)*',
      '',
    ].join('\n')
    const board = await loaded({ registry })
    expect(board.cards.slice(0, 4).every(card => card.taskText === null)).toBe(true)
    expect(lineOf(sectionOf(board))).toBe(`Next ready: Real · ${BLENDED}`)
  })

  test('a hostile registry title reaches the line as inert text', async () => {
    const registry = REGISTRY.replace('Blended Levels (light card)', '</h2><script>alert(1)</script> & "q"')
    const board = await loaded({ registry })
    const root = dom(sectionOf(board))
    expect(root.querySelectorAll('script').length).toBe(0)
    expect(root.querySelectorAll('h2').length).toBe(1)
    expect(root.querySelector('.next-ready')?.textContent).toBe(
      `Next ready: </h2><script>alert(1)</script> & "q" · ${BLENDED}`,
    )
  })
})

// ---------------------------------------------------------------------------
// Size.

describe('a big board', () => {
  test('5,000 cards with the only winner last: found in linear time', () => {
    const inputs: TrackInput[] = []
    for (let i = 0; i < 5_000; i += 1) inputs.push(track(`d_${i}`, `Done ${i}`, { registryMarker: 'x' }))
    inputs.push(track('win_1', 'The winner'))
    const board = boardOf(...inputs)
    const start = Date.now()
    const found = nextReady(board)
    const elapsed = Date.now() - start
    expect(found?.title).toBe('The winner')
    expect(elapsed).toBeLessThan(500)
  })

  test('5,000 ready cards: the first in registry order wins and the header renders in time', () => {
    const inputs: TrackInput[] = []
    for (let i = 0; i < 5_000; i += 1) inputs.push(track(`r_${i}`, `Ready ${i}`, { lastChange: NOW - i }))
    const board = boardOf(...inputs)
    const start = Date.now()
    const html = sectionOf(board)
    const elapsed = Date.now() - start
    expect(lineOf(html)).toBe('Next ready: Ready 0 · Task: Work of r_0')
    expect(elapsed).toBeLessThan(5_000)
  })
})

// ---------------------------------------------------------------------------
// The style rule.

const ruleBody = (css: string, selector: string): string | null => {
  const open = css.indexOf(`${selector} {`)
  if (open < 0) return null
  const close = css.indexOf('}', open)
  return css.slice(open + selector.length + 2, close)
}

describe('the .mb .next-ready rule', () => {
  const body = ruleBody(BOARD_CSS, '.mb .next-ready') ?? ''

  test('exists once, is a block under the toggle, and wraps a long text', () => {
    expect(BOARD_CSS.split('.mb .next-ready').length - 1).toBe(1)
    expect(body).toContain('display: block')
    expect(body).toMatch(/overflow-wrap:\s*(anywhere|break-word)/)
  })

  test('never clips, never truncates, and never hides the text', () => {
    expect(body).not.toMatch(/white-space:\s*(nowrap|pre)\b/)
    expect(body).not.toContain('text-overflow')
    expect(body).not.toMatch(/overflow(-x|-y)?:\s*(hidden|clip|scroll|auto)/)
    expect(body).not.toMatch(/display:\s*none/)
    expect(body).not.toMatch(/visibility:\s*hidden/)
    expect(body).not.toMatch(/\b(height|max-height|width|min-width):/)
    expect(body).not.toMatch(/position:\s*(absolute|fixed)/)
  })

  test('the header block does not turn the line into a flex or grid item', () => {
    const head = ruleBody(BOARD_CSS, '.mb .repo-head') ?? ''
    expect(head).not.toBe('')
    expect(head).not.toMatch(/display:\s*(flex|inline-flex|grid|inline-grid|inline)/)
    expect(head).not.toMatch(/white-space:\s*nowrap/)
    expect(head).not.toMatch(/overflow:\s*hidden/)
    const section = ruleBody(BOARD_CSS, '.mb .repo') ?? ''
    expect(section).not.toMatch(/overflow(-x)?:\s*hidden/)
  })

  test('colours come from --oc variables only', () => {
    expect(body).toContain('var(--oc-')
    expect(body).not.toMatch(/#[0-9a-fA-F]{3,8}\b/)
    expect(body).not.toMatch(/\b(rgb|rgba|hsl|hsla)\(/)
    expect(body).not.toContain('url(')
  })
})

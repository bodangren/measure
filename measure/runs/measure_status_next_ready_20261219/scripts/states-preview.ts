// Throwaway harness for Task 1.5 (UX browser review, run 12526). Invented data only.
// It renders the real renderPage with these sections, to check the header line:
//   1. a loading section (no line expected),
//   2. an error section (no line expected),
//   3. a ready section with no next ready card (line "Next ready: none"),
//   4. a ready section with a very long title and a long unbroken task token (wrap check),
//   5. a ready section whose task label hits the 140 character cap.
import type { Card } from '/home/daniebo/Desktop/measure/extensions/measure-status/src/board'
import { renderPage, type UiState } from '/home/daniebo/Desktop/measure/extensions/measure-status/src/render'
import { BOARD_CSS } from '/home/daniebo/Desktop/measure/extensions/measure-status/src/styles'

const theme = new URLSearchParams(window.location.search).get('theme') === 'dark' ? 'dark' : 'light'
document.documentElement.setAttribute('data-oc-theme', theme)
const style = document.createElement('style')
style.textContent = BOARD_CSS
document.head.appendChild(style)

const card = (over: Partial<Card>): Card => ({
  repo: 'x',
  title: 'T',
  trackId: 't',
  column: 'planned',
  state: 'next',
  reason: 'Next in line: x',
  position: { phase: 1, phases: 1, task: 1, tasks: 1 },
  marker: ' ',
  taskText: 'x',
  note: null,
  line: null,
  registered: true,
  lastChange: 1,
  doneDate: null,
  doneSource: null,
  archived: false,
  ...over,
})

const repo = (id: string) => ({ id, path: `~/Desktop/${id}` })
const longToken = 'Z'.repeat(150)
const capTask = 'Task: ' + 'word '.repeat(40).trim()

const states = [
  { status: 'loading' as const, repo: repo('inv-loading') },
  { status: 'error' as const, repo: repo('inv-error'), code: 'NOT_FOUND', line: 'No Measure tracks file at ~/Desktop/inv-error/measure/tracks.md.' },
  {
    status: 'ready' as const,
    repo: repo('inv-none'),
    board: { repo: 'inv-none', cards: [card({ repo: 'inv-none', title: 'Closed one', column: 'done', state: 'done', reason: null, position: null, marker: null, taskText: null, doneDate: '2026-12-01' })] },
  },
  {
    status: 'ready' as const,
    repo: repo('inv-long-unbroken-token-repo-name-that-has-no-spaces-at-all-to-test-wrap'),
    board: {
      repo: 'inv-long',
      cards: [
        card({ repo: 'inv-long', title: `Title ${longToken}`, taskText: `Task: ${longToken}` }),
      ],
    },
  },
  {
    status: 'ready' as const,
    repo: repo('inv-cap'),
    board: {
      repo: 'inv-cap',
      cards: [
        card({
          repo: 'inv-cap',
          title: 'A normal title with several words in it to wrap on a narrow screen',
          taskText: (capTask + ' ' + 'more'.repeat(10)).slice(0, 140) + '…',
        }),
      ],
    },
  },
]

const ui: UiState = {
  open: { 'inv-none': false, [states[3]!.repo.id]: false, 'inv-cap': true },
  doneOpen: {},
  expanded: {},
}
const root = document.querySelector('#root') as HTMLElement
root.innerHTML = renderPage({ states, ui, now: 1797668574288, busy: false })

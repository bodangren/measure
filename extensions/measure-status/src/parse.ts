// Pure parse functions over the text of the Measure files. No host calls, so
// the tests call them directly.
import type { Marker, Phase, Plan, Position, Task, TrackEntry } from './types'

const TRACK_BOLD = /^- \[([ ~xb])\] \*\*Track: (.+?)\*\*/
const TRACK_LINKED = /^- \[([ ~xb])\] \[([^\]]+)\]\(([^)\s]+)\)/
const LINK_LINE = /\*Link: \[[^\]]*\]\(([^)\s]+)\)\*/
const ENTRY = /^- \[[ ~xb]\] /
const MD_LINK = /\]\(([^)\s]+)\)/

const PHASE = /^## Phase\b/
const SECTION = /^#{1,2} /
const TASK = /^- \[([ ~xb])\] (.*)$/
const SUB_BULLET = /^\s*[-*+]\s/
const INDENTED = /^\s+\S/
const SHA = /(?:^|\s)`?([0-9a-f]{7,40})`?\s*$/
const CHECKPOINT = /\s*\[checkpoint: ([0-9a-f]{7,40})\]/
const OWNER = /\bdeferred:([A-Za-z0-9._;-]*)/
const LABEL_SHA = /\s`?[0-9a-f]{7,40}`?\s*$/

/** FR-10: the text after `deferred:`, keeping `-`, `_`, `.`, and `;`. */
export const ownerToken = (text: string): string | null => {
  const match = OWNER.exec(text)
  if (match === null) return null
  const token = (match[1] ?? '').replace(/[._;-]+$/, '')
  return token === '' ? null : token
}

/**
 * FR-9: the first `deferred:<owner>` tag of a task. The first line counts, then
 * each wrapped continuation line. The scan stops at a sub-bullet, the next
 * task, or the next heading. Only an indented line is a continuation.
 */
const ownerOf = (lines: readonly string[], at: number, firstLine: string): string | null => {
  const own = ownerToken(firstLine)
  if (own !== null) return own
  for (let j = at + 1; j < lines.length; j += 1) {
    const line = lines[j] ?? ''
    if (SECTION.test(line) || TASK.test(line) || SUB_BULLET.test(line)) break
    if (!INDENTED.test(line)) continue
    const found = ownerToken(line)
    if (found !== null) return found
  }
  return null
}

/** FR-3: the task text for a card without its SHA and checkpoint, capped at 140. */
export const taskLabel = (text: string): string => {
  const withoutCheckpoint = text.replace(CHECKPOINT, ' ')
  const withoutSha = withoutCheckpoint.replace(LABEL_SHA, '')
  const collapsed = withoutSha.replace(/\s+/g, ' ').trim()
  return collapsed.length > 140 ? `${collapsed.slice(0, 140)}…` : collapsed
}

/**
 * A Google Task id on a task line: the text `Task` plus whitespace plus an
 * id of letters, digits, `_`, or `-` in one of two forms. Form 1 has 10 or
 * more characters with a digit and a non-digit. Form 2 has 20 or more
 * characters with a small letter and a capital letter, because Google also
 * makes ids with no digit. A plan number such as `Task 1.5:` or `Task 12`,
 * a normal word, and a long lowercase name with no digit never count. The
 * scan covers all the text it gets. The board gives it `task.text`, the first
 * task line only.
 */
const TASK_ID = /Task\s+(?:(?=[A-Za-z0-9_-]*[A-Za-z_-])(?=[0-9A-Za-z_-]*\d)[A-Za-z0-9_-]{10,}|(?=[A-Za-z0-9_-]*[a-z])(?=[A-Za-z0-9_-]*[A-Z])[A-Za-z0-9_-]{20,})(?![A-Za-z0-9_-])/m

/** True when the task text names a Google Task id on its first or continuation lines. */
export const hasTaskId = (text: string): boolean => TASK_ID.test(text)

/** Joins path parts and resolves `.` and `..` segments. */
export const joinPath = (...parts: string[]): string => {
  const out: string[] = []
  for (const segment of parts.join('/').split('/')) {
    if (segment === '' || segment === '.') continue
    if (segment === '..') out.pop()
    else out.push(segment)
  }
  return (parts[0]?.startsWith('/') ? '/' : '') + out.join('/')
}

/** The folder part of a path. */
export const dirname = (path: string): string => joinPath(path, '..')

/** The target of the first markdown link on a line that matches `label`. */
export const findLink = (md: string, label: RegExp): string | null => {
  for (const line of md.split('\n')) {
    if (!label.test(line)) continue
    const link = MD_LINK.exec(line)
    if (link) return link[1] ?? null
  }
  return null
}

/** `./tracks/<id>/` or `archive/<id>/index.md` as `tracks/<id>`, `archive/<id>`. */
const folderOf = (target: string): string => joinPath(target.replace(/\/index\.md$/, ''))

const entryOf = (line: number, marker: string, name: string, target: string): TrackEntry => {
  const folder = folderOf(target)
  return { line, marker: marker as Marker, name: name.trim(), id: folder.split('/').pop() ?? folder, folder }
}

/** All entries of tracks.md, in both entry formats, in file order. */
export const parseTracks = (md: string): TrackEntry[] => {
  const lines = md.split('\n')
  const tracks: TrackEntry[] = []
  lines.forEach((line, i) => {
    const bold = TRACK_BOLD.exec(line)
    if (bold) {
      // Scan the lines after the track line, in order, until the first line
      // that matches ENTRY (the next track line) or the first markdown heading
      // line, or the end of the text. Take the first Link line in that range.
      for (let j = i + 1; j < lines.length; j++) {
        const next = lines[j] ?? ''
        if (ENTRY.test(next)) break
        if (/^#{1,6} /.test(next)) break
        const link = LINK_LINE.exec(next)
        if (link) {
          tracks.push(entryOf(i, bold[1] ?? ' ', bold[2] ?? '', link[1] ?? ''))
          break
        }
      }
      return
    }
    const linked = TRACK_LINKED.exec(line)
    if (linked) tracks.push(entryOf(i, linked[1] ?? ' ', linked[2] ?? '', linked[3] ?? ''))
  })
  return tracks
}

/** The phases of plan.md with their top-level tasks. */
export const parsePlan = (md: string): Plan => {
  const plan: Plan = { phases: [] }
  const lines = md.split('\n')
  let phase: Phase | null = null
  for (let i = 0; i < lines.length; i += 1) {
    const line = lines[i] ?? ''
    if (SECTION.test(line)) {
      phase = null
      if (PHASE.test(line)) {
        phase = {
          line: i,
          title: line.slice(3).replace(CHECKPOINT, '').trim(),
          checkpoint: CHECKPOINT.exec(line)?.[1] ?? null,
          tasks: [],
        }
        plan.phases.push(phase)
      }
      continue
    }
    if (phase === null) continue
    const task = TASK.exec(line)
    if (task === null) continue
    const text = (task[2] ?? '').trim()
    phase.tasks.push({
      line: i,
      marker: (task[1] ?? ' ') as Marker,
      text,
      sha: SHA.exec(text)?.[1] ?? null,
      deferredOwner: ownerOf(lines, i, text),
    })
  }
  return plan
}

/** True for `[ ]`, `[~]`, and a `[b]` task with no `deferred:<owner>` field. */
export const isOpen = (task: Task): boolean =>
  task.marker === ' ' || task.marker === '~' || (task.marker === 'b' && task.deferredOwner === null)

/** All top-level tasks of the plan, in order. */
export const tasksOf = (plan: Plan): Task[] => plan.phases.flatMap(phase => phase.tasks)

/** The first `[~]` task of the plan. */
export const currentTask = (plan: Plan): Task | null =>
  tasksOf(plan).find(task => task.marker === '~') ?? null

/** The first open task that is not `[~]`: the next task to start. */
export const nextTask = (plan: Plan): Task | null =>
  tasksOf(plan).find(task => task.marker === ' ') ?? null

/**
 * The active track: the first `[~]` track whose plan has a `[~]` task, else
 * the first `[~]` track. `plans` maps a track id to its parsed plan.
 */
export const selectActive = (
  tracks: readonly TrackEntry[],
  plans: ReadonlyMap<string, Plan>,
): TrackEntry | null => {
  const inProgress = tracks.filter(track => track.marker === '~')
  const working = inProgress.find(track => {
    const plan = plans.get(track.id)
    return plan !== undefined && currentTask(plan) !== null
  })
  return working ?? inProgress[0] ?? null
}

/** The count of `[b]` tasks in the plan, with or without an owner. */
export const blockedCount = (plan: Plan): number =>
  tasksOf(plan).filter(task => task.marker === 'b').length

/** The phase and task numbers of the `[~]` task, else of the first open task. */
export const position = (plan: Plan): Position => {
  const all = plan.phases.flatMap((phase, p) => phase.tasks.map((task, t) => ({ task, p, t })))
  const at = all.find(one => one.task.marker === '~') ?? all.find(one => isOpen(one.task))
  const phases = plan.phases.length
  if (at === undefined) return { phase: phases, phases, task: 0, tasks: 0, current: null }
  return { phase: at.p + 1, phases, task: at.t + 1, tasks: plan.phases[at.p]?.tasks.length ?? 0, current: at.task }
}
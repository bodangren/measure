// Pure guard decisions. Each takes a GuardContext and the call, and returns
// null to allow it or { deny } with the text the agent reads.
import type {
  ClosingTrack,
  CommitCheck,
  CommitCommand,
  Decision,
  GuardContext,
  Mode,
  Plan,
  RedState,
  SetupChoice,
  Snapshot,
  StopAction,
  TrackClose,
  TrackEntry,
} from '../types'
import { currentTask, isOpen, joinPath, nextTask, parsePlan, parseTracks, tasksOf } from './parse.ts'

/** The text every deny ends with: the bypass. */
export const BYPASS = 'If this block is wrong, the user can run /measure-off.'

/** True when `path` is `folder` or lies under it. */
export const isInside = (folder: string, path: string): boolean => {
  const f = joinPath(folder)
  const p = joinPath(path)
  return p === f || p.startsWith(`${f}/`)
}

/**
 * True when `path` (absolute, or relative to the project root) lies under a
 * folder of the allow list. Whole segments, case-sensitive, `..` resolved.
 */
export const isAllowed = (snapshot: Snapshot, path: string): boolean => {
  const target = path.startsWith('/') ? joinPath(path) : joinPath(snapshot.root, path)
  return snapshot.allow.folders.some(folder => isInside(joinPath(snapshot.root, folder), target))
}

/** A path relative to the project root, for the texts the agent reads. */
export const relative = (snapshot: Snapshot, path: string): string =>
  isInside(snapshot.root, path) ? joinPath(path).slice(joinPath(snapshot.root).length + 1) : path

/** True when `path` lies under a `.config` folder. The guard treats such a path as its own work even outside the project root, so the installer targets stay guarded. */
export const isConfigPath = (path: string): boolean => {
  const p = joinPath(path)
  return p.includes('/.config/') || p.endsWith('/.config')
}

/** True when a shell command runs the Measure skill installer. The installer writes its own targets, so the guard lets it pass with no active task. */
export const isInstallerCommand = (command: string): boolean => command.includes('install-measure-skill')

/**
 * The edit guard (guard and strict modes): denies a write to a file inside
 * the project root and outside measure/ while no task in the active plan has
 * `[~]`. It also denies a write under `.config` outside the root, so the
 * installer targets stay guarded. Allows on a parse error, outside the
 * project, and in advise mode.
 */
export const editDecision = (context: GuardContext, path: string): Decision => {
  const { snapshot, mode } = context
  if (mode === 'advise' || snapshot === null || context.guardsOff !== null) return null
  if (needsSetup(snapshot)) {
    const isAsking = context.setupChoice === null || context.setupChoice === 'pending'
    return isAsking && isInside(snapshot.root, path) ? { deny: SETUP_DENY } : null
  }
  if (!snapshot.hasMeasure || snapshot.parseError !== null) return null
  if (isInside(joinPath(snapshot.root, 'measure'), path)) return null
  if (!isInside(snapshot.root, path) && !isConfigPath(path)) return null
  if (isAllowed(snapshot, path)) return null

  const { active } = snapshot
  if (active === null) {
    return {
      deny: `measure-guard: no track is in progress, so this edit belongs to no task. Create a track (Measure new-track), or mark a track \`[~]\` in measure/tracks.md. Then do the edit again. ${BYPASS}`,
    }
  }
  if (currentTask(active.plan) !== null) return null
  const next = nextTask(active.plan)
  return {
    deny: `measure-guard: no task in the track "${active.entry.name}" is in progress. Mark the next task \`[~]\` in ${relative(snapshot, active.planPath)}${next === null ? '' : ` (${next.text})`}. Then do the edit again. ${BYPASS}`,
  }
}

/** The prompt the `[ Set up Measure ]` button sends to the agent. */
export const SETUP_PROMPT =
  'Set up Measure in this project: run the Measure setup workflow (the measure skill, "setup").'

/** True for a git repository with no measure/ folder: the mod asks the user. */
export const needsSetup = (snapshot: Snapshot | null): boolean =>
  snapshot !== null && snapshot.isRepo && !snapshot.hasMeasure

/**
 * The band text for a repository with no measure/ folder, by the answer;
 * null when the band shows nothing (no question, or turned off).
 */
export const setupBandText = (choice: SetupChoice | null): string | null => {
  if (choice === null || choice === 'pending') return 'Measure · this repository has no measure/ folder.'
  if (choice === 'setup') return 'Measure · setup requested.'
  return null
}

/** The deny text while the setup question has no answer. */
export const SETUP_DENY = `measure-guard: this git repository has no measure/ folder. Ask the user: "Do you want to set up Measure, or turn off measure-guard for this session?" The user answers with the buttons [ Set up Measure ] or [ Turn off for session ] above the prompt. Do the edit after the user answers. ${BYPASS}`

/** The $.store key that keeps /measure-off repo for a repository root. */
export const offKey = (root: string): string => `off:${root}`

/** The tool inputs that write a whole file or replace a part of one. */
export type FileEdit =
  | { tool: 'Edit'; old_string: string; new_string: string; replace_all?: boolean }
  | { tool: 'Write'; content: string }

/** The file text after the edit; null when the edit does not apply. */
export const applyEdit = (edit: FileEdit, text: string): string | null => {
  if (edit.tool === 'Write') return edit.content
  if (!text.includes(edit.old_string)) return null
  return edit.replace_all === true
    ? text.split(edit.old_string).join(edit.new_string)
    : text.replace(edit.old_string, () => edit.new_string)
}

/** True when the guards of guard and strict mode apply. */
const isGuarding = (context: GuardContext): boolean => context.mode !== 'advise' && context.guardsOff === null

/** The tracks that are not `[x]` in `before` and are `[x]` in `after`. */
export const closedTracks = (before: string, after: string): TrackEntry[] => {
  const was = new Map(parseTracks(before).map(track => [track.id, track.marker]))
  return parseTracks(after).filter(track => track.marker === 'x' && was.get(track.id) !== 'x')
}

/**
 * The closeout guard for tracks.md (guard and strict): denies a track change
 * to `[x]` while its plan has an open task (`[ ]`, `[~]`, or `[b]` with no
 * owner). On an allow, the note lists all `[b]` tasks of the closed plans.
 */
export const trackCloseDecision = (context: GuardContext, closing: readonly ClosingTrack[]): TrackClose => {
  if (!isGuarding(context)) return { decision: null, note: null }
  const problems: string[] = []
  const blocked: string[] = []
  const superseded: string[] = []
  for (const { entry, plan, supersededBy } of closing) {
    if (plan === null) continue
    const tasks = tasksOf(plan)
    const open = tasks.filter(isOpen)
    const skip = typeof supersededBy === 'string' && supersededBy !== ''
    if (open.length > 0 && !skip) {
      const listed = open.slice(0, 10).map(task => {
        const why = task.marker === 'b' ? ' (needs a deferred:<owner> field)' : ''
        return `  - [${task.marker}] ${task.text}${why}`
      })
      const more = open.length > 10 ? [`  - and ${open.length - 10} more`] : []
      problems.push(`"${entry.name}" has ${open.length} open task(s):`, ...listed, ...more)
    }
    blocked.push(...tasks.filter(task => task.marker === 'b').map(task => `  - [b] ${task.text}`))
    if (skip) superseded.push(`  - "${entry.name}" closes as superseded by ${supersededBy}; its open tasks stay open.`)
  }
  if (problems.length > 0) {
    return {
      decision: {
        deny: [
          'measure-guard: a track can change to [x] only when its plan has no open task.',
          ...problems,
          `Close these tasks first. A human-gated task can stay [b] with a deferred:<owner> field. ${BYPASS}`,
        ].join('\n'),
      },
      note: null,
    }
  }
  const notes: string[] = []
  if (blocked.length > 0) {
    notes.push(['measure-guard: the closed track has these [b] tasks. List them for the user in your report:', ...blocked].join('\n'))
  }
  if (superseded.length > 0) {
    notes.push(['Superseded tracks:', ...superseded].join('\n'))
  }
  return { decision: null, note: notes.length === 0 ? null : notes.join('\n') }
}

/** The target of a superseded plan; null unless the plan says `Superseded by` and the metadata status is `superseded`. */
export const supersededTarget = (planText: string, metadataText: string | null): string | null => {
  const match = planText.match(/^Superseded by (\S+?)[,.]?(\s|$)/m)
  if (match === null) return null
  if (metadataText === null) return null
  let metadata: unknown
  try {
    metadata = JSON.parse(metadataText)
  } catch {
    return null
  }
  if (metadata === null || typeof metadata !== 'object') return null
  if ((metadata as { status?: unknown }).status !== 'superseded') return null
  return match[1] ?? null
}

/** The ra-quota role of each Measure agent that the spawn-route guard checks. */
export const ROLE_OF_AGENT: Record<string, string> = {
  'measure-mid-red': 'red',
  'measure-jr-green': 'green',
  'measure-review-a-correctness': 'review-a',
  'measure-review-b-security': 'review-b',
  'measure-review-c-ux-api': 'review-c',
  'measure-adversarial-testing': 'adversarial',
  'measure-strategy': 'strategy',
  'measure-spec-review': 'spec-review',
  'measure-phase-acceptance': 'phase-acceptance',
  'measure-final-acceptance': 'final-acceptance',
  'measure-closeout': 'record',
  'measure-ux-browser-review': 'review-c',
}

/** ra-quota roles the guard knows that no Measure agent maps to yet. */
export const KNOWN_ROLES: readonly string[] = ['vision-review']

/** The brief asks the role to read pictures when it names one of these, case-insensitive. */
const UX_PICTURE_RE = /screenshot|image|picture|\.png|vision/i

/** The refusal for a text brief that names a route of `vision-review` only. The word `vision-review` in the brief makes it a picture brief. */
const VISION_ONLY_DENY = "This route is approved for vision-review only. If this review reads screens, write 'vision-review' in the spawn text."

/** True when the spawn brief asks the role to read pictures. */
export const readsPictures = (prompt: string | null | undefined): boolean =>
  typeof prompt === 'string' && UX_PICTURE_RE.test(prompt)

/** The ra-quota routes file, relative to the home folder. */
export const ROUTES_FILE = '.config/ra-quota/routes.json'

/** The command that prints one approved route of a role. */
export const ROUTE_PICK = '/home/daniebo/Desktop/advantage-pr/scripts/jobs/ra-quota pick'

/** The agent, the model, and the brief a spawn call names; model and prompt are null when the call names none. */
export type RoleSpawn = { agent: string; model: string | null; prompt: string | null }

/** The first non-empty string among `values`, trimmed; null when there is none. */
const firstText = (values: readonly unknown[]): string | null => {
  const found = values.find(value => typeof value === 'string' && value.trim() !== '')
  return typeof found === 'string' ? found.trim() : null
}

/**
 * The brief of a spawn call, as written: the first non-blank string, not trimmed. A trim would cut a U+FEFF
 * at the start of the brief, and the duel tool does not (Python `str.strip` keeps U+FEFF), so the marker
 * check needs the raw text.
 */
const firstBrief = (values: readonly unknown[]): string | null => {
  const found = values.find(value => typeof value === 'string' && value.trim() !== '')
  return typeof found === 'string' ? found : null
}

/** The agent, model, and brief of a tool call that spawns a subagent: the OpenCode `subagent` tool (`agent`) or a `task` tool (`subagent_type`). Null for every other call. */
export const roleSpawnOf = (tool: string, input: unknown): RoleSpawn | null => {
  const name = tool.toLowerCase()
  if (name !== 'subagent' && name !== 'task') return null
  if (input === null || typeof input !== 'object') return null
  const fields = input as Record<string, unknown>
  const agent = firstText([fields.agent, fields.subagent_type, fields.subagentType])
  if (agent === null) return null
  return { agent, model: firstText([fields.model]), prompt: firstBrief([fields.prompt, fields.description, fields.task, fields.text]) }
}

/** The approved route strings of one role in the routes file text; null when the file is unreadable or the role has no route. */
export const approvedRoutes = (text: string | null, role: string): string[] | null => {
  if (text === null) return null
  let parsed: unknown
  try {
    parsed = JSON.parse(text)
  } catch {
    return null
  }
  if (parsed === null || typeof parsed !== 'object') return null
  const roles = (parsed as { roles?: unknown }).roles
  if (roles === null || typeof roles !== 'object') return null
  const list = (roles as Record<string, unknown>)[role]
  if (!Array.isArray(list)) return null
  const routes = list
    .map(item => (item !== null && typeof item === 'object' ? firstText([(item as { route?: unknown }).route]) : null))
    .filter((route): route is string => route !== null)
  return routes.length === 0 ? null : routes
}

/** The ra-quota stage file, relative to the home folder. */
export const STAGES_FILE = '.config/ra-quota/stages.json'

/** The duel database, relative to the home folder. */
export const DUEL_DB_FILE = '.local/state/ra-quota/duels/duels.sqlite'

/**
 * The marker line that the first message of a duel side b holds (`duel pick` prints it as `marker_b`). The
 * duel tool binds a side to a session when one trimmed line of the first message equals the marker
 * (`_has_marker` in scripts/jobs/duellib.py), so the guard needs the same whole trimmed line.
 */
export const DUEL_SIDE_B_LINE_RE = /^Duel: (d-\d+) side b$/

/**
 * The characters that Python `str.strip()` removes, as the duel tool (`_has_marker`) trims a line. It does not
 * hold U+FEFF, which JavaScript `trim()` removes: a line with a BOM at an edge is not the marker line.
 */
const MARKER_EDGE_RE = /^[\t\n\v\f\r\x1c-\x1f \x85\xa0\u1680\u2000-\u200a\u2028\u2029\u202f\u205f\u3000]+|[\t\n\v\f\r\x1c-\x1f \x85\xa0\u1680\u2000-\u200a\u2028\u2029\u202f\u205f\u3000]+$/g

/** Any text that looks like a side b marker: a quoted marker, a marker inside a longer line, or a second marker. */
export const DUEL_SIDE_B_MENTION_RE = /Duel:\s*d-\d+\s+side b\b/

/** The duel row fields the guard needs; `state` is `open` or `offered` while side b may still start. */
export type DuelSideRow = { id: string; role: string; repo: string; bRoute: string; bClass: string; state: string }

/** What the guard knows about a trial route: the stage file text and the duel row named by the brief marker. */
export type TrialEvidence = { stagesText: string | null; duel: DuelSideRow | null }

/**
 * The duel id named by the side b marker of the brief. The brief must hold exactly one line that looks like a
 * marker, and after trimming it must equal `Duel: d-<id> side b`. A brief with no marker line, with two, with a
 * quoted marker, or with a marker inside a longer line gives null (fail closed).
 */
export const duelSideBId = (prompt: string | null | undefined): string | null => {
  if (typeof prompt !== 'string') return null
  let id: string | null = null
  let seen = 0
  for (const line of prompt.split(/\r\n|\r|\n/)) {
    if (!DUEL_SIDE_B_MENTION_RE.test(line)) continue
    seen += 1
    const found = DUEL_SIDE_B_LINE_RE.exec(line.replace(MARKER_EDGE_RE, ''))
    id = found === null ? null : found[1] ?? null
  }
  return seen === 1 ? id : null
}

/** The sentence that a refusal adds so a trial side b spawn can name what the guard needs. */
const TRIAL_HINT = 'A stage trial route is allowed only as side b, with the line `Duel: d-<id> side b` in the brief of the duel caller.'

/** The duel states in which side b can still start. */
const SIDE_B_STATES: readonly string[] = ['open', 'offered']

/**
 * The duel id when the spawn is the side b of an open duel and its model is a stage `trial` route that covers the
 * repo of the duel (Daniel, 2026-12-20: "Model should be tested as soon as possible in as high a rotation
 * early on as possible so that they can be properly ranked."). The brief must carry the side b marker of a
 * duel whose `b_route` is the spawn model and whose role is the role of the agent. The stage record is the
 * approval. A trial route as side a, as a normal spawn, or as the side b of another route or role is refused.
 */
export const trialSideB = (trial: TrialEvidence | null | undefined, role: string, model: string, prompt: string | null): string | null => {
  if (trial === null || trial === undefined || trial.stagesText === null || trial.duel === null) return null
  const id = duelSideBId(prompt)
  const duel = trial.duel
  if (id === null || duel.id !== id) return null
  if (duel.bRoute !== model || duel.role !== role || duel.bClass !== 'trial') return null
  if (!SIDE_B_STATES.includes(duel.state)) return null
  const record = stageRecordOf(trial.stagesText, model)
  if (record === null) return null
  const { stage, repos } = record as { stage?: unknown; repos?: unknown }
  if (stage !== 'trial') return null
  if (repos !== 'all' && !(Array.isArray(repos) && repos.includes(duel.repo))) return null
  return duel.id
}

/** The stage record of one route in the stage file text; null when the text is not JSON or the route has no record. */
const stageRecordOf = (stagesText: string, model: string): Record<string, unknown> | null => {
  let parsed: unknown
  try {
    parsed = JSON.parse(stagesText)
  } catch {
    return null
  }
  if (parsed === null || typeof parsed !== 'object') return null
  const routes = (parsed as { routes?: unknown }).routes
  if (routes === null || typeof routes !== 'object') return null
  const record = (routes as Record<string, unknown>)[model]
  if (record === null || typeof record !== 'object') return null
  return record as Record<string, unknown>
}

/**
 * True when the stage file names the model as a `trial` route. A trial route that is off the role allowlist is
 * approved only through `trialSideB`. A trial route on the allowlist keeps its ordinary approval unless the brief
 * holds a side b marker. A missing or malformed stage file, a null model, or a route with no record is not a
 * trial route, so the allowlist decides as before.
 */
export const isTrialStage = (trial: TrialEvidence | null | undefined, model: string | null): boolean => {
  if (trial === null || trial === undefined || trial.stagesText === null || model === null) return false
  const record = stageRecordOf(trial.stagesText, model)
  return record !== null && record.stage === 'trial'
}

/** The spawn-route guard (guard and strict): a `measure-*` spawn must name a route in the approved list of its role. An unknown Measure role, a spawn that names no model, and a missing or unreadable routes file are allowed with a warning note. `measure-ux-browser-review` maps to `review-c`; a picture brief also accepts `vision-review`. */
export const roleSpawnDecision = (context: GuardContext, routesText: string | null, spawn: RoleSpawn, trial?: TrialEvidence | null): { decision: Decision; note: string | null } => {
  const trialNote = (role: string): { decision: Decision; note: string | null } | null => {
    if (spawn.model === null) return null
    const duelId = trialSideB(trial, role, spawn.model, spawn.prompt)
    if (duelId === null) return null
    const kind = role.startsWith('review') || role === 'vision-review'
      ? 'The side b of a review duel ranks the route only.'
      : `The role is ${role}: the duel tool judges side b by its own rules.`
    return { decision: null, note: `measure-guard: "${spawn.model}" is a stage trial route and the side b of duel ${duelId}, so the guard allowed it. ${kind}` }
  }
  if (!isGuarding(context)) return { decision: null, note: null }
  if (!spawn.agent.startsWith('measure-')) return { decision: null, note: null }
  const role = ROLE_OF_AGENT[spawn.agent]
  if (role === undefined) {
    return { decision: null, note: `measure-guard: "${spawn.agent}" is not in the route map, so the guard did not check its model.` }
  }
  // A route on the role allowlist keeps its ordinary approval (the routes file decides; PM 2026-12-21). A stage
  // trial route on the allowlist is checked as side b only when the brief holds a side b marker (FR-1, F13).
  const checkAsTrial = isTrialStage(trial, spawn.model) && DUEL_SIDE_B_MENTION_RE.test(spawn.prompt ?? '')
  if (spawn.agent === 'measure-ux-browser-review') {
    const textRoutes = approvedRoutes(routesText, 'review-c')
    if (!readsPictures(spawn.prompt ?? null)) {
      if (textRoutes === null) {
        return { decision: null, note: `measure-guard: cannot read the approved routes of role "review-c" in ~/${ROUTES_FILE}, so the guard did not check the model of "${spawn.agent}".` }
      }
      if (spawn.model === null) {
        return { decision: null, note: `measure-guard: "${spawn.agent}" names no model, so the guard did not check its route. Pass the route that ${ROUTE_PICK} review-c prints.` }
      }
      if (textRoutes.includes(spawn.model) && !checkAsTrial) return { decision: null, note: null }
      const asTrial = trialNote('review-c')
      if (asTrial !== null) return asTrial
      if (!textRoutes.includes(spawn.model) && approvedRoutes(routesText, 'vision-review')?.includes(spawn.model)) {
        return { decision: { deny: VISION_ONLY_DENY }, note: null }
      }
      return {
        decision: {
          deny: [
            `measure-guard: "${spawn.agent}" names the model "${spawn.model}", which is not an approved route of role "review-c".`,
            'The approved routes are:',
            ...textRoutes.map(route => `  - ${route}`),
            `Run ${ROUTE_PICK} review-c and use the route it prints. ${TRIAL_HINT} ${BYPASS}`,
          ].join('\n'),
        },
        note: null,
      }
    }
    const visionRoutes = approvedRoutes(routesText, 'vision-review')
    const approved = [...new Set([...(textRoutes ?? []), ...(visionRoutes ?? [])])]
    if (approved.length === 0) {
      return { decision: null, note: `measure-guard: cannot read the approved routes of roles "review-c" and "vision-review" in ~/${ROUTES_FILE}, so the guard did not check the model of "${spawn.agent}".` }
    }
    if (spawn.model === null) {
      return { decision: null, note: `measure-guard: "${spawn.agent}" names no model, so the guard did not check its route. Pass the route that ${ROUTE_PICK} review-c or ${ROUTE_PICK} vision-review prints.` }
    }
    if (approved.includes(spawn.model) && !checkAsTrial) return { decision: null, note: null }
    const asTrialVision = trialNote('review-c')
    if (asTrialVision !== null) return asTrialVision
    return {
      decision: {
        deny: [
          `measure-guard: "${spawn.agent}" names the model "${spawn.model}", which is not an approved route of roles "review-c" and "vision-review".`,
          'The approved routes are:',
          ...approved.map(route => `  - ${route}`),
          `Run ${ROUTE_PICK} review-c or ${ROUTE_PICK} vision-review and use the route it prints. ${TRIAL_HINT} ${BYPASS}`,
        ].join('\n'),
      },
      note: null,
    }
  }
  const routes = approvedRoutes(routesText, role)
  if (routes === null) {
    return { decision: null, note: `measure-guard: cannot read the approved routes of role "${role}" in ~/${ROUTES_FILE}, so the guard did not check the model of "${spawn.agent}".` }
  }
  if (spawn.model === null) {
    return { decision: null, note: `measure-guard: "${spawn.agent}" names no model, so the guard did not check its route. Pass the route that ${ROUTE_PICK} ${role} prints.` }
  }
  if (routes.includes(spawn.model) && !checkAsTrial) return { decision: null, note: null }
  const asTrialRole = trialNote(role)
  if (asTrialRole !== null) return asTrialRole
  return {
    decision: {
      deny: [
        `measure-guard: "${spawn.agent}" names the model "${spawn.model}", which is not an approved route of role "${role}".`,
        'The approved routes are:',
        ...routes.map(route => `  - ${route}`),
        `Run ${ROUTE_PICK} ${role} and use the route it prints. ${TRIAL_HINT} ${BYPASS}`,
      ].join('\n'),
    },
    note: null,
  }
}

/**
 * The closeout note for plan.md (guard and strict): a task change to `[~]` in
 * phase N+1 while the heading of phase N has no `[checkpoint: <sha>]` gets a
 * reminder of the checkpoint protocol. It never denies: phases can run at the
 * same time, and the plan does not say so. Null when no phase starts that way.
 */
export const phaseStartNote = (context: GuardContext, before: string, after: string): string | null => {
  if (!isGuarding(context)) return null
  const wasActive = new Set(tasksOf(parsePlan(before)).filter(task => task.marker === '~').map(task => task.text))
  const phases = parsePlan(after).phases
  for (const [i, phase] of phases.entries()) {
    const previous = phases[i - 1]
    if (previous === undefined || previous.checkpoint !== null) continue
    if (phase.tasks.some(task => task.marker === '~' && !wasActive.has(task.text))) {
      return `measure-guard: "${phase.title}" starts while the heading of "${previous.title}" has no [checkpoint: <sha>]. This is correct when the two phases run at the same time. When "${previous.title}" is complete, run the Phase Completion Verification and Checkpointing Protocol in measure/workflow.md for it.`
    }
  }
  return null
}

/** The most times strict mode keeps one turn open. */
export const MAX_BLOCKS = 2

/** The path of a `git status --porcelain -z` record: no quotes and no line split. */
const pathOfStatus = (line: string): string => line.slice(3)

/** The paths of the status records from `git status --porcelain -z`. */
export const pathsOfStatus = (lines: readonly string[]): string[] => lines.map(pathOfStatus)

/** The non-empty NUL-separated fields of git output with `-z`. */
export const nulFieldsOf = (output: string): string[] => output.split('\0').filter(field => field !== '')

/**
 * The records of `git status --porcelain -z` from its NUL-separated fields.
 * A rename or copy record is followed by its old path; the record keeps only
 * its new path.
 */
export const statusRecordsOf = (fields: readonly string[]): string[] => {
  const lines: string[] = []
  for (let i = 0; i < fields.length; i += 1) {
    const field = fields[i] ?? ''
    if (field === '') continue
    lines.push(field)
    const xy = field.slice(0, 2)
    if (xy.includes('R') || xy.includes('C')) i += 1
  }
  return lines
}

/** The records of `git status --porcelain -z`. */
export const statusLinesOf = (porcelain: string): string[] => statusRecordsOf(porcelain.split('\0'))


/**
 * The paths (relative to the repository root) of the status lines that are
 * new or changed since the turn start, outside measure/.
 */
export const changedDuringTurn = (start: readonly string[], end: readonly string[]): string[] => {
  const before = new Set(start)
  return end
    .filter(line => !before.has(line))
    .map(pathOfStatus)
    .filter(path => path !== 'measure' && !path.startsWith('measure/'))
}


/** The texts of the `[x]` tasks with no SHA. */
export const unshaTasks = (plan: Plan): string[] =>
  tasksOf(plan)
    .filter(task => task.marker === 'x' && task.sha === null)
    .map(task => task.text)


/** The report-only line: the problems are information, never an order. */
export const REPORT_ONLY = 'Do not edit, commit, or push because of this message. Write these problems in your reply to your orchestrator or the user, and act on them only when they tell you to.'


/** The report text: a head, the problems as list items, and the report-only line. */
export const reportText = (head: string, problems: readonly string[]): string => [head, ...problems.map(one => `- ${one}`), REPORT_ONLY].join('\n')


/**
 * The end-of-turn problems: a `[x]` task with no SHA that was not one at the
 * turn start, and files changed during the turn while no task has `[~]`.
 */
export const turnProblems = (snapshot: Snapshot, changed: readonly string[], knownUnsha: readonly string[]): string[] => {
  if (!snapshot.hasMeasure || snapshot.parseError !== null) return []
  const problems: string[] = []
  const { active } = snapshot
  if (active !== null) {
    const known = new Set(knownUnsha)
    for (const text of unshaTasks(active.plan).filter(one => !known.has(one))) {
      problems.push(`"${text}" is [x] but has no commit SHA. The usual fix is a commit of the task and its 7-character SHA on its line in plan.md.`)
    }
  }
  const outside = changed.filter(path => !isAllowed(snapshot, path))
  if (outside.length > 0 && (active === null || currentTask(active.plan) === null)) {
    const listed = outside.slice(0, 5).join(', ') + (outside.length > 5 ? `, and ${outside.length - 5} more` : '')
    problems.push(`Files changed outside measure/ while no task is in progress: ${listed}. The usual fix is a [~] task in plan.md (or a new track), or a revert of the changes.`)
  }
  return problems
}


/**
 * What to do at the turn end: strict mode keeps the turn open with the
 * problems as the reason, at most MAX_BLOCKS times; then, and in the other
 * modes, the mod reports the problems.
 */
export const stopAction = (mode: Mode, problems: readonly string[], blocks: number): StopAction => {
  if (problems.length === 0) return { block: null, report: false }
  if (mode === 'strict' && blocks < MAX_BLOCKS) {
    return {
      block: reportText('measure-guard (strict): report these problems before you end the turn.', problems),
      report: false,
    }
  }
  return { block: null, report: true }
}


const TEST_FILES = [
  /\.(test|spec)\.[cm]?[jt]sx?$/,
  /(^|\/)test_[^/]+\.(py|sh)$/,
  /_test\.(py|go|rs|exs?|dart|rb)$/,
  /_spec\.rb$/,
  /(^|\/)test-[^/]+\.sh$/,
  /(^|\/)(tests?|__tests__|spec)\/.+\.(rs|[cm]?[jt]sx?|py|rb|go)$/,
  /Tests?\.(java|kt|scala|cs|swift)$/,
]

const CODE_FILE =
  /\.(bash|c|cc|cjs|cpp|cs|cts|cxx|dart|ex|exs|go|h|hpp|java|js|jsx|kt|kts|lua|m|mjs|mts|php|py|rb|rs|scala|sh|svelte|swift|ts|tsx|vue|zig|zsh)$/i

const TEST_COMMANDS = [
  /\b(npm|pnpm|yarn|bun)\s+(run\s+)?test\b/,
  /\b(vitest|jest|mocha|ava|pytest|rspec|phpunit|ctest)\b/,
  /\bnode\s+(?:(?:--?[A-Za-z][\w-]*(?:=\S+)?|-[A-Za-z]+)\s+)*--test(?:-only)?\b/,
  /\bnode\s+--run\s+test\b/,
  /\bcargo\s+nextest\s+run\b/,
  /\bpython3?\s+-m\s+(pytest|unittest)\b/,
  /\b(go|cargo|deno|dart|flutter|mvn|gradle|gradlew|make|mix|dotnet|swift)\s+test\b/,
  /\bclaude\s+plugin\s+test\b/,
  /(^|[\s/])test[-_][\w.-]*\.sh\b/,
]

/** True for a test file by its name: `*.test.ts`, `test_*.py`, `*_test.go`, and similar. */
export const isTestFile = (path: string): boolean => TEST_FILES.some(rule => rule.test(path))


/** True for a code file that is not a test file; Markdown, JSON, and other data pass. */
export const isSourceFile = (path: string): boolean => CODE_FILE.test(path) && !isTestFile(path)


/** True for a command that runs tests: `npm test`, `vitest`, `pytest`, `go test`, and similar. */
export const isTestCommand = (command: string): boolean => TEST_COMMANDS.some(rule => rule.test(command))


/** The key of the `[~]` task of the active track; null when no task has `[~]`. */
export const taskKey = (snapshot: Snapshot | null): string | null => {
  const active = snapshot?.active ?? null
  const task = active === null ? null : currentTask(active.plan)
  return active === null || task === null ? null : `${active.entry.id}|${task.text}`
}


/** The Red state for the task: the kept one when it is the same task, else empty. */
export const redFor = (red: RedState | null, key: string | null): RedState =>
  red !== null && red.taskKey === key ? red : { taskKey: key, testChanged: false, testFailed: false }


/**
 * The TDD guard (strict mode): denies an edit of a source file inside the
 * project and outside measure/ until, for the `[~]` task, a test file
 * changed and a test command failed.
 */
export const tddDecision = (context: GuardContext, red: RedState | null, path: string): Decision => {
  const { snapshot } = context
  if (context.mode !== 'strict' || context.guardsOff !== null) return null
  if (snapshot === null || !snapshot.hasMeasure || snapshot.parseError !== null || snapshot.active === null) return null
  if (!isInside(snapshot.root, path) || isInside(joinPath(snapshot.root, 'measure'), path) || !isSourceFile(path)) return null
  if (isAllowed(snapshot, path)) return null
  const task = currentTask(snapshot.active.plan)
  if (task === null) return null
  const state = redFor(red, taskKey(snapshot))
  if (state.testChanged && state.testFailed) return null
  const missing = [
    state.testChanged ? null : 'change a test file (for example *.test.ts, test_*.py, *_test.go)',
    state.testFailed ? null : 'run the tests and see them fail',
  ].filter(step => step !== null)
  return {
    deny: `measure-guard (strict): write a failing test first. The task "${task.text}" has no Red phase yet. Still to do: ${missing.join('; ')}. Then edit ${relative(snapshot, path)}. ${BYPASS}`,
  }
}


/** The commit message format: `<type>(<scope>): <description>`. */
export const COMMIT_FORMAT = /^[a-z]+\([^)]+\)!?: \S/

/**
 * The documented git global options that may sit between `git` and its
 * subcommand: `-C <dir>` and `-c <value>` (separate or attached),
 * `--git-dir`/`--work-tree`/`--namespace`/`--super-prefix`/`--config-env`/
 * `--attr-source` (separate or `=`), the short flags, and the documented long
 * flags. Without it, `git --no-pager commit …` is not recognized as a commit
 * and the strict guards skip it entirely (fail open).
 */
export const GIT_GLOBAL_OPTION = String.raw`(?:-[Cc]\s+\S+|-[Cc]\S+|--(?:git-dir|work-tree|namespace|super-prefix|config-env|attr-source)=[^\s]+|--(?:git-dir|work-tree|namespace|super-prefix|config-env|attr-source)\s+\S+|-[A-Za-z]+|--(?:paginate|no-pager|bare|no-replace-objects|literal-pathspecs|glob-pathspecs|noglob-pathspecs|icase-pathspecs|no-optional-locks|version|help|html-path|man-path|info-path))`

const GIT_COMMIT = new RegExp(String.raw`\bgit(?:\s+${GIT_GLOBAL_OPTION})*\s+commit\b`)
const GIT_ADD = new RegExp(String.raw`\bgit(?:\s+${GIT_GLOBAL_OPTION})*\s+add\b`)
const HEREDOC = /<<-?\s*['"]?(\w+)['"]?\n([\s\S]*?)\n\s*\1\b/
const MESSAGE = /(?:^|\s)(?:-[a-zA-Z]*m|--message)(?:=|\s+)(?:"((?:[^"\\]|\\.)*)"|'([^']*)'|(\S+))/

/** The `git commit` in a Bash command; null when the command makes no commit. */
export const parseCommitCommand = (command: string): CommitCommand | null => {
  const match = GIT_COMMIT.exec(command)
  if (match === null) return null
  const rest = command.slice(match.index + match[0].length)
  const heredoc = HEREDOC.exec(rest)
  const quoted = MESSAGE.exec(rest)
  const raw = heredoc?.[2] ?? quoted?.[1]?.replace(/\\(.)/g, '$1') ?? quoted?.[2] ?? quoted?.[3] ?? null
  const message = raw === null ? null : (raw.split('\n').find(line => line.trim() !== '')?.trim() ?? null)
  const flags = rest.replace(HEREDOC, '').replace(/"(?:[^"\\]|\\.)*"/g, '""').replace(/'[^']*'/g, "''")
  const takesChanges = GIT_ADD.test(command.slice(0, match.index)) || /(^|\s)(-[a-zA-Z]*a[a-zA-Z]*|--all)(?=\s|$)/.test(flags)
  return { message: message !== null && message.startsWith('$(') ? null : message, takesChanges }
}


/**
 * The commit guard (strict mode): denies a message not in the format, and a
 * commit of files outside measure/ while no task has `[~]`. `staged` holds the
 * paths (relative to the repository root) the commit takes.
 */
export const commitDecision = (context: GuardContext, commit: CommitCommand, staged: readonly string[]): CommitCheck => {
  const none = { decision: null, note: null }
  const { snapshot } = context
  if (context.mode !== 'strict' || context.guardsOff !== null) return none
  if (snapshot === null || !snapshot.hasMeasure || snapshot.parseError !== null) return none
  if (commit.message !== null && !COMMIT_FORMAT.test(commit.message)) {
    return {
      decision: {
        deny: `measure-guard (strict): the commit message "${commit.message}" is not in the format <type>(<scope>): <description>, for example "feat(parser): Read both entry formats". Use the Commit Guidelines in measure/workflow.md. ${BYPASS}`,
      },
      note: null,
    }
  }
  const outside = staged.filter(path => path !== 'measure' && !path.startsWith('measure/') && !isAllowed(snapshot, path))
  const task = snapshot.active === null ? null : currentTask(snapshot.active.plan)
  if (outside.length > 0 && task === null) {
    const listed = outside.slice(0, 5).join(', ') + (outside.length > 5 ? `, and ${outside.length - 5} more` : '')
    return {
      decision: {
        deny: `measure-guard (strict): no task is in progress, so this commit belongs to no task. It has files outside measure/: ${listed}. Mark the task [~] in plan.md first. ${BYPASS}`,
      },
      note: null,
    }
  }
  const note =
    commit.message === null
      ? 'measure-guard: could not read the commit message (-F, a variable, or the editor). Make sure that it has the format <type>(<scope>): <description>.'
      : null
  return { decision: null, note }
}


/** The reminder after a commit for a `[~]` task: the git note and the SHA in plan.md. */
export const commitReminder = (sha: string | null): string => {
  const short = sha === null ? null : sha.slice(0, 7)
  return `measure-guard: the commit ${short ?? '(see git log -1)'} is done. Next steps of the Task Workflow: add the git note (git notes add -m "<task summary>" ${short ?? 'HEAD'}), and record ${short ?? 'the 7-character SHA'} on the task line in plan.md.`
}


// ---- The bounded shell-write grammar (shared) ------------------------------------
// The write targets a shell call can name without a full parser, shared by the three
// adapters so the mod and the OpenCode adapter can path-check shell writes too.

const STREAM_DEVICES = new Set(['/dev/null', '/dev/stdout', '/dev/stderr'])
const REDIRECT = /(?:^|[\s;|&()])(?:\d?(?:>>?|>\|))\s*([^\s;|&<>()]+)/g
const TEE = /(?:^|[\s;|&()])tee\b([^;|&\n]*)/g
const SED = /(?:^|[\s;|&()])sed\b([^;|&\n]*)/g
const COPY = /(?:^|[\s;|&()])(?:cp|mv|install|ln)\b([^;|&\n]*)/g

const clean = (token: string): string => token.replace(/^['"]|['"]$/g, '')

const isStreamDevice = (path: string): boolean => STREAM_DEVICES.has(path) || path.startsWith('/dev/fd/')

/**
 * The delimiter of a heredoc marker that starts outside quotes, or null. Quotes
 * are skipped so `printf "x << y"` is not a heredoc; the delimiter itself may be
 * quoted (`<<'EOF'`, `<<"EOF"`).
 */
const heredocDelimiter = (line: string) => {
  let quote = null
  for (let i = 0; i < line.length; i += 1) {
    const char = line[i]
    if (quote !== null) {
      if (char === quote && !(quote === '"' && line[i - 1] === '\\')) quote = null
      continue
    }
    if (char === "'" || char === '"') {
      quote = char
      continue
    }
    if (char !== '<' || line[i + 1] !== '<' || line[i + 2] === '<') continue
    const match = /^<<(-?)(?!<)\s*(['"]?)([A-Za-z0-9_]+)\2/.exec(line.slice(i))
    if (match !== null) return { stripTabs: match[1] === '-', delimiter: match[3] }
  }
  return null
}

/**
 * The command as the shell sees its structure: heredoc bodies, comments, and
 * `>` characters inside quoted spans are blanked, so prose that quotes a
 * redirect is not mistaken for a write. Quoted text that is not a `>` is kept,
 * so a quoted redirection target still parses. Bounded: one heredoc marker per
 * line is recognized, and the scan is line/quote based, not a shell parser.
 */
const redirectView = (command: string): string => {
  const lines = command.split('\n')
  for (let i = 0; i < lines.length; i += 1) {
    const marker = heredocDelimiter(lines[i]!)
    if (marker === null) continue
    const stripTabs = marker.stripTabs
    const delimiter = marker.delimiter
    for (let j = i + 1; j < lines.length; j += 1) {
      const candidate = stripTabs ? lines[j]!.replace(/^\t+/, '') : lines[j]
      if (candidate === delimiter) {
        i = j
        break
      }
      lines[j] = ''
    }
  }
  const text = lines.join('\n')
  let view = ''
  let quote = null
  for (let i = 0; i < text.length; i += 1) {
    const char = text[i]!
    if (quote !== null) {
      if (char === quote && !(quote === '"' && text[i - 1] === '\\')) {
        quote = null
        view += char
      } else {
        view += char === '>' ? ' ' : char
      }
      continue
    }
    if (char === '#' && (i === 0 || /[\s;|&(]/.test(text[i - 1]!))) {
      while (i < text.length && text[i] !== '\n') i += 1
      view += '\n'
      continue
    }
    if (char === "'" || char === '"') {
      quote = char
      view += char
      continue
    }
    view += char
  }
  return view
}

/** A quoted-string placeholder used while the sed arguments are tokenized. */
const QUOTED = '\u0000'

/** The redirection targets of a command. */
const redirectTargets = (command: string): string[] => {
  const out = []
  for (const match of redirectView(command).matchAll(REDIRECT)) {
    const target = clean(match[1] ?? '')
    if (target === '' || target === '-' || target.startsWith('&') || isStreamDevice(target)) continue
    out.push(target)
  }
  return out
}

/** The file arguments of one `tee` segment. */
const teeArguments = (segment: string): string[] => {
  const out = []
  for (const raw of segment.trim().split(/\s+/)) {
    const token = clean(raw)
    if (token === '' || token === '-' || token.startsWith('-')) continue
    out.push(token)
  }
  return out
}

/**
 * The file arguments of one in-place `sed` segment. The arguments are tokenized
 * with quoted strings mapped to a placeholder: `-e`/`--expression` consumes its
 * script, the first remaining non-placeholder argument is the sed script, and
 * every later non-option argument is a file. This positional rule keeps an
 * absolute path from being mistaken for a `/pattern/` script.
 */
const sedArguments = (segment: string): string[] => {
  const out: string[] = []
  if (!/(?:^|\s)(?:-i|--in-place)(?:\s|$|[.-])/.test(` ${segment}`) && !/\s-i\S/.test(segment)) return out
  const tokens = segment.replace(/'[^']*'|"[^"]*"/g, ` ${QUOTED} `).trim().split(/\s+/).filter(Boolean)
  let scriptSeen = false
  for (let i = 0; i < tokens.length; i += 1) {
    const token = tokens[i]!
    if (token === QUOTED) {
      scriptSeen = true
      continue
    }
    if (token.startsWith('-')) {
      if (token === '-e' || token === '--expression') {
        i += 1
        scriptSeen = true
      }
      continue
    }
    if (!scriptSeen) {
      scriptSeen = true
      continue
    }
    out.push(clean(token))
  }
  return out
}

/** The destination argument of one `cp`, `mv`, or `install` segment (the last non-option word). */
const copyArguments = (segment: string): string[] => {
  // `-t DIR` / `--target-directory` name the destination as an option argument;
  // that form is left to the end-of-turn backstop instead of guessing the token.
  if (/(?:^|\s)(?:-t|--target-directory)(?:\s|=|$)/.test(segment)) return []
  const words = segment.trim().split(/\s+/).filter((word: string) => word !== '' && !word.startsWith('-'))
  const last = words[words.length - 1]
  return last === undefined ? [] : [clean(last)]
}

/** The targets that one reader finds in the segments of its command word. */
const targetsOf = (command: string, rule: RegExp, read: (segment: string) => string[]): string[] =>
  [...command.matchAll(rule)].flatMap(match => read(match[1] ?? ''))

/** The write targets of a bash command, in command order, without duplicates. */
export function shellWritePaths(command: string): string[] {
  if (typeof command !== 'string' || command === '') return []
  const paths = [
    ...redirectTargets(command),
    ...targetsOf(command, TEE, teeArguments),
    ...targetsOf(command, SED, sedArguments),
    ...targetsOf(command, COPY, copyArguments),
  ]
  const seen: string[] = []
  for (const path of paths) {
    if (!seen.includes(path)) seen.push(path)
  }
  return seen
}


// ---- The shell-write proof (rules R1 to R4) -----------------------------------
// `shellWritePaths` reads the raw command, so it refuses some safe commands. The
// proof below runs only after such a refusal, so it adds no refusal. It removes
// one only when it can read the whole command and each write it finds passes. In
// each case of doubt it gives no proof, and the refusal stays.

/** One piece of a shell word, by the quoting that the shell sees. */
type ShellPart = { quote: 'bare' | 'single' | 'double' | 'escaped'; text: string }

/** One word: its text as written, its text without quotes, and where it starts. */
type ShellWord = { raw: string; value: string; parts: ShellPart[]; start: number }

/** One simple command: its words, its redirection targets that write, and the operator that ends it. */
type ShellCommand = { words: ShellWord[]; writes: ShellWord[]; redirected: boolean; end: string }

/** The command as the proof reads it. `inert` marks each character that the shell does not run. */
type ShellText = { commands: ShellCommand[]; inert: boolean[]; subshell: boolean; background: boolean }

/** A shell operator at the start of a text. */
const OPERATOR = /^(?:&&|&>>|&>|\|\||\|&|;;|<<<|<<-|<<|<&|<>|>>|>&|>\||[;&|()<>\n])/

/**
 * The structure of a command; null when the reader cannot be sure of it. It gives
 * null for a command substitution that the shell runs, a process substitution,
 * arithmetic, `$'…'`, a complex `${…}`, and text with no end.
 */
const readShell = (command: string): ShellText | null => {
  // `a[x<<y ]=1` is an array subscript, and `'a[$(cmd)]'` can run in arithmetic.
  if (/[\r\0]/.test(command) || /[^ \t]\\\n/.test(command) || /\[[^\]\n]*(?:\$\(|`|<<)/.test(command)) return null
  const inert: boolean[] = new Array(command.length).fill(false)
  const commands: ShellCommand[] = []
  const heredocs: { delimiter: string; stripTabs: boolean; quoted: boolean }[] = []
  let current: ShellCommand = { words: [], writes: [], redirected: false, end: '' }
  let word: ShellWord | null = null
  let redirect: string | null = null
  let subshell = false
  let background = false
  let i = 0

  const open = (): ShellWord => (word ??= { raw: '', value: '', parts: [], start: i })
  /** Adds text to the open word. `fresh` starts a new part, so that two quoted spans never join into one name. */
  const add = (quote: ShellPart['quote'], text: string, fresh = false): void => {
    const target = open()
    const last = target.parts[target.parts.length - 1]
    if (!fresh && last !== undefined && last.quote === quote) last.text += text
    else target.parts.push({ quote, text })
    target.value += text
  }
  /** Ends the open word; false when it is not a heredoc delimiter the reader knows. */
  const close = (): boolean => {
    if (word === null) return true
    const done = word
    word = null
    done.raw = command.slice(done.start, i)
    if (redirect === null) {
      current.words.push(done)
      return true
    }
    if (redirect === '<<' || redirect === '<<-') {
      if (!/^(?:'[\w.-]+'|"[\w.-]+"|\\?[\w.-]+)$/.test(done.raw)) return false
      heredocs.push({ delimiter: done.value, stripTabs: redirect === '<<-', quoted: done.raw !== done.value })
    } else if (['>', '>>', '>|', '&>', '&>>', '<>'].includes(redirect) || (redirect === '>&' && !/^(?:\d+|-)$/.test(done.value))) {
      current.writes.push(done)
    }
    redirect = null
    return true
  }
  const end = (operator: string): void => {
    if (current.words.length === 0 && !current.redirected) return
    current.end = operator
    commands.push(current)
    current = { words: [], writes: [], redirected: false, end: '' }
  }
  /** Reads the heredoc bodies that start at `i`; false when a body runs a command or has no end. */
  const bodies = (): boolean => {
    for (const { delimiter, stripTabs, quoted } of heredocs.splice(0)) {
      let found = false
      while (!found && i < command.length) {
        const newline = command.indexOf('\n', i)
        const stop = newline === -1 ? command.length : newline
        const line = command.slice(i, stop)
        found = (stripTabs ? line.replace(/^\t+/, '') : line) === delimiter
        if (!found && !quoted && (/\$\(|`/.test(line) || /(?:^|[^\\])(?:\\\\)*\\$/.test(line))) return false
        inert.fill(true, i, stop)
        i = stop + 1
      }
      if (!found) return false
    }
    return true
  }

  while (i < command.length) {
    const char = command[i]!
    if (char === '\\') {
      const next = command[i + 1]
      if (next === undefined) return null
      if (next !== '\n') add('escaped', next)
      i += 2
    } else if (char === ' ' || char === '\t') {
      if (!close()) return null
      i += 1
    } else if (char === '#' && word === null) {
      const newline = command.indexOf('\n', i)
      const stop = newline === -1 ? command.length : newline
      inert.fill(true, i, stop)
      i = stop
    } else if (char === "'") {
      const stop = command.indexOf("'", i + 1)
      if (stop === -1) return null
      add('single', command.slice(i + 1, stop), true)
      inert.fill(true, i + 1, stop)
      i = stop + 1
    } else if (char === '"') {
      add('double', '', true)
      let j = i + 1
      for (; j < command.length && command[j] !== '"'; j += 1) {
        const inner = command[j]!
        if (inner === '`') return null
        if (inner === '$' && command[j + 1] === '(') return null
        if (inner === '$' && command[j + 1] === '{' && !/^\$\{[A-Za-z_]\w*\}/.test(command.slice(j))) return null
        if (inner === '\\' && '$`"\\\n'.includes(command[j + 1] ?? ' ')) {
          j += 1
          if (command[j] !== '\n') add('escaped', command[j]!)
        } else add('double', inner)
      }
      if (j >= command.length) return null
      inert.fill(true, i + 1, j)
      i = j + 1
    } else if (char === '`') {
      return null
    } else if (char === '$') {
      if (/^\$[(['"]/.test(command.slice(i))) return null
      const braced = /^\$\{[A-Za-z_]\w*\}/.exec(command.slice(i))
      if (command[i + 1] === '{' && braced === null) return null
      open()
      add('bare', braced?.[0] ?? char)
      i += braced?.[0].length ?? 1
    } else {
      const operator = OPERATOR.exec(command.slice(i, i + 3))?.[0]
      if (operator === undefined) {
        open()
        add('bare', char)
        i += 1
        continue
      }
      // A number right before a redirection is its file descriptor, not a word.
      if (/^[<>]/.test(operator) && word !== null && /^\d+$/.test(command.slice((word as ShellWord).start, i))) word = null
      if (!close() || redirect !== null) return null
      if (/[<>]/.test(operator)) {
        if (command[i + operator.length] === '(') return null
        redirect = operator
        current.redirected = true
        i += operator.length
        continue
      }
      if (operator === '(') {
        if (command[i + 1] === '(') return null
        subshell = true
      }
      if (operator === '&') background = true
      i += operator.length
      end(operator)
      if (operator === '\n' && !bodies()) return null
    }
  }
  if (!close() || redirect !== null || heredocs.length > 0) return null
  end('')
  return { commands, inert, subshell, background }
}

/** The programs that run text they are given; with one of these words, no rule applies. */
const TEXT_RUNNERS: ReadonlySet<string> = new Set([
  'sh', 'bash', 'zsh', 'dash', 'ksh', 'ash', 'rbash', 'fish', 'tcsh', 'csh', 'busybox', 'su',
  'eval', 'source', 'ssh', 'trap', 'alias', 'mapfile', 'readarray', 'compgen',
])

/** The words that may stand before the program of a command. */
const BEFORE_HEAD: ReadonlySet<string> = new Set(['if', 'then', 'elif', 'else', 'while', 'until', 'do', '!', '{', '}', 'time', 'coproc'])

/** The programs that start another program that their arguments name. */
const WRAPPERS: ReadonlySet<string> = new Set([
  'command', 'builtin', 'exec', 'env', 'nohup', 'nice', 'timeout', 'sudo', 'xargs', 'stdbuf', 'setsid', 'ionice', 'flock',
  'find', 'doas', 'runuser', 'taskset', 'chrt', 'unshare', 'strace', 'ltrace', 'watch', 'parallel',
])

/** The programs whose arguments `shellWritePaths` reads as write targets. */
const WRITERS: ReadonlySet<string> = new Set(['cp', 'mv', 'install', 'ln', 'tee', 'sed'])

/** Variables that the shell sets or reads itself, so an assignment does not prove their value. */
const SPECIAL_NAME = /^(?:_|PWD|OLDPWD|IFS|SHELLOPTS|RANDOM|SRANDOM|SECONDS|LINENO|UID|EUID|PPID|GROUPS|REPLY|MAPFILE|OPTARG|OPTIND|DIRSTACK|FUNCNAME|(?:BASH|EPOCH|COMP|HIST)\w*)$/

/** The index of the program word of a command. */
const headOf = (words: readonly ShellWord[]): number => {
  let i = 0
  while (i < words.length && (BEFORE_HEAD.has(words[i]!.raw) || /^[A-Za-z_]\w*\+?=/.test(words[i]!.raw))) i += 1
  return i
}

/** True when the shell expands something in the word: a variable or a pattern. */
const isDynamic = (word: ShellWord): boolean =>
  word.parts.some(part => (part.quote === 'bare' && /[$*?[{]/.test(part.text)) || (part.quote === 'double' && part.text.includes('$')))

/** True when a command can run text of this command, or a program that the reader cannot name. */
const runsText = (commands: readonly ShellCommand[]): boolean =>
  commands.some(({ words }) => {
    // The shell runs the value of these variables as commands.
    if (words.some(word => /^(?:PS[0-4]|PROMPT_COMMAND|ENV|BASH_\w+)(?:\[|\+?=)/.test(word.value))) return true
    const named = words.some(word =>
      [word.value, word.value.slice(word.value.indexOf('=') + 1)].some(
        value => TEXT_RUNNERS.has(value.slice(value.lastIndexOf('/') + 1)) || /^\$\{?(?:SHELL|BASH|0)\}?$/.test(value),
      ),
    )
    const head = words[headOf(words)]
    if (named || head === undefined) return named
    if (head.value === '.' || (['command', 'builtin'].includes(head.value) && words.some(word => word.value === '.'))) return true
    if (!['[', '[[', '{', '}'].includes(head.raw) && isDynamic(head)) return true
    return WRAPPERS.has(head.value) && words.some(word => word !== head && word.raw.startsWith('$'))
  })

type Expansion = { path: string; ruled: boolean; pattern: boolean }

/**
 * The value of a word as the shell expands it: `ruled` when R2 or R3 gave a part
 * of it, `pattern` when the shell can still expand a pattern. Null when the word
 * holds a `$` or a `~` that no rule proves.
 */
const expandWord = (word: ShellWord, vars: ReadonlyMap<string, string>, home: string | null): Expansion | null => {
  let path = ''
  let ruled = false
  let pattern = false
  for (const [index, part] of word.parts.entries()) {
    if (part.quote === 'single' || part.quote === 'escaped') {
      if (/[$~]/.test(part.text)) return null
      path += part.text
      continue
    }
    let text = part.text
    if (part.quote === 'bare') {
      if (/[*?[{]/.test(text.replace(/\$\{[A-Za-z_]\w*\}/g, ''))) pattern = true
      if (index === 0 && text.startsWith('~')) {
        if (!text.startsWith('~/') || home === null) return null
        ruled = true
        path += home
        text = text.slice(1)
      }
    }
    let unknown = false
    path += text.replace(/\$(?:\{([A-Za-z_]\w*)\}|([A-Za-z_]\w*))?/g, (_, braced?: string, plain?: string) => {
      const name = braced ?? plain
      const value = name === undefined ? undefined : (vars.get(name) ?? (name === 'HOME' ? (home ?? undefined) : undefined))
      if (value === undefined) unknown = true
      else ruled = true
      return value ?? ''
    })
    if (unknown) return null
  }
  return { path, ruled, pattern }
}

/** True when a path has a `..` segment, which the kernel can read differently from the guard. */
const climbs = (path: string): boolean => path.split('/').includes('..')

/** The variables that R3 proves, from the statements at the start of the command, and the folder of R4. */
const prologueOf = (command: string, text: ShellText, home: string | null) => {
  const vars = new Map<string, string>()
  const assigned = new Set<string>()
  let folder: string | null = null
  for (const { words, redirected, end } of text.commands) {
    if (redirected || !['&&', ';', '\n', ''].includes(end)) break
    const [first, second, third] = words
    const name = first === undefined ? null : /^([A-Za-z_]\w*)=/.exec(first.raw)?.[1]
    if (first !== undefined && second === undefined && name !== null && name !== undefined) {
      const value = first.value.slice(name.length + 1)
      const literal = first.parts.every(part => part.quote !== 'escaped') && /^\/[^\s$`*?[\]{}\\~]*$/.test(value)
      // A special name can be read-only. The assignment then fails, and a `cd` after `&&` does not run.
      if (SPECIAL_NAME.test(name)) break
      // Each later word `NAME` must only read it, also where quotes split the word.
      const after = first.start + first.raw.length
      const later = [command.slice(after), ...text.commands.flatMap(item => item.words).filter(word => word.start >= after).map(word => word.value)]
      const reads = new RegExp(String.raw`\$${name}\b|\$\{${name}\}`, 'g')
      const alone = new RegExp(String.raw`\b${name}\b`)
      if (assigned.has(name)) vars.delete(name)
      else if (literal && !later.some(part => alone.test(part.replace(reads, ' ')))) vars.set(name, value)
      assigned.add(name)
      continue
    }
    if (folder !== null || first?.raw !== 'cd' || second === undefined || third !== undefined || end !== '&&') break
    const target = expandWord(second, new Map(), home)
    if (target === null || target.pattern || !target.path.startsWith('/') || climbs(target.path)) break
    folder = target.path
  }
  return { vars: /\bIFS\b/.test(command) ? new Map<string, string>() : vars, folder }
}

/** The operands of `cp`, `mv`, `install`, `ln`, `tee`, or an in-place `sed` that it writes; null when an option names the folder. */
const writtenOperands = (program: string, args: readonly ShellWord[]): ShellWord[] | null => {
  const options = args.map(word => word.value).filter(value => value.length > 1 && value.startsWith('-'))
  const operands = args.filter(word => !(word.value.length > 1 && word.value.startsWith('-')))
  if (program === 'tee') return operands.filter(word => word.value !== '-')
  if (program === 'sed') {
    if (!options.some(option => /^(?:--in-place|-[A-Za-z]*i)/.test(option))) return []
    const files: ShellWord[] = []
    let scriptSeen = options.some(option => /^--(?:expression|file)=/.test(option))
    for (let i = 0; i < args.length; i += 1) {
      const value = args[i]!.value
      if (/^(?:--expression|--file|-[A-Za-z]*[ef])$/.test(value)) {
        i += 1
        scriptSeen = true
      } else if (!value.startsWith('-')) {
        if (scriptSeen) files.push(args[i]!)
        scriptSeen = true
      }
    }
    return files
  }
  if (options.some(option => /^(?:-[A-Za-z]*t|--t)/.test(option))) return null
  // `mv` also removes its sources, and `install -d` makes each operand.
  const all = program === 'mv' || (program === 'install' && options.some(option => /^(?:-[A-Za-z]*d|--directory)/.test(option)))
  return all ? operands : operands.slice(-1)
}

/** One write of a command: `proven` when a rule gave the path, else it is the text that `shellWritePaths` reads. */
export type ShellWrite = { path: string; proven: boolean }

/** What the rules prove of a command: the folder its `cd` must enter, and each write. */
export type ShellProof = { folder: string | null; writes: ShellWrite[] }

/** The proof of a refused command; null when the rules prove nothing, so the refusal stays. */
export const shellProof = (command: string, home: string | null): ShellProof | null => {
  const text = readShell(command)
  if (text === null || runsText(text.commands)) return null
  const words = text.commands.flatMap(item => item.words)
  const otherHome = [command, ...words.map(word => word.value)].some(part => /\bHOME\b/.test(part.replace(/\$HOME\b|\$\{HOME\}/g, ' ')))
  const knownHome = !otherHome && home !== null && home.startsWith('/') ? home : null
  const prologue = prologueOf(command, text, knownHome)
  // A link that this command makes is not there yet, so no proven path holds.
  const links = words.some(word => /(?:^|\/)(?:ln|link)$/.test(word.value)) || words.some(word => /^(?:-[A-Za-z]*s|--symbolic-link)/.test(word.value)) && words.some(word => /(?:^|\/)cp$/.test(word.value))
  const moves = words.filter(word => ['cd', 'pushd', 'popd'].includes(word.value)).length
  const chdir = words.some(word => /(?:^|\/)env$/.test(word.value)) && words.some(word => /^(?:-[A-Za-z]*C|--chdir)/.test(word.value))
  const folder = text.subshell || text.background || chdir || moves > 1 ? null : prologue.folder

  const writes: ShellWrite[] = []
  const seen: ShellWord[] = []
  /** Adds one write; false when its path cannot be proven. `inFolder` is false when the program may run elsewhere. */
  const addWrite = (word: ShellWord, inFolder: boolean): boolean => {
    seen.push(word)
    if (STREAM_DEVICES.has(word.value)) return true
    const asNow = { path: clean(word.raw), proven: false }
    const expanded = expandWord(word, prologue.vars, knownHome)
    if (expanded === null) {
      writes.push(asNow)
      return true
    }
    const { path, ruled, pattern } = expanded
    if (path.startsWith('/')) {
      if (ruled && (pattern || climbs(path))) return false
      writes.push(ruled ? { path, proven: true } : asNow)
    } else if (folder !== null) {
      if (!inFolder || pattern || climbs(path)) return false
      writes.push({ path: joinPath(folder, path), proven: true })
    } else {
      if (moves > 0 && climbs(path)) return false
      writes.push(asNow)
    }
    return true
  }

  for (const item of text.commands) {
    if (!item.writes.every(word => addWrite(word, true))) return null
    const head = headOf(item.words)
    for (const [index, word] of item.words.entries()) {
      const program = index === head ? word.value.slice(word.value.lastIndexOf('/') + 1) : word.value
      if (!WRITERS.has(program)) continue
      const operands = writtenOperands(program, item.words.slice(index + 1))
      if (operands === null || !operands.every(operand => addWrite(operand, index === head))) return null
    }
  }

  // R1: the old readers, at each command word that the shell runs. A target that no write above holds stays as now.
  const live = [...redirectTargets(command)]
  for (const [rule, read] of [['tee', teeArguments], ['sed', sedArguments], ['(?:cp|mv|install|ln)', copyArguments]] as const) {
    for (const match of command.matchAll(new RegExp(String.raw`(?<=^|[\s;|&()])${rule}\b`, 'g'))) {
      if (text.inert[match.index!]) continue
      const rest = command.slice(match.index! + match[0].length)
      live.push(...read(/^[^;|&\n]*/.exec(rest)![0]))
    }
  }
  for (const path of live) {
    if (!seen.some(word => clean(word.raw) === path)) writes.push({ path, proven: false })
  }
  return links && writes.some(write => write.proven) ? null : { folder, writes }
}

/** What an adapter knows about the machine that runs the command. */
export type ShellHost = {
  home: string | null
  /** True when a shell can `cd` into the folder. */
  enterable: (folder: string) => Promise<boolean>
  /** The path with each symbolic link resolved, also when its last parts do not exist; null when unknown. */
  physical: (path: string) => Promise<string | null>
}

/**
 * True when the rules prove that each write of a refused command passes.
 * `allows` is the adapter's own check of one target. A proven path must pass as
 * written and also with its symbolic links resolved.
 */
export const shellProven = async (
  command: string,
  root: string,
  host: ShellHost,
  allows: (target: string) => Promise<boolean>,
): Promise<boolean> => {
  const proof = shellProof(command, host.home)
  if (proof === null) return false
  if (proof.folder !== null && !(await host.enterable(proof.folder))) return false
  for (const { path, proven } of proof.writes) {
    if (!(await allows(path))) return false
    if (!proven) continue
    const real = await host.physical(joinPath(path))
    const realRoot = await host.physical(root)
    if (real === null || realRoot === null) return false
    const mapped = isInside(realRoot, real) ? joinPath(root, `./${real.slice(joinPath(realRoot).length)}`) : real
    if (!(await allows(mapped))) return false
  }
  return true
}


// ---- The heavy-run matcher (FR-1 to FR-7) ------------------------------------
// The matcher reads the words of a command segment. It finds a heavy command by
// its program and its flags, never by a substring, so `grep vite` passes.
// v1 guards direct commands only: wrapper words, a shell `-c` recursion, and a
// non-path heavy-run `-c` recursion are out of scope (spec.md, tech-debt).

/** The heavy classes of FR-3, in the order the matcher tries them. */
type HeavyClass = 'dev-server' | 'capture' | 'tsc-full' | 'test-suite' | 'render' | 'build-graph'

/** One heavy finding: the class and the part of the command that fired it. */
type HeavyFinding = { cls: HeavyClass; part: string }

/** The program names of the dev-server class. */
const DEV_SERVERS = new Set(['vite', 'http-server', 'serve'])

/** The program names of the capture class: the headless browsers. */
const BROWSERS = new Set(['google-chrome', 'chrome', 'chromium', 'chromium-browser'])

/** The capture flags of a headless browser. */
const CAPTURE_FLAGS = ['--screenshot', '--print-to-pdf', '--dump-dom']

/** The subcommand words that never count as a file operand. */
const SUBCOMMANDS = new Set(['run', 'test', 'start'])

/** A `NAME=value` word. */
const ASSIGNMENT = /^[A-Za-z_][A-Za-z0-9_]*=/

/** The value-taking options of tsc. */
const TSC_OPTIONS: ReadonlySet<string> = new Set([
  '-p', '--project', '--outDir', '--rootDir', '--target', '--module', '--lib', '--jsx',
  '--moduleResolution', '--types', '--typeRoots', '--declarationDir', '--tsBuildInfoFile',
])

/** The value-taking options of vitest and jest. */
const RUNNER_OPTIONS: ReadonlySet<string> = new Set([
  '--reporter', '--config', '-c', '--project', '--testNamePattern', '-t', '--timeout',
  '--bail', '--coverage-reporter', '--shard',
])

/** The value-taking options of `bun test`. */
const BUN_TEST_OPTIONS: ReadonlySet<string> = new Set([...RUNNER_OPTIONS, '--test-name-pattern'])

/** The value-taking options of pytest. */
const PYTEST_OPTIONS: ReadonlySet<string> = new Set([
  '-k', '-m', '--maxfail', '--tb', '-p', '--rootdir', '-c', '-n', '--junitxml', '--durations',
])

/** The tools with no value-taking option. */
const NO_OPTIONS: ReadonlySet<string> = new Set()

/** One test-suite command: the program, the words it needs, and its value-taking options. */
type TestSuite = { program: string; words: readonly string[]; options: ReadonlySet<string> }

/** The test-suite commands of FR-3. */
const TEST_SUITES: readonly TestSuite[] = [
  { program: 'bun', words: ['test'], options: BUN_TEST_OPTIONS },
  { program: 'bun', words: ['run', 'test'], options: BUN_TEST_OPTIONS },
  { program: 'npm', words: ['test'], options: NO_OPTIONS },
  { program: 'npm', words: ['run', 'test'], options: NO_OPTIONS },
  { program: 'yarn', words: ['test'], options: NO_OPTIONS },
  { program: 'yarn', words: ['run', 'test'], options: NO_OPTIONS },
  { program: 'pnpm', words: ['test'], options: NO_OPTIONS },
  { program: 'pnpm', words: ['run', 'test'], options: NO_OPTIONS },
  { program: 'vitest', words: [], options: RUNNER_OPTIONS },
  { program: 'jest', words: [], options: RUNNER_OPTIONS },
  { program: 'pytest', words: [], options: PYTEST_OPTIONS },
  { program: 'node', words: ['--test'], options: NO_OPTIONS },
]

/** The last part of a path: the name of the program. */
const baseName = (word: string): string => {
  const slash = word.lastIndexOf('/')
  return slash === -1 ? word : word.slice(slash + 1)
}

/**
 * The words of a segment: the whitespace-separated words, with the quotes
 * removed. A quoted span is one word, so `echo "a b"` has two words.
 */
const wordsOf = (segment: string): string[] => {
  const words: string[] = []
  let word = ''
  let has = false
  let quote = ''
  const push = (): void => {
    if (has) words.push(word)
    word = ''
    has = false
  }
  for (let i = 0; i < segment.length; i += 1) {
    const char = segment[i]!
    if (quote !== '') {
      if (char === '\\' && quote === '"' && (segment[i + 1] === '"' || segment[i + 1] === '\\')) {
        word += segment[i + 1]
        i += 1
        continue
      }
      if (char === quote) {
        quote = ''
        continue
      }
      word += char
      continue
    }
    if (char === "'" || char === '"') {
      quote = char
      has = true
      continue
    }
    if (/\s/.test(char)) {
      push()
      continue
    }
    word += char
    has = true
  }
  push()
  return words
}

/**
 * The parts of a command: the segments between `&&`, `||`, `;`, `|`, and
 * newlines outside quotes. A quoted separator stays inside its word.
 */
const segmentsOf = (command: string): string[] => {
  const segments: string[] = []
  let current = ''
  let quote = ''
  const push = (): void => {
    const segment = current.trim()
    if (segment !== '') segments.push(segment)
    current = ''
  }
  for (let i = 0; i < command.length; i += 1) {
    const char = command[i]!
    if (quote !== '') {
      if (char === '\\' && quote === '"' && (command[i + 1] === '"' || command[i + 1] === '\\')) {
        current += char + (command[i + 1] ?? '')
        i += 1
        continue
      }
      if (char === quote) quote = ''
      current += char
      continue
    }
    if (char === "'" || char === '"') {
      quote = char
      current += char
      continue
    }
    if (char === '&' && command[i + 1] === '&') {
      push()
      i += 1
      continue
    }
    if (char === ';' || char === '|' || char === '\n') {
      push()
      continue
    }
    current += char
  }
  push()
  return segments
}

/**
 * The command of a segment: its words after the leading `NAME=value`
 * assignments and after one runner prefix (`npx`, `bunx`, or the pair `bun x`).
 * The program is the first word.
 */
const stripCommand = (words: readonly string[]): string[] => {
  let i = 0
  while (i < words.length && ASSIGNMENT.test(words[i]!)) i += 1
  const runner = i < words.length ? baseName(words[i]!) : ''
  if (runner === 'npx' || runner === 'bunx') i += 1
  else if (runner === 'bun' && words[i + 1] === 'x') i += 2
  return words.slice(i)
}

/** True when the words hold the flag, with or without an attached value. */
const hasFlag = (words: readonly string[], flag: string): boolean =>
  words.some(word => word === flag || word.startsWith(`${flag}=`))

/** True when the words hold a capture flag of a headless browser. */
const hasCaptureFlag = (words: readonly string[]): boolean =>
  words.some(word => CAPTURE_FLAGS.some(flag => word === flag || word.startsWith(`${flag}=`)))

/** The first word after the program that is not an option. */
const firstSubcommand = (argv: readonly string[]): string | null => {
  for (let i = 1; i < argv.length; i += 1) {
    const word = argv[i]!
    if (word.startsWith('-')) continue
    return word
  }
  return null
}

/** The code of a `node -e` or `node --eval` argument; null when there is none. */
const nodeCode = (argv: readonly string[]): string | null => {
  for (let i = 1; i < argv.length; i += 1) {
    const word = argv[i]!
    if (word === '-e' || word === '--eval') return argv[i + 1] ?? ''
    if (word.startsWith('--eval=')) return word.slice('--eval='.length)
  }
  return null
}

/**
 * True when the command names a file: a word that is not an option, not the
 * value of an option, and not a subcommand word, and that looks like a path.
 */
const hasFileOperand = (argv: readonly string[], options: ReadonlySet<string>): boolean => {
  for (let i = 1; i < argv.length; i += 1) {
    const word = argv[i]!
    if (word.startsWith('-')) {
      if (options.has(word)) i += 1
      continue
    }
    if (SUBCOMMANDS.has(word)) continue
    if (word.includes('/') || word.includes('.') || word.includes('::')) return true
  }
  return false
}

/** The test-suite command of a program; null when the program is not one. */
const suiteOf = (argv: readonly string[]): TestSuite | null => {
  const program = baseName(argv[0]!)
  for (const suite of TEST_SUITES) {
    if (suite.program !== program) continue
    const words = argv.slice(1, 1 + suite.words.length)
    if (suite.words.every((word, index) => words[index] === word)) return suite
  }
  return null
}

/**
 * The heavy class of a command: the first rule of FR-3 that fires, in the
 * fixed order dev-server, capture, tsc-full, test-suite, render, build-graph.
 * Null when no rule fires.
 */
const heavyClass = (argv: readonly string[]): HeavyClass | null => {
  const program = baseName(argv[0]!)
  const rest = argv.slice(1)
  const sub = firstSubcommand(argv)
  if (DEV_SERVERS.has(program)) return 'dev-server'
  if (program === 'next' && (sub === 'dev' || sub === 'start')) return 'dev-server'
  if (program === 'node' && (nodeCode(argv) ?? '').includes('listen(')) return 'dev-server'
  if (program === 'playwright') return 'capture'
  if (BROWSERS.has(program) && hasFlag(rest, '--headless') && hasCaptureFlag(rest)) return 'capture'
  if (program === 'tsc') {
    if (rest.includes('-b') || rest.includes('--build')) return 'tsc-full'
    if (rest.includes('--noEmit') && !hasFileOperand(argv, TSC_OPTIONS)) return 'tsc-full'
  }
  const suite = suiteOf(argv)
  if (suite !== null && !hasFileOperand(argv, suite.options)) return 'test-suite'
  if (program === 'ffmpeg') return 'render'
  if (program === 'remotion' && (sub === 'render' || sub === 'still')) return 'render'
  if (program === 'build-graph') return 'build-graph'
  return null
}

/**
 * True when the program is the heavy-run script of the path form: a path whose
 * last three parts are `scripts/jobs/heavy-run.sh`.
 */
const isHeavyRunPath = (word: string): boolean => {
  const parts = word.split('/')
  if (parts.length < 3) return false
  const last = parts.slice(-3)
  return last[0] === 'scripts' && last[1] === 'jobs' && last[2] === 'heavy-run.sh'
}

/**
 * The finding of one segment: its class and the part that fired it. Null when
 * the segment is not heavy. The heavy-run form passes as a whole, so its `-c`
 * argument is not checked.
 */
const findingOf = (segment: string): HeavyFinding | null => {
  const argv = stripCommand(wordsOf(segment))
  if (argv.length === 0) return null
  if (isHeavyRunPath(argv[0]!)) return null
  const cls = heavyClass(argv)
  return cls === null ? null : { cls, part: segment }
}

/** The finding of a command: the first heavy part, with its class. */
const heavyFinding = (command: string): HeavyFinding | null => {
  for (const segment of segmentsOf(command)) {
    const finding = findingOf(segment)
    if (finding !== null) return finding
  }
  return null
}

/** The deny text of FR-4. */
const heavyDeny = (cls: HeavyClass, part: string): string =>
  `measure-guard: heavy ${cls} runs only through heavy-run: HEAVY_PRIORITY=p1 HEAVY_MIN_AVAIL_MB=1500 /home/daniebo/Desktop/advantage-pr/scripts/jobs/heavy-run.sh -c '${part}'. ${BYPASS}`

/**
 * The heavy-run decision (FR-1 to FR-7): null to allow the command, or
 * `{ deny }` with the FR-4 text. An agent with `orchestrator` in its name is
 * exempt (FR-2). Every other agent, including an unknown one, is guarded.
 */
export const heavyRunDecision = (agent: string | null, command: string): Decision => {
  if (typeof agent === 'string' && agent.toLowerCase().includes('orchestrator')) return null
  if (typeof command !== 'string' || command === '') return null
  const finding = heavyFinding(command)
  if (finding === null) return null
  return { deny: heavyDeny(finding.cls, finding.part.replace(/\n/g, ' ')) }
}

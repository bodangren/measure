// Story S2: the strict commit guard and the post-commit reminder. The shared
// core decides the message format and the no-task rule; this adapter reads the
// staged files through its git seam and appends the reminder from the finished
// commit's result (the SHA exists only there).
import test from 'node:test'
import assert from 'node:assert/strict'

import { ALLOW, PLAN, TRACK_ID, TRACKS } from './fixtures.js'
import { parseAllowList, parsePlan, parseTracks } from '../src/core/parse.ts'
import { Agents, Turns } from '../src/state.js'
import { addedPaths, commitCheck, commitShaOf, parseCommitCommand, stagedFiles } from '../src/commit.js'
import { prepareDecision } from '../src/guard.js'
import { postCommitListener, preExecuteListener } from '../src/hooks.js'
import { commitReminder } from '../src/core/guards.ts'

const tracks = parseTracks(TRACKS)
const AGENT = { id: 'agent-1', session: { id: 'agent-1' } }

/** The plan with no task in progress. */
const NO_TASK_PLAN = `# Implementation Plan: DSH measure guard

## Phase 2: Adapter

- [ ] Task: Guard the writes
- [ ] Task: Ship the docs
`

const snapshotOf = (planText = PLAN) => ({
  root: '/repo',
  hasMeasure: true,
  isRepo: true,
  tracksPath: '/repo/measure/tracks.md',
  tracks,
  active: {
    entry: tracks[0],
    planPath: `/repo/measure/tracks/${TRACK_ID}/plan.md`,
    plan: parsePlan(planText),
  },
  inProgressCount: 1,
  parseError: null,
  allow: parseAllowList(ALLOW),
})

/** An io whose git seam answers the staged list and the status lines. */
const ioOf = ({ staged = [], status = [] } = {}) => ({
  async resolve(path, options = {}) {
    return path.startsWith('/') ? path : `${options.cwd ?? '/repo'}/${path}`
  },
  async exists() {
    return false
  },
  async readText() {
    return ''
  },
  async gitLines(args) {
    if (args[0] === 'diff') return staged
    if (args[0] === 'status') return status
    return []
  },
})

const depsOf = ({ mode = 'strict', plan = PLAN, io = ioOf(), guardsOff = null } = {}) => {
  const snapshot = snapshotOf(plan)
  const state = { agents: new Agents(), turns: new Turns(), bypass: { async get() { return guardsOff } } }
  return {
    mode,
    state,
    io,
    snapshots: {
      async get() {
        return snapshot
      },
      invalidate() {},
    },
    async rootOf() {
      return '/repo'
    },
    dirOf() {
      return '/repo'
    },
    async refreshSnapshot() {
      return snapshot
    },
  }
}

/** The guard context the commit seam reads. */
const contextOf = (deps, plan = PLAN) => ({
  snapshot: snapshotOf(plan),
  mode: deps.mode,
  setupChoice: null,
  guardsOff: null,
})

const shellMutation = command => ({ kind: 'shell', command })

const execOf = (command, token = 't1') => ({ name: 'bash', agent: AGENT, arguments: { command }, token })

// ---- the seam --------------------------------------------------------------

test('commitShaOf reads the short SHA of a commit line', () => {
  assert.equal(commitShaOf('[main 1baeb84] feat(dsh): Enforce Red'), '1baeb84')
  assert.equal(commitShaOf('some output\n[feat/x abcdef0] message'), 'abcdef0')
  assert.equal(commitShaOf('no commit here'), null)
})

test('stagedFiles asks git for NUL-separated names', async () => {
  const calls = []
  const io = ioOf({ staged: ['src/ข้อมูล.js', 'src/line\nbreak.js'] })
  io.gitLines = async (args) => {
    calls.push(args)
    if (args[0] === 'diff') return ['src/ข้อมูล.js', 'src/line\nbreak.js']
    if (args[0] === 'status') return [' M src/ข้อมูล.js', ' M src/line\nbreak.js']
    return []
  }
  const deps = depsOf({ io })
  assert.deepEqual(await stagedFiles(deps, '/repo', true), ['src/ข้อมูล.js', 'src/line\nbreak.js'])
  assert.ok(calls.some(args => args[0] === 'diff' && args.includes('-z')), JSON.stringify(calls))
  assert.ok(calls.some(args => args[0] === 'status' && args.includes('-z')), JSON.stringify(calls))
})

test('stagedFiles adds the tracked changes for -a, and added paths exactly', async () => {
  const deps = depsOf({ io: ioOf({ staged: ['src/app.js'], status: [' M measure/tracks.md', '?? notes.md'] }) })
  assert.deepEqual(await stagedFiles(deps, '/repo', false), ['src/app.js', ...[]])
  assert.deepEqual(await stagedFiles(deps, '/repo', true), ['src/app.js', 'measure/tracks.md'])
  assert.deepEqual(await stagedFiles(deps, '/repo', false, { all: false, paths: ['notes.md'] }), ['src/app.js', 'notes.md'])
  assert.deepEqual(await stagedFiles(deps, '/repo', false, { all: true, paths: [] }), ['src/app.js', 'measure/tracks.md', 'notes.md'])
})

test('parseCommitCommand recognizes the documented git global options', () => {
  for (const command of [
    'git commit -m "feat(app): Add"',
    'git -C /tmp commit -m "feat(app): Add"',
    'git -C/tmp commit -m "feat(app): Add"',
    'git -c user.name=x commit -m "feat(app): Add"',
    'git --no-pager commit -m "feat(app): Add"',
    'git -p commit -m "feat(app): Add"',
    'git --bare commit -m "feat(app): Add"',
    'git --literal-pathspecs commit -m "feat(app): Add"',
    'git --git-dir /tmp/.git commit -m "feat(app): Add"',
    'git --git-dir=/tmp/.git commit -m "feat(app): Add"',
  ]) {
    assert.deepEqual(parseCommitCommand(command), { message: 'feat(app): Add', takesChanges: false }, command)
  }
})

test('a non-commit git command stays unrecognized with a global option', () => {
  assert.equal(parseCommitCommand('git log --oneline'), null)
  assert.equal(parseCommitCommand('git --no-pager log --oneline'), null)
  assert.equal(parseCommitCommand('git --no-pager status'), null)
})

test('the strict no-task deny fires through a git global option', async () => {
  const io = ioOf({ staged: ['src/app.js'], status: [' M src/app.js'] })
  const deps = depsOf({ io, plan: NO_TASK_PLAN })
  const check = await commitCheck(deps, contextOf(deps, NO_TASK_PLAN), 'git --no-pager commit -m "feat(app): Add"')
  assert.match(check.decision?.deny ?? '', /belongs to no task/)
  assert.match(check.decision?.deny ?? '', /src\/app\.js/)
})

test('commitTakesAll reads -a through a global option', async () => {
  const io = ioOf({ staged: [], status: [' M src/app.js'] })
  const deps = depsOf({ io, plan: NO_TASK_PLAN })
  const check = await commitCheck(deps, contextOf(deps, NO_TASK_PLAN), 'git --no-pager commit -a -m "feat(app): Add"')
  assert.match(check.decision?.deny ?? '', /src\/app\.js/)
})

// ---- the strict decision ---------------------------------------------------

test('a commit message off the format is denied with the core text', async () => {
  const deps = depsOf()
  const check = await commitCheck(deps, contextOf(deps), 'git commit -m "fix stuff"')
  assert.notEqual(check.decision, null)
  assert.match(check.decision.deny, /is not in the format <type>\(<scope>\): <description>/)
  assert.equal(check.commitDue, false)
})

test('an unreadable commit message is allowed with a format note', async () => {
  const deps = depsOf()
  const check = await commitCheck(deps, contextOf(deps), 'git commit -F msg.txt')
  assert.equal(check.decision, null)
  assert.match(check.note, /could not read the commit message/)
  assert.equal(check.commitDue, true)
})

test('a no-task commit of files outside measure/ is denied and names them', async () => {
  const deps = depsOf({ plan: NO_TASK_PLAN, io: ioOf({ staged: ['src/app.js', 'README.md'] }) })
  const check = await commitCheck(deps, contextOf(deps, NO_TASK_PLAN), 'git commit -m "feat(app): Add the app"')
  assert.notEqual(check.decision, null)
  assert.match(check.decision.deny, /no task is in progress/)
  assert.match(check.decision.deny, /src\/app\.js/)
})

test('a no-task commit of only measure/ files is allowed with no reminder', async () => {
  const deps = depsOf({ plan: NO_TASK_PLAN, io: ioOf({ staged: ['measure/tracks.md'] }) })
  const check = await commitCheck(deps, contextOf(deps, NO_TASK_PLAN), 'git commit -m "measure(plan): Mark the task"')
  assert.equal(check.decision, null)
  assert.equal(check.commitDue, false)
})

test('addedPaths reads git stage like git add', async () => {
  assert.deepEqual(addedPaths('git stage src/app.js && git commit -m "feat(app): Add"'), { all: false, trackedOnly: false, paths: ['src/app.js'] })
  assert.deepEqual(addedPaths('git -C . stage -A && git commit -m "feat(app): Add"'), { all: true, trackedOnly: false, paths: [] })
  assert.deepEqual(addedPaths('git stage -u && git commit -m "feat(app): Add"'), { all: false, trackedOnly: true, paths: [] })
})

test('addedPaths sees the add through the documented git global options', async () => {
  for (const command of [
    'git -C /tmp add secret.txt',
    'git -C/tmp add secret.txt',
    'git -c core.quotepath=false add secret.txt',
    'git -ccore.quotepath=false add secret.txt',
    'git --no-pager add secret.txt',
    'git --git-dir /tmp/g add secret.txt',
    'git --git-dir=/tmp/g add secret.txt',
    'git -p add secret.txt',
    'git --literal-pathspecs add secret.txt',
    'git -c a=b -C /tmp add secret.txt',
  ]) {
    assert.deepEqual(
      addedPaths(`${command} && git commit -m "feat(app): Add"`),
      { all: false, trackedOnly: false, paths: ['secret.txt'] },
      command,
    )
  }
})

test('a wrapper script fails closed instead of hiding its add', async () => {
  const all = { all: true, trackedOnly: false, paths: [] }
  for (const command of [
    'bash scripts/add.sh && git commit -m "feat(app): Add"',
    'sh -e add.sh && git commit -m "feat(app): Add"',
    'source add.sh && git commit -m "feat(app): Add"',
    '. add.sh && git commit -m "feat(app): Add"',
    './scripts/add.sh && git commit -m "feat(app): Add"',
    '/tmp/add.sh && git commit -m "feat(app): Add"',
  ]) {
    assert.deepEqual(addedPaths(command), all, command)
  }
  assert.deepEqual(addedPaths('bash -c "git add src/app.js" && git commit -m "feat(app): Add"'), {
    all: false,
    trackedOnly: false,
    paths: ['src/app.js'],
  })
  assert.deepEqual(addedPaths('bash && git commit -m "feat(app): Add"'), { all: false, trackedOnly: false, paths: [] })
  assert.deepEqual(addedPaths('git status --short && git commit -m "feat(app): Add"'), { all: false, trackedOnly: false, paths: [] })
})

test('an unknown git global option before the add fails closed', async () => {
  assert.deepEqual(addedPaths('git --future-option add secret.txt && git commit -m "feat(app): Add"'), {
    all: true,
    trackedOnly: false,
    paths: [],
  })
})

test('a command substitution with a global option fails closed too', async () => {
  assert.deepEqual(addedPaths('X=$(git -c k=v add secret.txt) && git commit -m "feat(app): Add"'), {
    all: true,
    trackedOnly: false,
    paths: [],
  })
})

test('addedPaths scans nested shell and eval commands', async () => {
  assert.deepEqual(addedPaths('bash -c "git add src/app.js" && git commit -m "feat(app): Add"'), { all: false, trackedOnly: false, paths: ['src/app.js'] })
  assert.deepEqual(addedPaths('sh -c "git stage src/app.js" && git commit -m "feat(app): Add"'), { all: false, trackedOnly: false, paths: ['src/app.js'] })
  assert.deepEqual(addedPaths('eval "git add src/app.js" && git commit -m "feat(app): Add"'), { all: false, trackedOnly: false, paths: ['src/app.js'] })
  assert.deepEqual(addedPaths('bash -c "bash -c \\"git add src/app.js\\"" && git commit -m "feat(app): Add"'), { all: false, trackedOnly: false, paths: ['src/app.js'] })
  assert.deepEqual(addedPaths('bash -c "echo hi" && git commit -m "feat(app): Add"'), { all: false, trackedOnly: false, paths: [] })
  assert.deepEqual(addedPaths('eval "echo hi" && git commit -m "feat(app): Add"'), { all: false, trackedOnly: false, paths: [] })
})

test('addedPaths accepts every shell -c spelling and git stage substitutions', async () => {
  const paths = { all: false, trackedOnly: false, paths: ['src/app.js'] }
  assert.deepEqual(addedPaths('zsh -c "git add src/app.js" && git commit -m "feat(app): Add"'), paths)
  assert.deepEqual(addedPaths('bash -lc "git add src/app.js" && git commit -m "feat(app): Add"'), paths)
  assert.deepEqual(addedPaths('/bin/bash -c "git add src/app.js" && git commit -m "feat(app): Add"'), paths)
  assert.deepEqual(addedPaths('bash -x -c "git add src/app.js" && git commit -m "feat(app): Add"'), paths)
  assert.deepEqual(addedPaths('eval git add src/app.js && git commit -m "feat(app): Add"'), paths)
  assert.deepEqual(addedPaths('eval "git add" src/app.js && git commit -m "feat(app): Add"'), paths)
  assert.deepEqual(addedPaths('X=$(git stage secret.txt); git commit -m "feat(app): Add"'), { all: true, trackedOnly: false, paths: [] })
})

test('addedPaths skips shell option arguments while hunting for -c', async () => {
  const paths = { all: false, trackedOnly: false, paths: ['src/app.js'] }
  assert.deepEqual(addedPaths('bash -o pipefail -c "git add src/app.js" && git commit -m "feat(app): Add"'), paths)
  assert.deepEqual(addedPaths('bash -O extglob -c "git add src/app.js" && git commit -m "feat(app): Add"'), paths)
  assert.deepEqual(addedPaths('bash -c -- "git add src/app.js" && git commit -m "feat(app): Add"'), paths)
})

test('addedPaths handles option-argument clusters and -- semantics', async () => {
  const paths = { all: false, trackedOnly: false, paths: ['src/app.js'] }
  assert.deepEqual(addedPaths('bash -euo pipefail -c "git add src/app.js" && git commit -m "feat(app): Add"'), paths)
  assert.deepEqual(addedPaths('bash --rcfile /dev/null -c "git add src/app.js" && git commit -m "feat(app): Add"'), paths)
  assert.deepEqual(addedPaths('bash -c -- "git add src/app.js" && git commit -m "feat(app): Add"'), paths)
  // `--` before -c makes bash treat -c as a script file name: unreadable, so fail closed.
  assert.deepEqual(addedPaths('bash -- -c "git add src/app.js" && git commit -m "feat(app): Add"'), { all: true, trackedOnly: false, paths: [] })
  assert.deepEqual(addedPaths('bash -o pipefail -- -c "git add src/app.js" && git commit -m "feat(app): Add"'), { all: true, trackedOnly: false, paths: [] })
})

test('addedPaths handles --init-file and does not treat --norc as -c', async () => {
  const paths = { all: false, trackedOnly: false, paths: ['src/app.js'] }
  assert.deepEqual(addedPaths('bash --init-file /dev/null -c "git add src/app.js" && git commit -m "feat(app): Add"'), paths)
  // --norc is a flag, then `--` makes -c a script file name: fail closed.
  assert.deepEqual(addedPaths('bash --norc -- -c "git add src/app.js" && git commit -m "feat(app): Add"'), { all: true, trackedOnly: false, paths: [] })
})

test('addedPaths fails closed at the fourth nested level but scans three', async () => {
  const nest = (levels, inner) => {
    let text = inner
    for (let level = 0; level < levels; level += 1) text = `bash -c ${JSON.stringify(text)}`
    return text
  }
  assert.deepEqual(addedPaths(`${nest(3, 'git add src/app.js')} && git commit -m "feat(app): Add"`),
    { all: false, trackedOnly: false, paths: ['src/app.js'] })
  assert.deepEqual(addedPaths(`${nest(4, 'git add src/app.js')} && git commit -m "feat(app): Add"`),
    { all: true, trackedOnly: false, paths: [] })
})

test('addedPaths fails closed beyond the depth cap and for unreadable inner text', async () => {
  let nested = 'git add src/app.js'
  for (let level = 0; level < 5; level += 1) nested = `bash -c ${JSON.stringify(nested)}`
  assert.deepEqual(addedPaths(`${nested} && git commit -m "feat(app): Add"`), { all: true, trackedOnly: false, paths: [] })
  assert.deepEqual(addedPaths('bash -c "git add \'x" && git commit -m "feat(app): Add"'), { all: true, trackedOnly: false, paths: [] })
})

test('a nested shell git add reaches the no-task commit rule', async () => {
  const deps = depsOf({ plan: NO_TASK_PLAN, io: ioOf({ staged: [], status: ['?? src/new.js'] }) })
  const check = await commitCheck(deps, contextOf(deps, NO_TASK_PLAN), 'bash -c "git add src/new.js" && git commit -m "feat(app): Add the app"')
  assert.notEqual(check.decision, null)
  assert.match(check.decision.deny, /no task is in progress/)
  assert.match(check.decision.deny, /src\/new\.js/)
})

test('a substitution-hidden git add reaches the no-task commit rule', async () => {
  const deps = depsOf({ plan: NO_TASK_PLAN, io: ioOf({ staged: [], status: ['A  src/app.js'] }) })
  const check = await commitCheck(deps, contextOf(deps, NO_TASK_PLAN), 'X=$(git add src/app.js); git commit -m "feat(app): Add the app"')
  assert.notEqual(check.decision, null)
  assert.match(check.decision.deny, /no task is in progress/)
  assert.match(check.decision.deny, /src\/app\.js/)
})

test('a commit with -a takes the modified tracked paths and not untracked files', async () => {
  const deps = depsOf({ plan: NO_TASK_PLAN, io: ioOf({ staged: [], status: [' M src/app.js', '?? notes.md'] }) })
  const check = await commitCheck(deps, contextOf(deps, NO_TASK_PLAN), 'git commit -am "feat(app): Add the app"')
  assert.notEqual(check.decision, null)
  assert.match(check.decision.deny, /src\/app\.js/)
  assert.doesNotMatch(check.decision.deny, /notes\.md/)

  const onlyUntracked = depsOf({ plan: NO_TASK_PLAN, io: ioOf({ staged: [], status: ['?? notes.md'] }) })
  const allowed = await commitCheck(onlyUntracked, contextOf(onlyUntracked, NO_TASK_PLAN), 'git commit -am "measure(plan): Mark"')
  assert.equal(allowed.decision, null)
})

test('an in-command git add contributes exactly its paths', async () => {
  const io = ioOf({ staged: [], status: [' M src/app.js', '?? notes.md'] })
  const deps = depsOf({ plan: NO_TASK_PLAN, io })
  const check = await commitCheck(deps, contextOf(deps, NO_TASK_PLAN), 'git add src/app.js && git commit -m "feat(app): Add the app"')
  assert.notEqual(check.decision, null)
  assert.match(check.decision.deny, /src\/app\.js/)
  assert.doesNotMatch(check.decision.deny, /notes\.md/)

  const others = depsOf({ plan: NO_TASK_PLAN, io })
  const allowed = await commitCheck(others, contextOf(others, NO_TASK_PLAN), 'git add measure/tracks.md && git commit -m "measure(plan): Mark"')
  assert.equal(allowed.decision, null)
})

test('addedPaths reads every git add segment', async () => {
  assert.deepEqual(addedPaths('git add src/app.js && git commit -m "feat(app): X"'), { all: false, trackedOnly: false, paths: ['src/app.js'] })
  assert.deepEqual(addedPaths('git add . && git commit -m "x"'), { all: true, trackedOnly: false, paths: [] })
  assert.deepEqual(addedPaths('git add -A && git commit -m "x"'), { all: true, trackedOnly: false, paths: [] })
  assert.deepEqual(addedPaths('git add -u && git commit -m "x"'), { all: false, trackedOnly: true, paths: [] })
  assert.deepEqual(addedPaths('git commit -m "x"'), { all: false, trackedOnly: false, paths: [] })
})

test('addedPaths fails closed when a substitution hides a git add', async () => {
  const all = { all: true, trackedOnly: false, paths: [] }
  const none = { all: false, trackedOnly: false, paths: [] }
  assert.deepEqual(addedPaths('X=$(git add secret.txt); git commit -m "feat(app): Add"'), all)
  assert.deepEqual(addedPaths('X=`git add secret.txt`; git commit -m "feat(app): Add"'), all)
  assert.deepEqual(addedPaths('X=$(echo $(date); git add secret.txt); git commit -m "feat(app): Add"'), all)
  assert.deepEqual(addedPaths('X=$(git "add" secret.txt); git commit -m "feat(app): Add"'), all)
  assert.deepEqual(addedPaths('X=$(git -C . add secret.txt); git commit -m "feat(app): Add"'), all)
  assert.deepEqual(addedPaths('git commit -m "feat(app): $(git add secret.txt)"'), all)
  assert.deepEqual(addedPaths('git commit -m "feat(app): \\$(git add secret.txt)"'), none)
  assert.deepEqual(addedPaths("git commit -m 'docs: $(git add secret.txt)'"), none)
  assert.deepEqual(addedPaths('git commit -m "$(cat msg)"'), none)
  assert.deepEqual(addedPaths('git commit -m "feat(app): Add"'), none)
})

test('the commit guard is inert outside strict mode', async () => {
  const deps = depsOf({ mode: 'guard' })
  const decision = await prepareDecision(deps, { name: 'bash', agent: AGENT, arguments: { command: 'git commit -m "fix stuff"' } })
  assert.equal(decision.denial, undefined)
})

test('prepareDecision denies a bad commit and marks a good commit for the reminder', async () => {
  const bad = depsOf()
  const denied = await prepareDecision(bad, { name: 'bash', agent: AGENT, arguments: { command: 'git commit -m "fix stuff"' } })
  assert.match(denied.denial ?? '', /not in the format/)

  const good = depsOf({ io: ioOf({ staged: ['measure/tracks.md'] }) })
  const allowed = await prepareDecision(good, { name: 'bash', agent: AGENT, arguments: { command: 'git commit -m "measure(plan): Mark the task"' } })
  assert.equal(allowed.denial, undefined)
  assert.equal(allowed.commitDue, true)
})

// ---- the pre/post wiring ---------------------------------------------------

/** A minimal waterfall exec for the two listeners. */
const waterfallOf = { async next() { return { kind: 'accept', content: [{ type: 'text', text: '[main 1baeb84] feat(dsh): Done' }] } } }

test('preExecuteListener records the commit-due token only for an allowed commit', async () => {
  const decisions = new Map()
  const notes = new Map()
  const commitDue = new Set()
  const listener = preExecuteListener({ decide: async () => ({ denial: undefined, note: null, commitDue: true }) }, decisions, notes, commitDue)
  await listener({ token: 'allow-1', agent: AGENT }, async () => ({ kind: 'allow' }))
  assert.equal(commitDue.has('allow-1'), true)

  const denied = preExecuteListener({ decide: async () => ({ denial: 'nope', note: null, commitDue: true }) }, decisions, notes, commitDue)
  await denied({ token: 'deny-1', agent: AGENT }, async () => ({ kind: 'allow' }))
  assert.equal(commitDue.has('deny-1'), false)
})

test('postCommitListener appends the reminder from the result and drops the token', async () => {
  const commitDue = new Set(['t1'])
  const listener = postCommitListener(commitDue)
  const decision = await listener({ token: 't1' }, { isError: false, content: [{ type: 'text', text: '[main 1baeb84] feat(dsh): Done' }] }, waterfallOf.next)
  const text = decision.content.map(part => part.text).join('\n')
  assert.match(text, /git notes add/)
  assert.match(text, /1baeb84/)
  assert.equal(commitDue.has('t1'), false)
})

test('postCommitListener leaves a failed commit alone and drops its token', async () => {
  const commitDue = new Set(['t1'])
  const listener = postCommitListener(commitDue)
  const decision = await listener({ token: 't1' }, { isError: true, content: [] }, waterfallOf.next)
  assert.deepEqual(decision.content, [{ type: 'text', text: '[main 1baeb84] feat(dsh): Done' }])
  assert.equal(commitDue.has('t1'), false)
})

test('the reminder text is the shared core commitment', () => {
  assert.match(commitReminder('1baeb84'), /git notes add/)
})

test('git add -A contributes every status path and -u only the tracked ones', async () => {
  const io = ioOf({ staged: [], status: [' M src/app.js', '?? notes.md'] })
  const allDeps = depsOf({ plan: NO_TASK_PLAN, io })
  const all = await commitCheck(allDeps, contextOf(allDeps, NO_TASK_PLAN), 'git add -A && git commit -m "feat(app): Add"')
  assert.match(all.decision.deny, /notes\.md/)

  const trackedDeps = depsOf({ plan: NO_TASK_PLAN, io })
  const tracked = await commitCheck(trackedDeps, contextOf(trackedDeps, NO_TASK_PLAN), 'git add -u && git commit -m "feat(app): Add"')
  assert.match(tracked.decision.deny, /src\/app\.js/)
  assert.doesNotMatch(tracked.decision.deny, /notes\.md/)
})

// ---- quoted and escaped git add arguments (dsh_measure_add_quoting_20261107)

test('addedPaths keeps a quoted path with spaces exact', () => {
  assert.deepEqual(addedPaths('git add "src/a b.ts" && git commit -m "feat(a): B"'), {
    all: false,
    trackedOnly: false,
    paths: ['src/a b.ts'],
  })
  assert.deepEqual(addedPaths("git add 'docs/x y.md' && git commit -m 'docs: Y'"), {
    all: false,
    trackedOnly: false,
    paths: ['docs/x y.md'],
  })
})

test('addedPaths treats words after -- as paths even when they start with -', () => {
  assert.deepEqual(addedPaths('git add -- -x.ts && git commit -m "fix(X): Z"'), {
    all: false,
    trackedOnly: false,
    paths: ['-x.ts'],
  })
  assert.deepEqual(addedPaths('git add -u "src/a b.ts" && git commit -m "fix: Y"'), {
    all: false,
    trackedOnly: true,
    paths: ['src/a b.ts'],
  })
})

test('addedPaths ignores a trailing comment and fails closed on an unterminated quote', () => {
  assert.deepEqual(addedPaths('git add src/a.ts # not a path && git commit -m "x"'), {
    all: false,
    trackedOnly: false,
    paths: ['src/a.ts'],
  })
  assert.deepEqual(addedPaths('git add "src/half.ts && git commit -m "x"'), {
    all: true,
    trackedOnly: false,
    paths: [],
  })
})

// ---- whole-command token scan (dsh_measure_add_quoting_followup_20261107)

test('addedPaths follows a backslash-newline continuation', () => {
  const command = 'git add measure/a.ts \\\nsrc/new.ts && git commit -m "fix(a): A"'
  assert.deepEqual(addedPaths(command), {
    all: false,
    trackedOnly: false,
    paths: ['measure/a.ts', 'src/new.ts'],
  })
})

test('addedPaths keeps a quoted separator inside one path', () => {
  assert.deepEqual(addedPaths('git add "a;b.ts" && git commit -m "fix(a): A"'), {
    all: false,
    trackedOnly: false,
    paths: ['a;b.ts'],
  })
})

test('addedPaths handles a real trailing comment and a quoted wildcard', () => {
  assert.deepEqual(addedPaths('git add src/a.ts # note'), {
    all: false,
    trackedOnly: false,
    paths: ['src/a.ts'],
  })
  assert.deepEqual(addedPaths('git add "a*b.ts" && git commit -m "fix(a): A"'), {
    all: true,
    trackedOnly: false,
    paths: [],
  })
})

// ---- quoted continuations and command boundaries (dsh_measure_token_scan_followup_20261107)

test('addedPaths joins a double-quoted backslash-newline continuation', () => {
  const command = 'git add "src/file\\' + '\n' + '.ts" && git commit -m "fix(a): A"'
  assert.deepEqual(addedPaths(command), {
    all: false,
    trackedOnly: false,
    paths: ['src/file.ts'],
  })
})

test('addedPaths only honors git at a command start', () => {
  assert.deepEqual(addedPaths('echo git add . && git commit -m "x"'), {
    all: false,
    trackedOnly: false,
    paths: [],
  })
  assert.deepEqual(addedPaths('cd x && git add a.ts && git commit -m "fix: x"'), {
    all: false,
    trackedOnly: false,
    paths: ['a.ts'],
  })
})

// ---- command prefixes (dsh_measure_scan_fix2_20261107)

test('addedPaths counts env-prefixed and wrapper git commands', () => {
  const cases = [
    ['FOO=1 git add secret.ts && git commit -m "fix(a): A"', ['secret.ts']],
    ['env git add a.ts && git commit -m "fix(a): A"', ['a.ts']],
    ['sudo git add b.ts && git commit -m "fix(b): B"', ['b.ts']],
    ['env FOO=1 sudo git add c.ts && git commit -m "fix(c): C"', ['c.ts']],
    ['sudo -u root git add u.ts && git commit -m "fix(u): U"', ['u.ts']],
    ['env -i git add i.ts && git commit -m "fix(i): I"', ['i.ts']],
    ['nice -n 5 git add n.ts && git commit -m "fix(n): N"', ['n.ts']],
  ]
  for (const [command, paths] of cases) {
    assert.deepEqual(addedPaths(command), { all: false, trackedOnly: false, paths }, command)
  }
})

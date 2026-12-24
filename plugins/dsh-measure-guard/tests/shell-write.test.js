// Task 1.2: shell write path reading (spec C2.1, C2.2, F8, F9, F10).
// Runs the adapter entry (prepareDecision/shellGuardFor) and asserts a deny or a pass.
import test from 'node:test'
import assert from 'node:assert/strict'
import { mkdtempSync, chmodSync } from 'node:fs'
import { tmpdir } from 'node:os'
import { join } from 'node:path'

import { TRACK_ID, TRACKS } from './fixtures.js'
import { parseAllowList, parsePlan, parseTracks } from '../src/core/parse.ts'
import { Agents, Turns } from '../src/state.js'
import { prepareDecision } from '../src/guard.js'

const tracks = parseTracks(TRACKS)
const agent = { id: 'agent-1', session: { id: 'agent-1' } }

const NO_TASK_PLAN = `# Implementation Plan: DSH measure guard

## Phase 2: Adapter

- [ ] Task: Guard the writes
- [ ] Task: Ship the docs
`

const snapshotOf = (planText = NO_TASK_PLAN, overrides = {}) => ({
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
  allow: parseAllowList(''),
  ...overrides,
})

const ioOf = (existing = []) => ({
  async resolve(path, options = {}) {
    const joined = path.startsWith('/') ? path : `${options.cwd ?? '/repo'}/${path}`
    return joined
  },
  async exists(path) {
    return existing.includes(path)
  },
  async readText() {
    return ''
  },
})

const depsOf = ({ mode = 'guard', snapshot = snapshotOf(), bypass = null, io = ioOf(), dirOf } = {}) => {
  const state = { agents: new Agents(), turns: new Turns(), bypass: { async get() { return bypass } } }
  const deps = {
    mode,
    state,
    io,
    snapshots: { async get() { return snapshot }, invalidate() {} },
    async rootOf() { return '/repo' },
    async refreshSnapshot() { return snapshot },
  }
  if (dirOf) deps.dirOf = dirOf
  return deps
}

const shellExec = command => ({ name: 'bash', agent, arguments: { command } })

const denied = async (deps, command) => {
  const decision = await prepareDecision(deps, shellExec(command))
  assert.notEqual(decision.denial, undefined, `expected deny: ${command}`)
  assert.match(decision.denial, /measure-guard/, command)
}

const allowed = async (deps, command) => {
  const decision = await prepareDecision(deps, shellExec(command))
  assert.equal(decision.denial, undefined, `expected allow: ${command}\n${decision.denial ?? ''}`)
}

test('C2.1: quoted commit/merge message with command words passes', async () => {
  const deps = depsOf()
  await allowed(deps, 'git merge --no-ff main -m "install mv cp tee"')
  await allowed(deps, 'git commit -m "move files with cp and tee"')
})

test('C2.1: heredoc body or comment with command words passes', async () => {
  const deps = depsOf()
  await allowed(deps, "cat > /tmp/note.txt <<'EOF'\ncp a b\nEOF")
  await allowed(deps, '# cp a b\ntrue')
  await allowed(deps, "cat > /tmp/note.txt <<'EOF'\n| tee x\nEOF")
})

test('C2.1: cd to existing outside folder makes relative redirect pass', async () => {
  const outside = '/outside/work'
  const deps = depsOf({ io: ioOf([outside]) })
  await allowed(deps, `cd ${outside} && echo a > out.txt`)
})

test('C2.1: literal assignment to outside folder makes variable redirect pass', async () => {
  const outside = '/outside/work'
  const deps = depsOf({ io: ioOf([outside]) })
  await allowed(deps, `W=${outside}; echo a > "$W/f"`)
})

test('C2.1: tilde home cache tee passes', async () => {
  const deps = depsOf()
  await allowed(deps, 'echo a | tee ~/.cache/x.log')
})

test('C2.1: installer --check passes', async () => {
  const deps = depsOf()
  await allowed(deps, './bin/install-measure-skill --check')
})

test('C2.2: direct writes and copies to source stay refused', async () => {
  const deps = depsOf()
  await denied(deps, 'echo a > src/x')
  await denied(deps, 'cp a src/x')
  await denied(deps, 'cp a "src/b c"')
})

test('C2.2: shell -c, command substitution, and bash heredoc stay refused', async () => {
  const deps = depsOf()
  await denied(deps, 'bash -c "true; cp a src/x"')
  await denied(deps, 'echo "$(cp a src/x)"')
  await denied(deps, "bash <<'SH'\ncp a src/x\nSH")
})

test('C2.2: bad cd and assignment forms stay refused', async () => {
  const root = '/repo'
  const deps = depsOf()
  await denied(deps, `cd ${root}/src && echo a > x`)
  await denied(deps, '(cd /tmp && ls); echo a > src/x')
  await denied(deps, 'cd /nonexistent; echo a > src/x')
  await denied(deps, 'cd /nonexistent && true; echo a > src/x')
  await denied(deps, 'cd /tmp | cat; echo a > src/x')
  await denied(deps, 'cd /tmp && true & echo a > src/x')
  await denied(deps, 'W=/tmp echo a > "$W/src/x"')
  await denied(deps, `W=/tmp; W=${root}; echo a > "$W/src/x"`)
  await denied(deps, `R=${root}; echo a > "$R/src/x"`)
  await denied(deps, 'echo a > "$PWD/src/x"')
  await denied(deps, 'git push origin main > "$LOG" 2>&1')
  await denied(deps, 'echo a > "$HOME/.config/opencode/x"')
  await denied(deps, 'echo a | tee ~/.config/x')
})

test('F8: command substitution in commit message stays refused', async () => {
  const deps = depsOf()
  await denied(deps, "git commit -m \"$(cat <<'EOF'\ninstall -m 644 a src/x\nEOF\n)\"")
})

test('F9: dot-source, env -C, and no-enter cd stay refused', async () => {
  const root = '/repo'
  const locked = '/outside/locked'
  // io.exists returns false for locked to model a folder the guard cannot enter
  const deps = depsOf({ io: ioOf(['/tmp']) })
  await denied(deps, ". /dev/stdin <<'SH'\ncp a src/x\nSH")
  await denied(deps, `cd /tmp && env -C ${root} cp a src/x`)
  // locked dir exists as a path but is not enterable; model by exists false
  await denied(deps, `cd ${locked} && true; echo a > src/x`)
})

test('F10: one apostrophe in text does not swallow a real write', async () => {
  const deps = depsOf()
  await denied(deps, "# don't do this\ncp a src/x")
  await denied(deps, "cat > /tmp/note.txt <<'EOF'\nit's fine\nEOF\ncp a src/x")
})

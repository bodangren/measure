// Read-only replay of the spawn guard against the installed routes.json and
// stages.json at 40d7a85, with the narrowed FR-1 expectations:
//   1. a plain-pick route (allowlisted, no side b marker) allows with no note;
//   2. a valid side b on a trial route allows with the trial note;
//   3. an off-allowlist trial route without a valid side b denies;
//   4. established routes are unchanged.
// It mirrors plugins/opencode-measure-guard/src/guard.ts: for a named
// measure-* spawn with a model it passes the stage file text plus the duel
// row the marker names, or null when there is no marker.
// No agent spawn, no duel row is written, no run is recorded.
// Run: bun run measure/runs/measure_trial_side_b_20261220/review-c-40d7a85-replay.ts
import { readFileSync } from 'node:fs'
import { homedir } from 'node:os'
import { join } from 'node:path'
import {
  ROUTES_FILE,
  STAGES_FILE,
  approvedRoutes,
  isTrialStage,
  roleSpawnDecision,
} from '../../../plugins/opencode-measure-guard/src/core/guards.ts'
import type { GuardContext, TrialEvidence } from '../../../plugins/opencode-measure-guard/src/types.ts'

const home = homedir()
const routesText = readFileSync(join(home, ROUTES_FILE), 'utf8')
const stagesText = readFileSync(join(home, STAGES_FILE), 'utf8')

const routesJson = JSON.parse(routesText) as { roles: Record<string, { route: string }[]>; trialIsolation?: { mode?: unknown; exempt?: { route?: unknown; mode?: unknown }[] } }
const stagesJson = JSON.parse(stagesText) as { routes: Record<string, { stage?: unknown; repos?: unknown }> }

const trialRoutes = Object.entries(stagesJson.routes)
  .filter(([, r]) => r !== null && typeof r === 'object' && r.stage === 'trial')
  .map(([k]) => k)
const trialSet = new Set(trialRoutes)
const baseOf = (route: string) => route.includes('#') ? route.slice(0, route.indexOf('#')) : route

const context: GuardContext = { snapshot: null, mode: 'guard', setupChoice: null, guardsOff: null }
// What guard.ts trialEvidence returns for a named spawn whose brief has no marker.
const noMarker: TrialEvidence = { stagesText, duel: null }
const brief = 'Review the diff at the base sha.'
const goodMarker = 'Duel: d-9001 side b\nReview the diff at the base sha.'
const baseDuel = { id: 'd-9001', role: 'review-c', repo: 'reading-advantage-monorepo', bRoute: '', bClass: 'trial', state: 'open' }
const sideB = (route: string, role: string): TrialEvidence =>
  ({ stagesText, duel: { ...baseDuel, bRoute: route, role } })

let checks = 0
let fails = 0
const bad: string[] = []
const ok = (cond: boolean, label: string) => {
  checks += 1
  if (!cond) { fails += 1; bad.push(label) }
}

const agents: [string, string][] = [
  ['measure-review-a-correctness', 'review-a'],
  ['measure-review-b-security', 'review-b'],
  ['measure-review-c-ux-api', 'review-c'],
  ['measure-adversarial-testing', 'adversarial'],
  ['measure-mid-red', 'red'],
  ['measure-jr-green', 'green'],
  ['measure-closeout', 'record'],
  ['measure-strategy', 'strategy'],
]
const spawn = (agent: string, model: string, prompt: string | null) => ({ agent, model, prompt })

const overlap: Record<string, string[]> = {}
const pickPool: Record<string, string[]> = {}

// ra-quota trialIsolation replay (ra-quota:8207-8218), read only.
const iso = routesJson.trialIsolation
const exempt = new Set(((iso?.exempt) ?? [])
  .filter(r => r !== null && typeof r === 'object' && r.mode === 'all' && typeof r.route === 'string')
  .map(r => baseOf(r.route as string)))
const isolationLive = iso !== null && typeof iso === 'object' && iso.mode === 'all'
const stripped = trialRoutes.map(baseOf).filter(b => !exempt.has(b))

for (const [agent, role] of agents) {
  const list = approvedRoutes(routesText, role) ?? []
  const trialOnList = trialRoutes.filter(r => list.includes(r))
  overlap[role] = trialOnList
  pickPool[role] = (isolationLive ? list.filter(r => !stripped.includes(baseOf(r))) : list).filter(r => trialSet.has(r))

  // 1. F13 closed: a plain-pick route allows with no note.
  for (const route of pickPool[role]) {
    const d = roleSpawnDecision(context, routesText, spawn(agent, route, brief), noMarker)
    ok(d.decision === null, `F13-allow ${role} ${route}`)
    ok(d.note === null, `F13-no-note ${role} ${route}`)
  }

  // 2. A valid side b on an allowlisted trial route gets the trial note.
  for (const route of trialOnList) {
    const d = roleSpawnDecision(context, routesText, spawn(agent, route, goodMarker), sideB(route, role))
    ok(d.decision === null, `sideb-allow ${role} ${route}`)
    ok(d.note !== null && d.note.includes('is a stage trial route and the side b of duel d-9001'), `sideb-note ${role} ${route}`)
  }

  // 3. A marker that fails the side b rule denies, even on the allowlist.
  const otherRole = role === 'review-a' ? 'review-b' : 'review-a'
  const badMarkers: [string, TrialEvidence][] = [
    ['Duel: d-9001 side b\nReview the diff.', { stagesText, duel: null }],
    ['Duel: d-9001 side b\nReview the diff.', { stagesText, duel: { ...baseDuel, bRoute: route0(trialOnList), role, state: 'decided' } }],
    ['Duel: d-9001 side b\nReview the diff.', { stagesText, duel: { ...baseDuel, bRoute: 'other/model#high', role } }],
    ['Duel: d-9001 side b\nReview the diff.', { stagesText, duel: { ...baseDuel, bRoute: route0(trialOnList), role: otherRole } }],
    ['Duel: d-9001 side b\nDuel: d-9001 side b\nReview.', { stagesText, duel: { ...baseDuel, bRoute: route0(trialOnList), role } }],
    ['the "Duel: d-9001 side b" line', { stagesText, duel: { ...baseDuel, bRoute: route0(trialOnList), role } }],
  ]
  for (const route of trialOnList) {
    for (let i = 0; i < badMarkers.length; i++) {
      const [text, ev] = badMarkers[i]
      const useEv: TrialEvidence = { stagesText, duel: ev.duel === null ? null : { ...ev.duel, bRoute: ev.duel.bRoute === route0(trialOnList) ? route : ev.duel.bRoute } }
      const d = roleSpawnDecision(context, routesText, spawn(agent, route, text), useEv)
      ok(d.decision !== null, `bad-marker-${i} ${role} ${route}`)
    }
  }

  // 4. Established routes are unchanged, with and without a marker.
  for (const route of list) {
    if (trialSet.has(route)) continue
    const plain = roleSpawnDecision(context, routesText, spawn(agent, route, brief), noMarker)
    ok(plain.decision === null && plain.note === null, `est-plain ${role} ${route}`)
    const marked = roleSpawnDecision(context, routesText, spawn(agent, route, goodMarker), noMarker)
    ok(marked.decision === null && marked.note === null, `est-marked ${role} ${route}`)
  }
}

function route0(list: string[]): string { return list[0] ?? 'none' }

// 5. Off-allowlist trial route: no valid side b denies, a valid side b allows.
const reviewC = approvedRoutes(routesText, 'review-c') ?? []
const offList = trialRoutes.filter(r => !reviewC.includes(r))
for (const route of offList) {
  const plain = roleSpawnDecision(context, routesText, spawn('measure-review-c-ux-api', route, brief), noMarker)
  ok(plain.decision !== null, `offlist-deny ${route}`)
  const good = roleSpawnDecision(context, routesText, spawn('measure-review-c-ux-api', route, goodMarker), sideB(route, 'review-c'))
  ok(good.decision === null && good.note !== null && good.note.includes('side b of duel d-9001'), `offlist-sideb ${route}`)
  const bad = roleSpawnDecision(context, routesText, spawn('measure-review-c-ux-api', route, goodMarker), { stagesText, duel: null })
  ok(bad.decision !== null, `offlist-bad-sideb ${route}`)
}

// 6. ux-browser-review: text brief on review-c, picture brief on the union.
const visionList = approvedRoutes(routesText, 'vision-review') ?? []
const union = new Set([...reviewC, ...visionList])
for (const route of trialRoutes.filter(r => reviewC.includes(r))) {
  const plain = roleSpawnDecision(context, routesText, spawn('measure-ux-browser-review', route, brief), noMarker)
  ok(plain.decision === null && plain.note === null, `ux-text-plain ${route}`)
  const good = roleSpawnDecision(context, routesText, spawn('measure-ux-browser-review', route, goodMarker), sideB(route, 'review-c'))
  ok(good.decision === null && good.note !== null, `ux-text-sideb ${route}`)
  const bad = roleSpawnDecision(context, routesText, spawn('measure-ux-browser-review', route, goodMarker), { stagesText, duel: null })
  ok(bad.decision !== null, `ux-text-bad ${route}`)
}
for (const route of trialRoutes.filter(r => union.has(r))) {
  const pic = 'Open the screenshot and review it.'
  const plain = roleSpawnDecision(context, routesText, spawn('measure-ux-browser-review', route, pic), noMarker)
  ok(plain.decision === null && plain.note === null, `ux-pic-plain ${route}`)
  const good = roleSpawnDecision(context, routesText, spawn('measure-ux-browser-review', route, `Duel: d-9001 side b\n${pic}`), sideB(route, 'review-c'))
  ok(good.decision === null && good.note !== null, `ux-pic-sideb ${route}`)
  const bad = roleSpawnDecision(context, routesText, spawn('measure-ux-browser-review', route, `Duel: d-9001 side b\n${pic}`), { stagesText, duel: null })
  ok(bad.decision !== null, `ux-pic-bad ${route}`)
}
for (const route of visionList) {
  if (trialSet.has(route)) continue
  const d = roleSpawnDecision(context, routesText, spawn('measure-ux-browser-review', route, 'Open the screenshot and review it.'), noMarker)
  ok(d.decision === null && d.note === null, `ux-pic-est ${route}`)
}

// 7. A missing or malformed stage file keeps the allowlist decision (FR-1 narrowed).
for (const stagesVariant of ['', '{', '[]', 'null', '{"routes":[]}']) {
  const ev: TrialEvidence = { stagesText: stagesVariant, duel: null }
  for (const [agent, role] of agents.slice(0, 3)) {
    for (const route of overlap[role] ?? []) {
      const d = roleSpawnDecision(context, routesText, spawn(agent, route, brief), ev)
      ok(d.decision === null && d.note === null, `stages-${stagesVariant || 'empty'} ${role} ${route}`)
    }
  }
}
{
  const ev: TrialEvidence = { stagesText: null, duel: null }
  for (const route of overlap['review-c'] ?? []) {
    const d = roleSpawnDecision(context, routesText, spawn('measure-review-c-ux-api', route, brief), ev)
    ok(d.decision === null && d.note === null, `stages-absent review-c ${route}`)
  }
}

// 8. isTrialStage still reports the stage truth for the marker branch.
for (const route of trialRoutes) ok(isTrialStage(noMarker, route) === true, `isTrialStage true ${route}`)
for (const route of reviewC) if (!trialSet.has(route)) ok(isTrialStage(noMarker, route) === false, `isTrialStage false ${route}`)

console.log(JSON.stringify({
  trialRoutes: trialRoutes.length,
  trialIsolationLive: isolationLive,
  exemptBases: [...exempt].sort(),
  strippedBases: [...new Set(stripped)].sort(),
  overlap,
  pickPool,
  offListAllowlistTrial: offList,
  checks,
  fails,
  failures: bad.slice(0, 60),
}, null, 2))
process.exit(fails === 0 ? 0 : 1)

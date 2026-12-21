// Read-only replay of the spawn guard against the installed routes.json and
// stages.json. It mirrors plugins/opencode-measure-guard/src/guard.ts: for a
// named measure-* spawn with a model, guard.ts passes trialEvidence = the
// stage file text plus the duel row the marker names (null when there is no
// marker), so every call below passes { stagesText, duel }.
// No agent spawn, no duel row is written, no run is recorded.
// Run: bun run measure/runs/measure_trial_side_b_20261220/review-c-2e267c7-replay.ts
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

const routesJson = JSON.parse(routesText) as { roles: Record<string, { route: string }[]> }
const stagesJson = JSON.parse(stagesText) as { routes: Record<string, { stage?: unknown; repos?: unknown }> }

const trialRoutes = Object.entries(stagesJson.routes)
  .filter(([, r]) => r !== null && typeof r === 'object' && r.stage === 'trial')
  .map(([k]) => k)
const trialSet = new Set(trialRoutes)

const context: GuardContext = { snapshot: null, mode: 'guard', setupChoice: null, guardsOff: null }
const marker = 'Duel: d-9001 side b\nReview the diff at the base sha.'
// What guard.ts trialEvidence returns for a named spawn whose brief has no marker.
const noMarker: TrialEvidence = { stagesText, duel: null }
const withMarkerNoRow: TrialEvidence = { stagesText, duel: null }
const baseDuel = { id: 'd-9001', role: 'review-c', repo: 'reading-advantage-monorepo', bRoute: '', bClass: 'trial', state: 'open' }

let checks = 0
let fails = 0
const bad: string[] = []
const ok = (cond: boolean, label: string) => {
  checks += 1
  if (!cond) {
    fails += 1
    bad.push(label)
  }
}

// The agents the guard maps to a ra-quota role, and the roles a plain pick serves.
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

// 1. PA-R7-4: every allowlisted trial route with no marker must deny, with stage evidence present.
const overlap: Record<string, string[]> = {}
for (const [agent, role] of agents) {
  const list = approvedRoutes(routesText, role) ?? []
  const hits = trialRoutes.filter(r => list.includes(r))
  overlap[role] = hits
  for (const route of hits) {
    const d = roleSpawnDecision(context, routesText, spawn(agent, route, 'Review the diff.'), noMarker)
    ok(d.decision !== null && d.decision.deny.includes('not an approved route'), `deny ${role} ${route}`)
    ok(d.note === null, `no note on deny ${role} ${route}`)
  }
}

// 2. PA-R7-4 second half: the same routes as side b of a valid duel give the trial note.
for (const [agent, role] of agents) {
  for (const route of overlap[role] ?? []) {
    const evidence: TrialEvidence = { stagesText, duel: { ...baseDuel, bRoute: route, role } }
    const d = roleSpawnDecision(context, routesText, spawn(agent, route, marker), evidence)
    ok(d.decision === null, `allow as side b ${role} ${route}`)
    ok(d.note !== null && d.note.includes('is a stage trial route and the side b of duel d-9001'), `trial note ${role} ${route}`)
  }
}

// 3. Marker present, no duel row: deny (fail closed) on an allowlisted trial route.
for (const [agent, role] of agents) {
  for (const route of overlap[role] ?? []) {
    const d = roleSpawnDecision(context, routesText, spawn(agent, route, marker), withMarkerNoRow)
    ok(d.decision !== null, `deny marker without row ${role} ${route}`)
  }
}

// 4. Every established route of each role: allow with no note, with stage evidence present.
for (const [agent, role] of agents) {
  const list = approvedRoutes(routesText, role) ?? []
  for (const route of list) {
    if (trialSet.has(route)) continue
    const d = roleSpawnDecision(context, routesText, spawn(agent, route, 'Review the diff.'), noMarker)
    ok(d.decision === null, `allow established ${role} ${route}`)
    ok(d.note === null, `no note established ${role} ${route}`)
    const withBrief = roleSpawnDecision(context, routesText, spawn(agent, route, marker), noMarker)
    ok(withBrief.decision === null && withBrief.note === null, `established with marker ${role} ${route}`)
  }
}

// 5. ux-browser-review text brief (review-c) and picture brief (review-c union vision-review).
const reviewC = approvedRoutes(routesText, 'review-c') ?? []
for (const route of trialRoutes.filter(r => reviewC.includes(r))) {
  const d = roleSpawnDecision(context, routesText, spawn('measure-ux-browser-review', route, 'Review the diff.'), noMarker)
  ok(d.decision !== null, `deny ux text ${route}`)
  const sideB = roleSpawnDecision(context, routesText, spawn('measure-ux-browser-review', route, marker), { stagesText, duel: { ...baseDuel, bRoute: route, role: 'review-c' } })
  ok(sideB.decision === null && sideB.note !== null && sideB.note.includes('side b of duel d-9001'), `allow ux text side b ${route}`)
}
const visionList = approvedRoutes(routesText, 'vision-review') ?? []
const union = new Set([...reviewC, ...visionList])
for (const route of trialRoutes.filter(r => union.has(r))) {
  const d = roleSpawnDecision(context, routesText, spawn('measure-ux-browser-review', route, 'Open the screenshot and review it.'), noMarker)
  ok(d.decision !== null, `deny ux picture ${route}`)
  const sideB = roleSpawnDecision(context, routesText, spawn('measure-ux-browser-review', route, `Duel: d-9001 side b\nOpen the screenshot.`), { stagesText, duel: { ...baseDuel, bRoute: route, role: 'review-c' } })
  ok(sideB.decision === null && sideB.note !== null, `allow ux picture side b ${route}`)
}
for (const route of visionList) {
  if (trialSet.has(route)) continue
  const d = roleSpawnDecision(context, routesText, spawn('measure-ux-browser-review', route, 'Open the screenshot and review it.'), noMarker)
  ok(d.decision === null && d.note === null, `established ux picture ${route}`)
}

// 6. A stage trial route in no role list still denies.
for (const route of trialRoutes) {
  if (reviewC.includes(route)) continue
  const d = roleSpawnDecision(context, routesText, spawn('measure-review-c-ux-api', route, 'Review the diff.'), noMarker)
  ok(d.decision !== null, `deny trial off allowlist ${route}`)
}

// 7. Stage shape and isTrialStage with the evidence guard.ts supplies.
for (const route of trialRoutes) {
  const record = stagesJson.routes[route]
  const reposOk = record.repos === 'all' || Array.isArray(record.repos)
  ok(reposOk, `stage repos shape ${route}`)
  ok(isTrialStage(noMarker, route) === true, `isTrialStage true ${route}`)
}
for (const route of reviewC) {
  if (trialSet.has(route)) continue
  ok(isTrialStage(noMarker, route) === false, `isTrialStage false ${route}`)
}

// 8. ra-quota trialIsolation replay (ra-quota:8116-8137), read only: a staged
// trial route whose base is not in trialIsolation.exempt is stripped from the
// role list; an exempt one stays, so a plain pick can still return it.
const isolation = (routesJson as unknown as { trialIsolation?: { mode?: unknown; exempt?: { route?: unknown; mode?: unknown }[] } }).trialIsolation
const exempt = new Set(
  ((isolation?.exempt) ?? [])
    .filter(r => r !== null && typeof r === 'object' && r.mode === 'all' && typeof r.route === 'string')
    .map(r => (r.route as string).split('#')[1] === undefined ? (r.route as string) : (r.route as string)),
)
const baseOf = (route: string) => route.split('#')[1] === undefined ? route : route.slice(0, route.indexOf('#'))
const isolationLive = isolation !== null && typeof isolation === 'object' && (isolation as { mode?: unknown }).mode === 'all'
const pickCanReturn: Record<string, string[]> = {}
for (const [agent, role] of agents) {
  const list = approvedRoutes(routesText, role) ?? []
  const stripped = trialRoutes.map(baseOf).filter(b => !exempt.has(b))
  const kept = isolationLive ? list.filter(r => !stripped.includes(baseOf(r))) : list
  pickCanReturn[role] = kept.filter(r => trialSet.has(r))
  // The guard denies every one of them when the brief has no marker.
  for (const route of pickCanReturn[role]) {
    const d = roleSpawnDecision(context, routesText, spawn(agent, route, 'Review the diff.'), noMarker)
    ok(d.decision !== null, `PICK-DENY ${role} ${route}`)
  }
}

console.log(JSON.stringify({
  trialRoutes: trialRoutes.length,
  trialIsolationLive: isolationLive,
  exemptBases: [...exempt].sort(),
  overlap,
  pickCanReturn,
  pickVsGuardDeny: Object.fromEntries(Object.entries(pickCanReturn).map(([r, v]) => [r, v.length])),
  checks,
  fails,
  failures: bad.slice(0, 60),
}, null, 2))
process.exit(fails === 0 ? 0 : 1)

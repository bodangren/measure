// Task 1.2: the mod host of the shell-write proof: the link check, and a PowerShell-free Bash call.
import { describe, expect, test } from 'claude-code/testing'
import { ROOT, START, realFiles, world } from './world'

const GUARD_PLAN = `${ROOT}/measure/tracks/measure_guard_20261004/plan.md`
const BENCH_PLAN = `${ROOT}/measure/tracks/agent_performance_benchmarking_20260527/plan.md`
const OUTSIDE = '/tmp/mcf5-outside'

const noTaskFiles = () => {
  const files: Record<string, string> = { ...realFiles(), [`${OUTSIDE}/.keep`]: '' }
  files[GUARD_PLAN] = (files[GUARD_PLAN] as string).replace('- [~] Task 1.4:', '- [x] Task 1.4:')
  files[BENCH_PLAN] = (files[BENCH_PLAN] as string).replace('- [~] Task 2.1:', '- [x] Task 2.1:')
  return files
}

describe('shell write proof: the mod host', () => {
  test('a symbolic link into the project keeps the refusal', async ($, on) => {
    const w = world(on, noTaskFiles())
    w.links[`${OUTSIDE}/lnk/x`] = `${ROOT}/src/x`
    await $.session.start(START)

    const linked = await $.tool.call({ tool: 'Bash', command: `cd ${OUTSIDE} && echo a > lnk/x` })
    expect(linked.deny ?? '').toContain('measure-guard')
    const plain = await $.tool.call({ tool: 'Bash', command: `cd ${OUTSIDE} && echo a > sub/x` })
    expect(plain.deny).toBeUndefined()
  })
})

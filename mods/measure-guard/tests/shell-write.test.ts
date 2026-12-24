// Task 1.2: shell write path reading (spec C2.1, C2.2, F8, F9, F10).
// Runs the adapter entry (Bash tool call through the guard) and asserts deny or pass.
import { describe, expect, test } from 'claude-code/testing'
import type { Engine } from 'claude-code/testing'
import type { ToolCallResult } from 'claude-code'
import { ROOT, START, realFiles, world } from './world'

const GUARD_PLAN = `${ROOT}/measure/tracks/measure_guard_20261004/plan.md`
const BENCH_PLAN = `${ROOT}/measure/tracks/agent_performance_benchmarking_20260527/plan.md`
const OUTSIDE = '/tmp/mcf5-outside'
const LOCKED = '/tmp/mcf5-locked'

/** Real files with no [~] task in any plan (track stays [~]). */
const noTaskFiles = () => {
  const files: Record<string, string> = { ...realFiles(), [`${ROOT}/src/a.ts`]: 'a' }
  files[GUARD_PLAN] = (files[GUARD_PLAN] as string).replace('- [~] Task 1.4:', '- [x] Task 1.4:')
  files[BENCH_PLAN] = (files[BENCH_PLAN] as string).replace('- [~] Task 2.1:', '- [x] Task 2.1:')
  // Make the outside folder exist in the world mock (fs.exists checks prefixes).
  files[`${OUTSIDE}/.keep`] = ''
  // LOCKED has no entry, so fs.exists returns false (models no-enter folder).
  return files
}

const denied = (ran: ToolCallResult): string | undefined =>
  ran.deny ?? (ran.isError === true ? ran.text : undefined)

const bash = ($: Engine, command: string) => $.tool.call({ tool: 'Bash', command })

const expectDenied = (ran: ToolCallResult, command: string): void => {
  const reason = denied(ran)
  expect(reason, `expected deny: ${command}`).toBeDefined()
  expect(String(reason ?? '')).toContain('measure-guard')
}

const expectAllowed = (ran: ToolCallResult, command: string): void => {
  expect(denied(ran), `expected allow: ${command}\n${denied(ran) ?? ''}`).toBeUndefined()
}

describe('shell write path reading (task 1.2)', () => {
  test('C2.1 commands pass (no false refusal)', async ($, on) => {
    world(on, noTaskFiles())
    await $.session.start(START)

    expectAllowed(await bash($, 'git merge --no-ff main -m "install mv cp tee"'), 'merge message')
    expectAllowed(await bash($, 'git commit -m "move files with cp and tee"'), 'commit message')
    expectAllowed(await bash($, "cat > /tmp/note.txt <<'EOF'\ncp a b\nEOF"), 'heredoc body')
    expectAllowed(await bash($, '# cp a b\ntrue'), 'comment')
    expectAllowed(await bash($, "cat > /tmp/note.txt <<'EOF'\n| tee x\nEOF"), 'heredoc tee')
    expectAllowed(await bash($, `cd ${OUTSIDE} && echo a > out.txt`), 'cd outside')
    expectAllowed(await bash($, `W=${OUTSIDE}; echo a > "$W/f"`), 'assignment outside')
    expectAllowed(await bash($, 'echo a | tee ~/.cache/x.log'), 'tilde tee')
    expectAllowed(await bash($, './bin/install-measure-skill --check'), 'installer --check')
  })

  test('C2.2 commands stay refused', async ($, on) => {
    world(on, noTaskFiles())
    await $.session.start(START)
    const root = ROOT

    expectDenied(await bash($, 'echo a > src/x'), 'redirect src')
    expectDenied(await bash($, 'cp a src/x'), 'cp src')
    expectDenied(await bash($, 'cp a "src/b c"'), 'cp quoted')
    expectDenied(await bash($, 'bash -c "true; cp a src/x"'), 'bash -c')
    expectDenied(await bash($, 'echo "$(cp a src/x)"'), 'command subst')
    expectDenied(await bash($, "bash <<'SH'\ncp a src/x\nSH"), 'bash heredoc')
    expectDenied(await bash($, `cd ${root}/src && echo a > x`), 'cd inside root')
    expectDenied(await bash($, '(cd /tmp && ls); echo a > src/x'), 'subshell cd')
    expectDenied(await bash($, 'cd /nonexistent; echo a > src/x'), 'cd nonexistent ;')
    expectDenied(await bash($, 'cd /nonexistent && true; echo a > src/x'), 'cd nonexistent &&')
    expectDenied(await bash($, 'cd /tmp | cat; echo a > src/x'), 'cd pipe')
    expectDenied(await bash($, 'cd /tmp && true & echo a > src/x'), 'cd background')
    expectDenied(await bash($, 'W=/tmp echo a > "$W/src/x"'), 'env assignment')
    expectDenied(await bash($, `W=/tmp; W=${root}; echo a > "$W/src/x"`), 'reassigned var')
    expectDenied(await bash($, `R=${root}; echo a > "$R/src/x"`), 'root var')
    expectDenied(await bash($, 'echo a > "$PWD/src/x"'), 'PWD')
    expectDenied(await bash($, 'git push origin main > "$LOG" 2>&1'), 'unknown LOG')
    expectDenied(await bash($, 'echo a > "$HOME/.config/opencode/x"'), 'HOME config')
    expectDenied(await bash($, 'echo a | tee ~/.config/x'), 'tilde config')
  })

  test('F8: command substitution in commit message stays refused', async ($, on) => {
    world(on, noTaskFiles())
    await $.session.start(START)
    expectDenied(await bash($, "git commit -m \"$(cat <<'EOF'\ninstall -m 644 a src/x\nEOF\n)\""), 'F8')
  })

  test('F9: dot-source, env -C, and no-enter cd stay refused', async ($, on) => {
    world(on, noTaskFiles())
    await $.session.start(START)
    expectDenied(await bash($, ". /dev/stdin <<'SH'\ncp a src/x\nSH"), 'dot source')
    expectDenied(await bash($, `cd /tmp && env -C ${ROOT} cp a src/x`), 'env -C')
    // LOCKED has no entry in the world files, so fs.exists returns false.
    expectDenied(await bash($, `cd ${LOCKED} && true; echo a > src/x`), 'locked cd')
  })

  test('F10: one apostrophe in text does not swallow a real write', async ($, on) => {
    world(on, noTaskFiles())
    await $.session.start(START)
    expectDenied(await bash($, "# don't do this\ncp a src/x"), 'apostrophe comment')
    expectDenied(await bash($, "cat > /tmp/note.txt <<'EOF'\nit's fine\nEOF\ncp a src/x"), 'apostrophe heredoc')
  })
})

// Task 1.2: shell write path reading (spec C2.1, C2.2, F8, F9, F10).
// Runs the adapter entry (onToolBefore) and asserts a deny or a pass.
import { describe, expect, test } from 'bun:test'
import { chmodSync, mkdirSync, mkdtempSync, readFileSync, writeFileSync } from 'node:fs'
import { tmpdir } from 'node:os'
import { join } from 'node:path'
import type { ToolBeforeEvent } from '../src/hooks/types'
import { makeGuard, tempProject, withMeasure } from './fake'

const TRACK = 'opencode_plugin_20261021'

const bash = (command: string, id = 'call_1'): ToolBeforeEvent => ({
  tool: 'bash',
  sessionID: 'ses_1',
  agent: 'build',
  messageID: 'msg_1',
  id,
  input: { command },
})

const noTask = (root: string): void => {
  const plan = join(root, 'measure/tracks', TRACK, 'plan.md')
  writeFileSync(plan, readFileSync(plan, 'utf8').replace('- [~] Task', '- [ ] Task'))
}

const setup = async (): Promise<{ root: string; outside: string; guard: ReturnType<typeof makeGuard> }> => {
  const root = await withMeasure(await tempProject())
  noTask(root)
  const outside = mkdtempSync(join(tmpdir(), 'mcf5-outside-'))
  return { root, outside, guard: makeGuard(root) }
}

const denied = async (guard: ReturnType<typeof makeGuard>, command: string): Promise<void> => {
  await expect(guard.onToolBefore(bash(command, command))).rejects.toThrow(/measure-guard/)
}

const allowed = async (guard: ReturnType<typeof makeGuard>, command: string): Promise<void> => {
  await expect(guard.onToolBefore(bash(command, command))).resolves.toBeUndefined()
}

describe('shell write path reading (task 1.2)', () => {
  test('C2.1: quoted commit/merge message with command words passes', async () => {
    const { guard } = await setup()
    await allowed(guard, 'git merge --no-ff main -m "install mv cp tee"')
    await allowed(guard, 'git commit -m "move files with cp and tee"')
  })

  test('C2.1: heredoc body or comment with command words passes', async () => {
    const { guard } = await setup()
    await allowed(guard, "cat > /tmp/note.txt <<'EOF'\ncp a b\nEOF")
    await allowed(guard, '# cp a b\ntrue')
    await allowed(guard, "cat > /tmp/note.txt <<'EOF'\n| tee x\nEOF")
  })

  test('C2.1: cd to existing outside folder makes relative redirect pass', async () => {
    const { outside, guard } = await setup()
    await allowed(guard, `cd ${outside} && echo a > out.txt`)
  })

  test('C2.1: literal assignment to outside folder makes variable redirect pass', async () => {
    const { outside, guard } = await setup()
    await allowed(guard, `W=${outside}; echo a > "$W/f"`)
  })

  test('C2.1: tilde home cache tee passes', async () => {
    const { guard } = await setup()
    await allowed(guard, 'echo a | tee ~/.cache/x.log')
  })

  test('C2.1: installer --check passes', async () => {
    const { guard } = await setup()
    await allowed(guard, './bin/install-measure-skill --check')
  })

  test('C2.2 commands stay refused', async () => {
    const { root, guard } = await setup()
    await denied(guard, 'echo a > src/x')
    await denied(guard, 'cp a src/x')
    await denied(guard, 'cp a "src/b c"')
    await denied(guard, 'bash -c "true; cp a src/x"')
    await denied(guard, 'echo "$(cp a src/x)"')
    await denied(guard, "bash <<'SH'\ncp a src/x\nSH")
    await denied(guard, `cd ${root}/src && echo a > x`)
    await denied(guard, '(cd /tmp && ls); echo a > src/x')
    await denied(guard, 'cd /nonexistent; echo a > src/x')
    await denied(guard, 'cd /nonexistent && true; echo a > src/x')
    await denied(guard, 'cd /tmp | cat; echo a > src/x')
    await denied(guard, 'cd /tmp && true & echo a > src/x')
    await denied(guard, 'W=/tmp echo a > "$W/src/x"')
    await denied(guard, `W=/tmp; W=${root}; echo a > "$W/src/x"`)
    await denied(guard, `R=${root}; echo a > "$R/src/x"`)
    await denied(guard, 'echo a > "$PWD/src/x"')
    await denied(guard, 'git push origin main > "$LOG" 2>&1')
    await denied(guard, 'echo a > "$HOME/.config/opencode/x"')
    await denied(guard, 'echo a | tee ~/.config/x')
  })

  test('F8: command substitution in commit message stays refused', async () => {
    const { guard } = await setup()
    await denied(guard, "git commit -m \"$(cat <<'EOF'\ninstall -m 644 a src/x\nEOF\n)\"")
  })

  test('F9: dot-source, env -C, and no-enter cd stay refused', async () => {
    const { root, guard } = await setup()
    // . /dev/stdin with a heredoc holding cp a src/x
    await denied(guard, ". /dev/stdin <<'SH'\ncp a src/x\nSH")
    // cd /tmp && env -C <root> cp a src/x
    await denied(guard, `cd /tmp && env -C ${root} cp a src/x`)
    // cd into a folder with no enter permission, then && true; echo a > src/x
    const locked = mkdtempSync(join(tmpdir(), 'mcf5-locked-'))
    chmodSync(locked, 0o000)
    try {
      await denied(guard, `cd ${locked} && true; echo a > src/x`)
    } finally {
      chmodSync(locked, 0o700)
    }
  })

  test('F10: one apostrophe in text does not swallow a real write', async () => {
    const { guard } = await setup()
    // comment with one apostrophe, then cp a src/x on the next line
    await denied(guard, "# don't do this\ncp a src/x")
    // heredoc body with one apostrophe, then cp a src/x on the next line
    await denied(guard, "cat > /tmp/note.txt <<'EOF'\nit's fine\nEOF\ncp a src/x")
  })
})

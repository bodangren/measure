// Task 1.2: the holes that the Green pass found in its own shell reading, and closed.
// Each command in the refused lists is refused by the raw reader, and real bash writes src/.
import { describe, expect, test } from 'bun:test'
import { mkdirSync, mkdtempSync, readFileSync, symlinkSync, writeFileSync } from 'node:fs'
import { tmpdir } from 'node:os'
import { join } from 'node:path'
import type { ToolBeforeEvent } from '../src/hooks/types'
import { makeGuard, tempProject, withMeasure } from './fake'

const TRACK = 'opencode_plugin_20261021'

const bash = (command: string): ToolBeforeEvent => ({
  tool: 'bash',
  sessionID: 'ses_1',
  agent: 'build',
  messageID: 'msg_1',
  id: command,
  input: { command },
})

const project = async (): Promise<string> => {
  const root = await withMeasure(await tempProject())
  const plan = join(root, 'measure/tracks', TRACK, 'plan.md')
  writeFileSync(plan, readFileSync(plan, 'utf8').replace('- [~] Task', '- [ ] Task'))
  mkdirSync(join(root, 'src'), { recursive: true })
  return root
}

const setup = async () => {
  const root = await project()
  const out = mkdtempSync(join(tmpdir(), 'mcf5-proof-'))
  symlinkSync(join(root, 'src'), join(out, 'lnk'))
  symlinkSync(join(root, 'src/new'), join(out, 'dangling'))
  return { root, out, guard: makeGuard(root) }
}

const refused = async (guard: ReturnType<typeof makeGuard>, commands: readonly string[]): Promise<void> => {
  for (const command of commands) {
    await expect(guard.onToolBefore(bash(command)), command).rejects.toThrow(/measure-guard/)
  }
}

describe('shell write proof: closed holes', () => {
  test('text that a shell or a variable runs stays refused', async () => {
    const { guard } = await setup()
    await refused(guard, [
      "command . /dev/stdin <<'E'\ncp a src/x\nE",
      "builtin . /dev/stdin <<'E'\ncp a src/x\nE",
      "PS4='$(cp a src/x)'; set -x; true",
      "shopt -s expand_aliases; BASH_ALIASES[g]=' cp a src/x'\ng",
      "c=' cp a src/x'; $c",
      "c=' cp a src/x'; find . -maxdepth 0 -exec $c \\;",
      "a[x<<y ]=1\ncp a src/x\ny",
    ])
  })

  test('a quote, a comment, or a heredoc does not hide a later write', async () => {
    const { guard } = await setup()
    await refused(guard, [
      'echo a\\\n#; cp a src/x',
      'echo \\ #; cp a src/x',
      "echo ''#; cp a src/x",
      "cat <<E > /dev/null\nfoo\\\nE\n'\nE\ncp a src/x\necho '",
      "cat <<E | cat\n'\nE\ncp a src/x",
    ])
  })

  test('a path through a symbolic link into the project stays refused', async () => {
    const { out, guard } = await setup()
    await refused(guard, [
      `cd ${out}/lnk && echo a > x`,
      `cd ${out} && echo a > lnk/x`,
      `cd ${out} && echo a > dangling`,
      `W=${out}/lnk; echo a > $W/x`,
    ])
  })

  test('a link that the same command makes stays refused', async () => {
    const { root, out, guard } = await setup()
    await refused(guard, [
      `cd ${out} && ln -s ${root} l && echo a > l/src/x`,
      `cd ${out} && cp -s ${root}/src/a y && echo a > y`,
    ])
  })

  test('a split name, a special name, and another folder stay refused', async () => {
    const { root, out, guard } = await setup()
    await refused(guard, [
      `WW=${out}; read 'W''W' <<<${root}; echo a > $WW/src/x`,
      `read "HO""ME" <<<${root}; echo a > $HOME/src/x`,
      `read HO\\ME <<<${root}; echo a > ~/src/x`,
      `UID=${out} && cd ${out} && true; echo a > src/x`,
      `cd ${out} && git -C ${root} mv a src/x`,
      `cd ${out} && find ${root} -maxdepth 0 -execdir cp a src/x \\;`,
      `cd ${out} && cp a ${root}/src/x > log`,
      `cd ${out} && cp -vt ${root}/src a`,
      `cd ${out} && mv ${root}/src/a b`,
      `cd ${root}/measure && git commit -m 'a cp b' && echo a > ../src/x`,
    ])
  })

  test('a root that is reached through a link does not open the proof', async () => {
    const root = await project()
    const alias = join(mkdtempSync(join(tmpdir(), 'mcf5-alias-')), 'root')
    symlinkSync(root, alias)
    await refused(makeGuard(alias), [`cd ${root}/src && echo a > x`])
  })

  test('safe commands pass', async () => {
    const { out, guard } = await setup()
    for (const command of [
      `cd ${out} && git commit -m 'cp' ; echo a > log`,
      "git commit -m 'move\n  cp files' && git push origin main 2>&1",
      `W=${out} && mv $W/a $W/b`,
    ]) {
      await expect(guard.onToolBefore(bash(command)), command).resolves.toBeUndefined()
    }
  })
})

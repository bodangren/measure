// Task 1.2: the DSH host of the shell-write proof. The folder and link checks run on the real disk.
import test from 'node:test'
import assert from 'node:assert/strict'
import { chmodSync, mkdirSync, mkdtempSync, realpathSync, symlinkSync } from 'node:fs'
import { tmpdir } from 'node:os'
import { join } from 'node:path'

import { makeIo } from '../src/snapshot.js'
import { shellProven } from '../src/core/guards.ts'

const temp = () => realpathSync(mkdtempSync(join(tmpdir(), 'mcf5-dsh-')))

const project = () => {
  const root = temp()
  mkdirSync(join(root, 'src'))
  return root
}

/** True when every write passes, where only paths under `root` are refused. */
const proven = (command, root) => {
  const io = makeIo({})
  return shellProven(command, root, { home: temp(), enterable: io.enterable, physical: io.physical }, async target =>
    target.startsWith('/') && !target.startsWith(`${root}/`),
  )
}

test('a real folder outside the root proves a relative write', async () => {
  assert.equal(await proven(`cd ${temp()} && echo a > out.txt`, project()), true)
})

test('a missing folder, and a folder with no enter permission, prove nothing', async t => {
  const root = project()
  const out = temp()
  assert.equal(await proven(`cd ${out}/none && echo a > out.txt`, root), false)
  if (process.getuid?.() === 0) return t.skip('root enters every folder')
  const locked = temp()
  chmodSync(locked, 0o000)
  try {
    assert.equal(await proven(`cd ${locked} && true; echo a > src/x`, root), false)
  } finally {
    chmodSync(locked, 0o700)
  }
})

test('a symbolic link into the root proves nothing', async () => {
  const root = project()
  const out = temp()
  symlinkSync(join(root, 'src'), join(out, 'lnk'))
  symlinkSync(join(root, 'src/new'), join(out, 'dangling'))
  for (const command of [`cd ${out}/lnk && echo a > x`, `cd ${out} && echo a > lnk/x`, `cd ${out} && echo a > dangling`]) {
    assert.equal(await proven(command, root), false, command)
  }
})

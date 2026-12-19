// Throwaway script for Task 1.5 (UX browser review, run 12526). Run with bun.
// It loads the live board of reading-advantage-monorepo through the real
// loader with a file-system host, writes the board as real.json, and bundles
// preview/preview.ts with real.json in place of mockup/fixtures.json.
// The output goes to the private folder, so real titles stay out of the repo.
import { promises as fs } from 'node:fs'
import { build } from '/home/daniebo/Desktop/measure/extensions/measure-status/node_modules/esbuild/lib/main.js'
import { limiter, loadRepo, type BoardHost } from '/home/daniebo/Desktop/measure/extensions/measure-status/src/load'
import { nextReady } from '/home/daniebo/Desktop/measure/extensions/measure-status/src/board'

const EXT = '/home/daniebo/Desktop/measure/extensions/measure-status'
const OUT = '/home/daniebo/.local/share/measure-board-private/preview-next-ready'
const REPO = { id: 'reading-advantage-monorepo', path: '/home/daniebo/Desktop/reading-advantage-monorepo' }

const host: BoardHost = {
  async readFile(path) {
    try {
      return { content: await fs.readFile(path, 'utf8') }
    } catch (error) {
      const code = (error as { code?: string }).code === 'ENOENT' ? 'NOT_FOUND' : 'IO'
      throw Object.assign(new Error(String(error)), { code })
    }
  },
  async stat(path) {
    try {
      const info = await fs.stat(path)
      return { kind: info.isDirectory() ? 'directory' : 'file', size: info.size, mtime: info.mtimeMs }
    } catch {
      return { kind: 'missing', size: 0, mtime: 0 }
    }
  },
  async listDir(path) {
    try {
      const entries = await fs.readdir(path, { withFileTypes: true })
      return { entries: entries.map(entry => ({ name: entry.name, kind: entry.isDirectory() ? 'directory' : 'file' })) }
    } catch (error) {
      const code = (error as { code?: string }).code === 'ENOENT' ? 'NOT_FOUND' : 'IO'
      throw Object.assign(new Error(String(error)), { code })
    }
  },
}

const state = await loadRepo(host, REPO, limiter(8))
if (state.status !== 'ready') throw new Error(`repo not ready: ${JSON.stringify(state)}`)
const capturedAt = Date.now()
await fs.mkdir(OUT, { recursive: true })
const real = { capturedAt, repos: [{ repo: REPO.id, cards: state.board.cards }] }
await fs.writeFile(`${OUT}/real.json`, JSON.stringify(real))

const ready = nextReady(state.board)
const expectedLine = ready === null ? 'Next ready: none' : `Next ready: ${ready.title} · ${ready.taskText ?? ''}`
await fs.writeFile(`${OUT}/expected-line.txt`, expectedLine + '\n')
console.log('cards', state.board.cards.length, 'capturedAt', capturedAt)
console.log('loader nextReady ->', JSON.stringify({ title: ready?.title, state: ready?.state, taskText: ready?.taskText }))

await build({
  entryPoints: [`${EXT}/preview/preview.ts`],
  bundle: true,
  format: 'iife',
  platform: 'browser',
  outfile: `${OUT}/preview.js`,
  logLevel: 'warning',
  plugins: [
    {
      name: 'real-fixtures',
      setup(b) {
        b.onResolve({ filter: /mockup\/fixtures\.json$/ }, () => ({ path: `${OUT}/real.json` }))
      },
    },
  ],
})
await fs.copyFile(`${EXT}/preview/preview.html`, `${OUT}/preview.html`)
console.log('wrote', OUT)

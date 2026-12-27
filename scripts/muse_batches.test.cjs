const test = require('node:test')
const assert = require('node:assert/strict')
const fs = require('node:fs')
const path = require('node:path')
const os = require('node:os')
const capture = require('./muse_batches.cjs')

test('a later empty batch fails without discarding the first upload', async () => {
  const cwd = process.cwd()
  const tmp = fs.mkdtempSync(path.join(os.tmpdir(), 'handbook-'))
  try {
    process.chdir(tmp)
    fs.mkdirSync('scripts')
    for (const name of ['compress_screenshots.py', 'handbuch_screenshot_qc.py']) fs.writeFileSync('scripts/' + name, '')
    const uploads = []
    const client = { uploadArtifact: async (name, files) => uploads.push(files.filter(f => f.endsWith('.webp')).length) }
    const core = { summary: { addRaw: () => ({ write: async () => {} }) }, error: () => {} }
    const mock = (cmd, args, opts) => {
      if (cmd !== 'pnpm') return
      const offset = Number(opts.env.MUSE_OFFSET)
      const dir = 'muse-output/' + offset
      const root = dir + '/docs/benutzerhandbuch'
      fs.mkdirSync(root + '/img', { recursive: true })
      fs.writeFileSync(dir + '/count.txt', '7')
      const entries = []
      if (!offset) {
        for (let i = 0; i < 5; i++) {
          fs.writeFileSync(root + '/img/' + i + '.webp', 'test')
          entries.push({ slug: String(i), status: 'ok', imageQc: { ok: true } })
        }
      }
      fs.writeFileSync(root + '/screenshot-manifest.json', JSON.stringify({ entries }))
    }
    await assert.rejects(capture(client, core, mock), /Bildprüfung/)
    assert.deepEqual(uploads, [5])
  } finally {
    process.chdir(cwd)
    fs.rmSync(tmp, { recursive: true, force: true })
  }
})

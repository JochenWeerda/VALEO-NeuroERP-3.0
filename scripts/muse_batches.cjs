const fs = require('node:fs')
const path = require('node:path')
const { execFileSync } = require('node:child_process')

module.exports = async function capture(client, core, exec = execFileSync) {
  const env = { ...process.env }
  for (const key of Object.keys(env)) {
    if (key.startsWith('ACTIONS_') || key === 'GITHUB_TOKEN' || key === 'INPUT_GITHUB-TOKEN') delete env[key]
  }
  let total
  let failed = false
  for (let offset = 0; total === undefined || offset < total; offset += 5) {
    const output = path.resolve('muse-output', String(offset))
    if (fs.existsSync(output)) throw Error('Ausgabeverzeichnis bereits vorhanden')
    const root = path.join(output, 'docs/benutzerhandbuch')
    try {
      exec('pnpm', ['run', 'handbuch:screenshots', '--retries=0', '--trace=off'], {
        cwd: 'packages/frontend-web', stdio: 'inherit', env: { ...env, MUSE_OFFSET: String(offset) },
        timeout: 900000, killSignal: 'SIGKILL',
      })
    } catch {
      failed = true
      core.error('Aufnahme fehlgeschlagen bei Startwert ' + offset)
    }
    const count = fs.readFileSync(path.join(output, 'count.txt'), 'utf8')
    if (!/^\d+$/.test(count) || !Number.isSafeInteger(Number(count))) throw Error('Ungültige Routenzahl')
    total ??= Number(count)
    if (Number(count) !== total) throw Error('Auswahl während der Aufnahme verändert')
    if (!total) {
      if (env.HANDBUCH_SLUGS?.trim() || failed) throw Error('Keine Aufnahme für diese Auswahl')
      await core.summary.addRaw('Keine fehlenden Masken.').write()
      return
    }
    fs.mkdirSync(path.join(output, 'scripts'), { recursive: true })
    fs.mkdirSync(path.join(root, 'img'), { recursive: true })
    for (const file of ['handbuch_screenshot_qc.py', 'compress_screenshots.py']) {
      fs.copyFileSync('scripts/' + file, path.join(output, 'scripts', file))
    }
    const python = (...args) => exec('python', args, { cwd: output, stdio: 'inherit', env })
    python('scripts/handbuch_screenshot_qc.py', 'process')
    python('scripts/compress_screenshots.py', 'docs/benutzerhandbuch/img')
    python('scripts/handbuch_screenshot_qc.py', 'review-html')
    const manifest = path.join(root, 'screenshot-manifest.json')
    const { entries } = JSON.parse(fs.readFileSync(manifest, 'utf8'))
    const images = new Set()
    for (const entry of entries) {
      if (!/^[a-z0-9_-]+$/.test(entry.slug)) throw Error('Ungültiger Bildname')
      const file = path.join(root, 'img', entry.slug + '.webp')
      if (entry.status === 'ok' && entry.imageQc?.ok && fs.existsSync(file) && fs.statSync(file).size) images.add(file)
    }
    const expected = Math.min(5, total - offset)
    const report = 'Routen ' + (offset + 1) + '–' + (offset + expected) + ' von ' + total +
      ' | WebP: ' + images.size + '/' + expected + ' | Freigegeben: ' +
      entries.filter(e => e.approval === 'approved' && e.status === 'ok').length
    console.log(report)
    await core.summary.addRaw(report + '\n\n').write()
    if (images.size !== expected || entries.length !== expected) {
      failed = true
      core.error('Stapel unvollständig bei Startwert ' + offset)
    }
    if (!images.size) continue
    const summary = path.join(root, 'laufbericht.txt')
    fs.writeFileSync(summary, report + '\n')
    await client.uploadArtifact('muse-handbuch-' + env.GITHUB_RUN_ID + '-' + env.GITHUB_RUN_ATTEMPT + '-' + offset,
      [manifest, path.join(root, 'screenshot-review.html'), summary, ...images], root, { retentionDays: 7 })
  }
  if (failed) {
    // Teilfehler duerfen den propose-Job nicht blockieren: Er laeuft nur bei
    // Erfolg und wuerde sonst auch die freigegebenen Bilder verwerfen.
    // Unvollstaendige Masken bleiben pending und werden beim naechsten
    // Lauf erneut aufgenommen.
    core.error('Aufnahme oder Bildprüfung teilweise fehlgeschlagen - freigegebene Bilder werden trotzdem vorgeschlagen')
    await core.summary.addRaw('Teilweise fehlgeschlagen: freigegebene Bilder werden vorgeschlagen, fehlende Masken bleiben offen.\n').write()
  }
}

// Run from packages/frontend-web with Playwright Chromium installed.
import assert from 'node:assert/strict'
import { resolve } from 'node:path'
import { chromium } from '@playwright/test'
import { build } from 'vite'

const result = await build({
  configFile: false, publicDir: false,
  resolve: { alias: { '@': resolve('src') } },
  esbuild: { jsx: 'automatic' },
  plugins: [{
    name: 'poi-preview-test',
    resolveId(id) { return id === 'poi-entry' ? id : null },
    load(id) {
      if (id === 'poi-entry') return `
        import {createElement} from 'react'
        import {createRoot} from 'react-dom/client'
        import {LaunchpadBoard} from '@/components/navigation/LaunchpadBoard'
        import {MemoryRouter} from '@/app/routing/test-router'
        import {resolveLaunchpadSpaces} from '@/app/navigation/launchpad-spaces'
        const catalogSpaces = resolveLaunchpadSpaces([
          { id: 'aktivitaeten', label: 'Aktivitäten', path: '/crm/aktivitaeten' },
        ], 'de')
        createRoot(document.body).render(createElement(MemoryRouter, null,
          createElement(LaunchpadBoard, {
            catalogSpaces, spaceId: 'handel', pageBySpace: { handel: 'aussendienst' },
            onSpaceIdChange() {}, onPageBySpaceChange() {},
          })))
      `
    },
  }],
  build: { write: false, cssCodeSplit: false, rollupOptions: { input: 'poi-entry' } },
})
const assets = new Map(result.output.map(file => ['/' + file.fileName, file]))
const entry = result.output.find(file => file.isEntry)
const css = result.output.find(file => file.fileName.endsWith('.css'))
const browser = await chromium.launch({
  executablePath: process.env.CHROMIUM_PATH || undefined,
  args: ['--enable-unsafe-swiftshader'],
})
try {
  const proxy = process.env.POI_LIVE_TILE === '1' ? process.env.HTTPS_PROXY : undefined
  const page = await browser.newPage(proxy ? { proxy: { server: proxy } } : {})
  const errors = []
  page.on('pageerror', error => errors.push(error.message))
  // Explicit opt-in only. Limit external traffic to the first synthetic tile.
  const live = process.env.POI_LIVE_TILE === '1'
  let raster
  let tiles = 0
  await page.route('**/*', route => {
    const url = new URL(route.request().url())
    if (url.origin === 'https://tile.openstreetmap.org' && /^\/\d+\/\d+\/\d+\.png$/.test(url.pathname) && !url.search) {
      tiles++
      if (live && tiles === 1) {
        raster = route.fetch({ maxRedirects: 0, timeout: 15000 }).then(async response => {
          assert.equal(response.status(), 200)
          assert.match(response.headers()['content-type'], /^image\/png\b/)
          const body = await response.body()
          assert.equal(body.subarray(0, 8).toString('hex'), '89504e470d0a1a0a')
          assert.equal(body.readUInt32BE(16), 256)
          assert.equal(body.readUInt32BE(20), 256)
          await route.fulfill({ response, body })
        }).catch(async error => {
          errors.push(error.message)
          await route.abort()
        })
        return raster
      }
      return route.fulfill({ contentType: 'image/png', body: Buffer.from(
        'iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mNk+A8AAQUBAScY42YAAAAASUVORK5CYII=', 'base64') })
    }
    if (url.origin === 'http://localhost') {
      if (url.pathname === '/') return route.fulfill({ contentType: 'text/html',
        body: `<!doctype html><link rel="stylesheet" href="/${css.fileName}"><style>.h-80{height:320px}</style><body><script type="module" src="/${entry.fileName}"></script></body>` })
      const file = assets.get(url.pathname)
      if (file) return route.fulfill({ contentType: file === css ? 'text/css' : 'text/javascript', body: file.code ?? file.source })
    }
    errors.push('Unexpected request')
    return route.abort()
  })
  await page.goto('http://localhost/')
  await page.getByRole('link', { name: 'Info-Karte' }).waitFor()
  await page.getByRole('button', { name: 'POI-Karte' }).click()
  await page.getByRole('dialog', { name: /OpenStreetMap/ }).waitFor()
  const folder = x => `<Folder><name>A</name><Placemark><name>&lt;b&gt;Test ${x}&lt;/b&gt;</name><Point><coordinates>${x},53</coordinates></Point></Placemark></Folder>`
  await page.locator('input[type=file]').setInputFiles({ name: 'test.kml', mimeType: 'application/xml',
    buffer: Buffer.from(`<kml>${folder(7)}${folder(8)}</kml>`) })
  await page.getByText('OpenStreetMap laden').waitFor()
  assert.equal(tiles, 0)
  await page.getByText('OpenStreetMap laden').click()
  await page.locator('canvas').waitFor()
  await page.getByRole('checkbox').first().uncheck()
  await page.getByText(/1 sichtbar/).waitFor()
  async function checkPopup(expected) {
    const popup = page.locator('.maplibregl-popup-content')
    for (let attempt = 0; attempt < 20 && !await popup.count(); attempt++) {
      await page.locator('canvas').click()
      await popup.waitFor({ timeout: 300 }).catch(() => {})
    }
    await raster
    assert.deepEqual(errors, [])
    assert.ok(tiles > 0)
    assert.match(await popup.innerText(), expected)
  }
  await checkPopup(/A · <b>Test 8<\/b>/)

  // Hiding the last visible layer must also discard the open popup and map consent.
  await page.getByRole('button', { name: 'Alle Ebenen ausblenden' }).click()
  await page.getByText(/0 sichtbar/).waitFor()
  assert.equal(await page.locator('canvas, .maplibregl-popup-content, summary').count(), 0)
  assert.equal(await page.getByRole('checkbox', { checked: true }).count(), 0)
  const beforeRestore = tiles
  await page.getByRole('button', { name: 'Alle Ebenen einblenden' }).click()
  await page.getByText(/2 sichtbar/).waitFor()
  await page.getByText('OpenStreetMap laden').waitFor()
  assert.equal(await page.getByRole('checkbox', { checked: true }).count(), 2)
  assert.equal(await page.locator('summary').count(), 2)
  assert.equal(await page.locator('canvas').count(), 0)
  assert.equal(tiles, beforeRestore)
  await page.getByRole('checkbox').last().uncheck()
  await page.getByText('OpenStreetMap laden').click()
  await checkPopup(/A · <b>Test 7<\/b>/)

  // A malformed replacement must remove the old map and details before retry.
  await page.locator('input[type=file]').setInputFiles({
    name: 'broken.geojson', mimeType: 'application/geo+json', buffer: Buffer.from('{"features":'),
  })
  await page.getByText(/Datei nicht lesbar oder ungültig/).waitFor()
  assert.equal(await page.locator('canvas, .maplibregl-popup-content, summary').count(), 0)
  assert.equal(await page.getByText('OpenStreetMap laden').count(), 0)
  assert.equal(await page.getByRole('checkbox').count(), 0)
  assert.deepEqual(errors, [])

  const replacement = {
    type: 'FeatureCollection',
    features: [{
      type: 'Feature', geometry: { type: 'Point', coordinates: [0, 0] },
      properties: { name: 'Nullpunkt', layer: 'GeoJSON', description: '<i>Text</i>' },
    }],
  }
  await page.locator('input[type=file]').setInputFiles({
    name: 'test.geojson', mimeType: 'application/geo+json',
    buffer: Buffer.from(JSON.stringify(replacement)),
  })
  await page.locator('summary').filter({ hasText: 'Nullpunkt' }).waitFor()
  assert.equal(await page.locator('canvas').count(), 0)
  assert.equal(await page.locator('.maplibregl-popup-content').count(), 0)
  await page.getByText('OpenStreetMap laden').click()
  await checkPopup(/GeoJSON · Nullpunkt · <i>Text<\/i>/)
  assert.equal(await page.locator('.maplibregl-popup-content i').count(), 0)
  await page.getByText('Vorschau löschen').click()
  assert.equal(await page.locator('canvas').count(), 0)
  await page.keyboard.press('Escape')
  await page.getByRole('dialog').waitFor({ state: 'hidden' })
  console.log('POI WebGL OK')
} finally {
  await browser.close()
}

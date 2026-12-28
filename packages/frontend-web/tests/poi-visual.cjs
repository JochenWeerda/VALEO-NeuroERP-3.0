const { chromium, expect } = require('@playwright/test')
const path = require('node:path')
const assert = require('node:assert/strict')
const fs = require('node:fs')

async function audit() {
  const { createServer } = await import('vite')
  const root = path.resolve(__dirname, '..')
  const server = await createServer({
    root, configFile: false, envFile: false,
    resolve: { alias: { '@': path.join(root, 'src') } },
    esbuild: { jsx: 'automatic' },
    optimizeDeps: { include: ['react', 'react/jsx-runtime', 'react-dom/client', 'maplibre-gl'] },
    server: { host: '127.0.0.1', port: 5193, strictPort: true, hmr: false },
  })
  let browser
  try {
    await server.listen()
    browser = await chromium.launch()
    const html = await server.transformIndexHtml('/index.html', `<!doctype html>
      <html lang="de"><head><meta charset="utf-8"></head><body><main></main>
      <script type="module">
        import '/src/index.css'
        import React from 'react'
        import { createRoot } from 'react-dom/client'
        import { PoiPreview } from '/src/components/mask-builder/specialized/poi-preview.tsx'
        createRoot(document.querySelector('main')).render(React.createElement(PoiPreview))
      </script></body></html>`)
    fs.mkdirSync('poi-review', { recursive: true })
    for (const width of [390, 1366]) {
      const page = await browser.newPage({ viewport: { width, height: 800 }, serviceWorkers: 'block' })
      const blocked = []
      const origin = 'http://127.0.0.1:5193'
      await page.route('**/*', route => {
        const req = route.request()
        const url = new URL(req.url())
        if (url.origin !== origin || req.method() !== 'GET' || ['fetch', 'xhr'].includes(req.resourceType())) {
          blocked.push(req.resourceType())
          return route.abort()
        }
        if (url.pathname === '/') return route.fulfill({ contentType: 'text/html', body: html })
        return route.continue()
      })
      await page.goto(origin)
      const input = page.getByLabel('Kartendatei auswählen')
      const status = page.getByRole('status')
      const upload = (name, data) => input.setInputFiles({ name, mimeType: 'application/octet-stream', buffer: Buffer.from(data) })
      const button = name => page.getByRole('button', { name, exact: true })
      const details = '<b>Nur Text</b><img src="https://example.invalid/icon">'
      const sample = JSON.stringify({ type: 'FeatureCollection', features: Array.from({ length: 22 }, (_, i) => ({
        type: 'Feature', properties: { layer: i ? 'West' : 'Nord', name: 'Test ' + i, description: details },
        geometry: { type: 'Point', coordinates: [7, i === 21 ? 91 : 53] },
      })) })
      await upload('test.geojson', sample)
      await expect(status).toHaveText('21 gültig · 1 verworfen · 21 sichtbar')
      await expect(page.getByText('Eintrag 22 – Ungültige Koordinaten')).toBeVisible()
      const rows = page.locator('summary')
      await rows.first().click()
      await expect(page.locator('details p').nth(1)).toHaveText(details)
      await expect(page.locator('main img, main b, main iframe, main script, canvas')).toHaveCount(0)
      await expect(button('OpenStreetMap laden')).toBeVisible()
      await page.screenshot({ path: 'poi-review/details-' + width + '.png', fullPage: true })
      assert.ok(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth))
      await button('Weiter').click()
      await expect(rows).toHaveCount(1)
      await page.getByRole('checkbox', { name: /Nord/ }).uncheck()
      await expect(rows).toHaveCount(20)
      await button('Alle Ebenen ausblenden').click()
      await expect(rows).toHaveCount(0)
      await expect(button('OpenStreetMap laden')).toHaveCount(0)
      await button('Alle Ebenen einblenden').click()
      await expect(rows).toHaveCount(20)
      for (const [file, content, message] of [
        ['test.geojson.exe', sample, /auswählen/],
        ['leer.kml', '', /ungültig/],
        ['kaputt.geojson', '{', /ungültig/],
        ['link.kml', '<kml><NetworkLink/></kml>', /ungültig/],
      ]) {
        await upload(file, content)
        await expect(status).toHaveText(message)
        await expect(rows).toHaveCount(0)
      }
      await upload('punkte.kml', '<kml><Placemark><name>Testpunkt</name><Point><coordinates>7,53</coordinates></Point></Placemark></kml>')
      await expect(status).toHaveText('1 gültig · 0 verworfen · 1 sichtbar')
      await button('Vorschau löschen').click()
      await expect(rows).toHaveCount(0)
      assert.deepEqual(blocked, [])
      await page.close()
    }
  } finally {
    await browser?.close()
    await server.close()
  }
}
audit().catch(error => { console.error(error); process.exitCode = 1 })

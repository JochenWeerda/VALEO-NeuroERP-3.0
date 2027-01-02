import { test, expect } from '../../fixtures/testSetup'

const tileUrl = /^https:\/\/tile\.openstreetmap\.org\//
const tilePng = Buffer.from(
  'iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAIAAACQd1PeAAAADElEQVR4nGN49u4jAAWDAsa1Y0vbAAAAAElFTkSuQmCC',
  'base64',
)

const kml = `<kml xmlns="http://www.opengis.net/kml/2.2"><Document>
  <Folder><name>Nord</name><Placemark><name>Synthetischer Punkt Nord</name>
    <description><![CDATA[<b>Nur Text</b>]]></description>
    <Point><coordinates>7,53</coordinates></Point></Placemark></Folder>
  <Folder><name>West</name><Placemark><name>Synthetischer Punkt West</name>
    <Point><coordinates>7.1,53</coordinates></Point></Placemark></Folder>
</Document></kml>`

for (const { width, format } of [390, 1366].flatMap(width =>
  ['geojson', 'kml'].map(format => ({ width, format })),
)) {
  test(`CRM Info-Karte ${format} lädt Kartenkacheln erst nach Zustimmung bei ${width}px @smoke`, async ({ adminPage }) => {
    await adminPage.setViewportSize({ width, height: 800 })
    const tileRequests: Array<{ method: string; url: string }> = []
    // GeoJSON prüft den Wiederanlauf, KML weiterhin den direkten Erfolgsfall.
    let unavailable = format === 'geojson'
    // Die Anwendung bleibt unverändert. Der Testbrowser hält Kachelanfragen lokal.
    await adminPage.route(tileUrl, async route => {
      const request = route.request()
      tileRequests.push({ method: request.method(), url: request.url() })
      if (unavailable) {
        await route.fulfill({
          status: 503,
          headers: { 'Access-Control-Allow-Origin': '*', 'Cache-Control': 'no-store' },
          body: 'Test: Kacheln nicht verfügbar',
        })
        return
      }
      await route.fulfill({
        contentType: 'image/png',
        headers: { 'Access-Control-Allow-Origin': '*' },
        body: tilePng,
      })
    })

    await adminPage.goto('/')
    const launcher = adminPage.getByTestId('launchpad-overview')
    await launcher.getByLabel('Apps und Masken suchen').fill('Info-Karte')
    const crm = launcher.getByRole('region', { name: /CRM & Außendienst/ })
    await expect(crm.getByRole('link', { name: 'Info-Karte', exact: true })).toHaveAttribute('target', '_blank')
    const open = crm.getByRole('button', { name: 'POI-Karte', exact: true })
    await open.click()
    const dialog = adminPage.getByRole('dialog', { name: 'Info-Karte · OpenStreetMap' })
    const input = dialog.getByLabel('Kartendatei auswählen')
    if (format === 'kml') {
      const file = { name: 'crm-test.kml', mimeType: 'application/vnd.google-earth.kml+xml' }
      const external = '<kml><NetworkLink><Link><href>https://example.invalid/map</href></Link></NetworkLink></kml>'
      let requested = false
      await adminPage.route('https://example.invalid/**', route => {
        requested = true
        return route.abort()
      })
      await input.setInputFiles({ ...file, buffer: Buffer.from(external) })
      await expect(dialog.getByRole('status')).toContainText('Datei nicht lesbar oder ungültig')
      await expect(dialog.getByRole('button', { name: 'OpenStreetMap laden' })).toHaveCount(0)
      await input.setInputFiles({ ...file, buffer: Buffer.from(kml) })
      await expect(dialog.getByRole('status')).toContainText('2 gültig')
      expect(requested).toBe(false)
    } else {
      await input.setInputFiles({
        name: 'crm-test.geojson',
        mimeType: 'application/geo+json',
        buffer: Buffer.from(JSON.stringify({
          type: 'FeatureCollection',
          features: ['Nord', 'West'].map((layer, index) => ({
            type: 'Feature',
            geometry: { type: 'Point', coordinates: [7 + index / 10, 53] },
            properties: { layer, name: 'Synthetischer Punkt ' + layer, description: '<b>Nur Text</b>' },
          })),
        })),
      })
    }
    await expect(dialog.getByRole('status')).toHaveText('2 gültig · 0 verworfen · 2 sichtbar')
    await dialog.getByRole('checkbox', { name: /West/ }).uncheck()
    await expect(dialog.getByRole('status')).toHaveText('2 gültig · 0 verworfen · 1 sichtbar')
    await expect(dialog.getByLabel('Karte der sichtbaren Punkte')).toHaveCount(0)
    expect(tileRequests).toHaveLength(0)

    await dialog.getByRole('button', { name: 'OpenStreetMap laden', exact: true }).click()
    await expect(dialog.getByLabel('Karte der sichtbaren Punkte').locator('canvas')).toBeVisible()
    await expect.poll(() => tileRequests.length, { timeout: 15_000 }).toBeGreaterThan(0)
    if (unavailable) {
      const warning = dialog.getByRole('alert').filter({ hasText: 'Karte nicht vollständig geladen' })
      await expect(warning).toBeVisible({ timeout: 15_000 })
      await expect(dialog.getByRole('status')).toHaveText('2 gültig · 0 verworfen · 1 sichtbar')
      await expect(dialog.getByRole('checkbox', { name: /West/ })).not.toBeChecked()
      const original = await dialog.getByLabel('Karte der sichtbaren Punkte').locator('canvas').elementHandle()
      const previousRequests = tileRequests.length
      unavailable = false
      await dialog.getByRole('button', { name: 'Karte erneut laden', exact: true }).click()
      await expect.poll(() => original.evaluate(el => el.isConnected)).toBe(false)
      await original.dispose()
      await expect.poll(() => tileRequests.length, { timeout: 15_000 }).toBeGreaterThan(previousRequests)
      await expect(warning).toHaveCount(0)
      await expect(dialog.getByRole('checkbox', { name: /West/ })).not.toBeChecked()
    }
    // Ein einzelner Punkt liegt nach fitBounds mittig. Kachelanfragen allein
    // belegen noch nicht, dass die interaktive Ebene bereits geladen ist.
    const map = dialog.getByLabel('Karte der sichtbaren Punkte')
    const canvas = map.locator('canvas')
    const popup = map.locator('.maplibregl-popup-content')
    await canvas.scrollIntoViewIfNeeded()
    await expect(async () => {
      if (!(await popup.isVisible())) await canvas.click({ timeout: 1500 })
      await expect(popup).toBeVisible({ timeout: 500 })
    }).toPass({ timeout: 10_000 })
    await expect(popup).toContainText('Synthetischer Punkt Nord')
    await expect(popup).toContainText('<b>Nur Text</b>')
    await expect(popup).toBeInViewport({ ratio: 1 })
    const closePopup = popup.locator(".maplibregl-popup-close-button")
    await expect(closePopup).toBeInViewport({ ratio: 1 })
    await expect(popup.locator('b, img, iframe, script')).toHaveCount(0)
    expect(await dialog.evaluate(el => el.scrollWidth <= el.clientWidth)).toBe(true)
    await map.screenshot({ path: `playwright-tests/artifacts/poi-map-${width}${format === 'kml' ? '-kml' : ''}.png` })
    await closePopup.click()
    await expect(popup).toHaveCount(0)
    await expect(canvas).toBeVisible()
    expect(tileRequests.every(({ method, url }) =>
      method === 'GET' && /^https:\/\/tile\.openstreetmap\.org\/\d+\/\d+\/\d+\.png$/.test(url),
    )).toBe(true)

    if (format === 'kml') {
      // The new file must not inherit consent, even with an identical filename.
      const replacement = kml.replace('Punkt Nord', 'Ersatzpunkt').replace('7,53', '9,51')
      await input.setInputFiles({
        name: 'crm-test.kml', mimeType: 'application/vnd.google-earth.kml+xml',
        buffer: Buffer.from(replacement),
      })
      await expect(dialog.getByRole('status')).toHaveText('2 gültig · 0 verworfen · 2 sichtbar')
      await expect(dialog.getByRole('button', { name: 'OpenStreetMap laden', exact: true })).toBeVisible()
      await expect(dialog.getByText('Synthetischer Punkt Nord', { exact: false })).toHaveCount(0)
    } else {
      await dialog.getByRole('button', { name: 'Karte schließen', exact: true }).click()
    }
    await expect(dialog.getByLabel('Karte der sichtbaren Punkte')).toHaveCount(0)
    await adminPage.keyboard.press('Escape')
    await expect(dialog).toHaveCount(0)
    await open.click()
    await expect(dialog.getByLabel('Kartendatei auswählen')).toBeVisible()
    await expect(dialog.getByRole('button', { name: 'OpenStreetMap laden', exact: true })).toHaveCount(0)
    await expect(dialog.getByText('Synthetischer Punkt Nord', { exact: false })).toHaveCount(0)
  })
}

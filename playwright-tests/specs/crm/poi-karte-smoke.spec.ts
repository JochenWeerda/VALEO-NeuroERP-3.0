import { test, expect } from '../../fixtures/testSetup'

const tileUrl = /^https:\/\/tile\.openstreetmap\.org\//
const tilePng = Buffer.from(
  'iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAIAAACQd1PeAAAADElEQVR4nGN49u4jAAWDAsa1Y0vbAAAAAElFTkSuQmCC',
  'base64',
)

test('CRM Info-Karte lädt Kartenkacheln erst nach Zustimmung @smoke', async ({ adminPage }) => {
  const tileRequests: Array<{ method: string; url: string }> = []
  // Die Anwendung bleibt unverändert. Der Testbrowser hält Kachelanfragen lokal.
  await adminPage.route(tileUrl, async route => {
    const request = route.request()
    tileRequests.push({ method: request.method(), url: request.url() })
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
  await input.setInputFiles({
    name: 'crm-test.geojson',
    mimeType: 'application/geo+json',
    buffer: Buffer.from(JSON.stringify({
      type: 'FeatureCollection',
      features: ['Nord', 'West'].map((layer, index) => ({
        type: 'Feature',
        geometry: { type: 'Point', coordinates: [7 + index / 10, 53] },
        properties: { layer, name: 'Synthetischer Punkt ' + layer },
      })),
    })),
  })
  await expect(dialog.getByRole('status')).toHaveText('2 gültig · 0 verworfen · 2 sichtbar')
  await dialog.getByRole('checkbox', { name: /West/ }).uncheck()
  await expect(dialog.getByRole('status')).toHaveText('2 gültig · 0 verworfen · 1 sichtbar')
  await expect(dialog.getByLabel('Karte der sichtbaren Punkte')).toHaveCount(0)
  expect(tileRequests).toHaveLength(0)

  await dialog.getByRole('button', { name: 'OpenStreetMap laden', exact: true }).click()
  await expect(dialog.getByLabel('Karte der sichtbaren Punkte').locator('canvas')).toBeVisible()
  await expect.poll(() => tileRequests.length, { timeout: 15_000 }).toBeGreaterThan(0)
  expect(tileRequests.every(({ method, url }) =>
    method === 'GET' && /^https:\/\/tile\.openstreetmap\.org\/\d+\/\d+\/\d+\.png$/.test(url),
  )).toBe(true)

  await dialog.getByRole('button', { name: 'Karte schließen', exact: true }).click()
  await expect(dialog.getByLabel('Karte der sichtbaren Punkte')).toHaveCount(0)
  await adminPage.keyboard.press('Escape')
  await expect(dialog).toHaveCount(0)
  await open.click()
  await expect(dialog.getByLabel('Kartendatei auswählen')).toBeVisible()
  await expect(dialog.getByRole('button', { name: 'OpenStreetMap laden', exact: true })).toHaveCount(0)
  await expect(dialog.getByText('Synthetischer Punkt Nord', { exact: false })).toHaveCount(0)
})

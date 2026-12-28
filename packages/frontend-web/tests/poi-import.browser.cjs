// Run with Node 20+ and the frontend's Playwright Chromium installation.
const test = require('node:test')
const assert = require('node:assert/strict')
const { readFileSync } = require('node:fs')
function stripTypeScriptTypes(input) {
  const native = require('node:module').stripTypeScriptTypes
  if (native) return native(input)
  const ts = require('typescript')
  return ts.transpileModule(input, {
    compilerOptions: { module: ts.ModuleKind.ESNext, target: ts.ScriptTarget.ES2022 },
  }).outputText
}
const source = readFileSync(require.resolve('../src/lib/maps/poi-import.ts'), 'utf8')
const moduleUrl = 'data:text/javascript;base64,' + Buffer.from(stripTypeScriptTypes(source)).toString('base64')

const point = (layer, coordinates) => ({
  type: 'Feature', properties: { layer, description: '<b>Nur Text</b>' },
  geometry: { type: 'Point', coordinates },
})
const geo = JSON.stringify({ type: 'FeatureCollection', features: [
  point('Nord', [7, 53]), point('Süd', [8, 52]), point('Nord', [181, 53]), null,
] })

function checkGeo(result) {
  assert.deepEqual(result.layers.map(l => l.name), ['Nord', 'Süd'])
  assert.deepEqual(result.issues, [{ item: 3, reason: 'coordinates' }, { item: 4, reason: 'feature' }])
  assert.equal(result.accepted, 2)
  assert.equal(result.rejected, 2)
  assert.equal(result.layers[0].data.features[0].properties.description, '<b>Nur Text</b>')
}

test('GeoJSON preserves layers, text and invalid record positions', async () => {
  const { parsePoiImport } = await import(moduleUrl)
  checkGeo(parsePoiImport(geo, 'geojson'))
})

test('KML forbids external document declarations before parsing', async () => {
  const { parsePoiImport } = await import(moduleUrl)
  assert.throws(() => parsePoiImport('<!DOCTYPE kml SYSTEM "https://example.invalid/x"><kml/>', 'kml'), /DTD/)
})

test('Chromium imports both formats offline without network requests', async () => {
  const { chromium } = require('@playwright/test')
  const browser = await chromium.launch()
  try {
    const page = await browser.newPage({ offline: true })
    const requests = []
    page.on('request', request => requests.push(request.resourceType()))
    await page.route('**/*', route => route.abort())
    const result = await page.evaluate(async ({ moduleUrl, geo }) => {
      const { parsePoiImport } = await import(moduleUrl)
      const kml = parsePoiImport(`<kml xmlns="http://www.opengis.net/kml/2.2"><Document>
        <Folder><name>Nord</name></Folder>
        <Folder><name>Nord</name><Placemark><description><![CDATA[<img src="https://example.invalid/x">]]></description>
        <Point><coordinates>7,53,0</coordinates></Point></Placemark>
        <Placemark><Point><coordinates>7,93</coordinates></Point></Placemark></Folder>
      </Document></kml>`, 'kml')
      let blocked = false
      try {
        parsePoiImport('<kml><NetworkLink><Link><href>https://example.invalid/x</href></Link></NetworkLink></kml>', 'kml')
      } catch (error) {
        blocked = error.message.includes('externe Verweise')
      }
      return { kml, blocked, geo: parsePoiImport(geo, 'geojson') }
    }, { moduleUrl, geo })
    checkGeo(result.geo)
    assert.equal(result.blocked, true)
    const { layers, issues, accepted, rejected } = result.kml
    assert.deepEqual([accepted, rejected], [1, 1])
    assert.deepEqual(issues, [{ item: 2, reason: 'coordinates' }])
    assert.deepEqual(layers.map(l => [l.name, l.data.features.length]), [['Nord', 0], ['Nord', 1]])
    assert.notEqual(layers[0].id, layers[1].id)
    assert.equal(layers[1].data.features[0].properties.description, '<img src="https://example.invalid/x">')
    assert.deepEqual(requests, [])
  } finally {
    await browser.close()
  }
})

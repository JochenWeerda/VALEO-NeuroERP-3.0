import { describe, expect, it } from 'vitest'
import { parsePoiImport } from '@/lib/maps/poi-import'

const placemark = (coords: string) => `<Placemark><name>Testpunkt</name><Point><coordinates>${coords}</coordinates></Point></Placemark>`
const kml = (body: string) => `<kml xmlns="http://www.opengis.net/kml/2.2"><Document>${body}</Document></kml>`

describe('local POI import preview', () => {
  it('retains nested source properties and typed values without colliding with display fields', () => {
    const properties = { name: 7, description: null, layer: 'A', enabled: false, details: { values: [0, null, 'x'] }, sourceProperties: 'original' }
    const result = parsePoiImport(JSON.stringify({ type: 'FeatureCollection', features: [{ type: 'Feature', properties, geometry: { type: 'Point', coordinates: [7, 53] } }] }), 'geojson')
    expect(result.layers[0].data.features[0].properties.sourceProperties).toEqual(properties)
    expect(result.layers[0].data.features[0].properties.name).toBe('')
    expect(result.accepted).toBe(1)
  })
  it('keeps KML Data and inline SimpleData in order and isolated per point', () => {
    const fields = `<ExtendedData>
      <Data name="code"><value>001</value></Data>
      <Data name="empty"><value/></Data>
      <SchemaData schemaUrl="#local"><SimpleData name="code"> 02 </SimpleData></SchemaData>
    </ExtendedData>`
    const source = placemark('7,53').replace('<Point>', `${fields}<Point>`) + placemark('8,54')
    const { features } = parsePoiImport(kml(source), 'kml').layers[0].data
    expect(features[0].properties.sourceProperties).toEqual({ code: ['001', ' 02 '], empty: '' })
    expect(features[1].properties.sourceProperties).toEqual({})
  })

  it('treats special KML keys as own data and CDATA as text', () => {
    const fields = `<ExtendedData><Data name="__proto__"><value>x</value></Data>
      <Data name="name"><value><![CDATA[<b>Test</b>]]></value></Data>
      <Data><value>ignored</value></Data></ExtendedData>`
    const source = placemark('7,53').replace('<Point>', `${fields}<Point>`)
    const { properties } = parsePoiImport(kml(source), 'kml').layers[0].data.features[0]
    expect(properties.name).toBe('Testpunkt')
    expect(properties.sourceProperties).toEqual({ ['__proto__']: 'x', name: '<b>Test</b>' })
    expect(Object.getPrototypeOf(properties.sourceProperties)).toBe(Object.prototype)
  })

  it('preserves all four source layers, including empty layers and duplicate names', () => {
    const result = parsePoiImport(kml(['A', 'B', 'B', 'Leer'].map((name, i) =>
      `<Folder><name>${name}</name>${i < 3 ? placemark('7.2,53.1,0') : ''}</Folder>`).join('')), 'kml')
    expect(result.layers.map(layer => layer.name)).toEqual(['A', 'B', 'B', 'Leer'])
    expect(new Set(result.layers.map(layer => layer.id)).size).toBe(4)
    expect(result.accepted).toBe(3)
    expect(result.rejected).toBe(0)
    expect(result.layers[0].data.features[0].geometry.coordinates).toEqual([7.2, 53.1])
  })

  it('keeps nested folder membership and root points separate', () => {
    const result = parsePoiImport(kml(`${placemark('0,0')}<Folder><name>A</name><Folder><name>B</name>${placemark('180,-90')}</Folder></Folder>`), 'kml', 'Datei')
    expect(result.layers.map(layer => [layer.name, layer.data.features.length])).toEqual([['A', 0], ['A / B', 1], ['Datei', 1]])
  })

  it.each(['', ',53', '7,', '7,91', '181,53', 'NaN,53', '7,53 8,54', '7,53,Infinity', '0x10,53', '7,0B11', '7,53,0o10'])('reports invalid KML coordinates %s without inventing a position', coords => {
    const result = parsePoiImport(kml(placemark(coords)), 'kml')
    expect(result.accepted).toBe(0)
    expect(result.issues).toEqual([{ item: 1, reason: 'coordinates' }])
  })

  it.each([
    '<!DOCTYPE kml [<!ENTITY x SYSTEM "https://example.invalid/x">]><kml/>',
    kml('<NetworkLink><Link><href>https://example.invalid/x</href></Link></NetworkLink>'),
    '<kml><Document></kml>', '<html/>', '',
  ])('rejects broken, empty, or linked XML', source => {
    expect(() => parsePoiImport(source, 'kml')).toThrow()
  })

  it('reports unsupported and mixed geometry rather than silently dropping it', () => {
    const result = parsePoiImport(kml(`<Placemark><MultiGeometry><Point><coordinates>7,53</coordinates></Point><LineString/></MultiGeometry></Placemark>`), 'kml')
    expect(result.accepted).toBe(0)
    expect(result.issues).toEqual([{ item: 1, reason: 'geometry' }])
  })

  it('groups GeoJSON by layer and accounts for every rejected record', () => {
    const entry = (coordinates: unknown, layer = 'A') => ({ type: 'Feature', properties: { layer }, geometry: { type: 'Point', coordinates } })
    const result = parsePoiImport(JSON.stringify({ type: 'FeatureCollection', features: [
      entry([7, 53]), entry([8, 52], 'B'), entry(['7', 53]), entry([null, 53]), entry([7, -91]),
      { type: 'Feature', properties: { layer: 'A' }, geometry: null }, null,
    ] }), 'geojson')
    expect(result.layers.map(layer => layer.name)).toEqual(['A', 'B'])
    expect(result.accepted).toBe(2)
    expect(result.rejected).toBe(5)
    expect(result.accepted + result.rejected).toBe(7)
  })

  it('retains descriptions as inert text and never requests external resources', () => {
    const result = parsePoiImport(kml(`<Placemark><description><![CDATA[<img src="https://example.invalid/x" onerror="alert(1)">]]></description><Point><coordinates>7,53</coordinates></Point></Placemark>`), 'kml')
    expect(result.layers[0].data.features[0].properties.description).toBe('<img src="https://example.invalid/x" onerror="alert(1)">')
    expect(result.accepted).toBe(1)
  })

  it.each(['{}', 'null', '{"type":"FeatureCollection","features":{}}', 'invalid'])('rejects invalid GeoJSON collections', source => {
    expect(() => parsePoiImport(source, 'geojson')).toThrow()
  })

  it('enforces input and record limits before producing a partial preview', () => {
    expect(() => parsePoiImport(' '.repeat(20_000_001), 'geojson')).toThrow('20 MB')
    expect(() => parsePoiImport(JSON.stringify({ type: 'FeatureCollection', features: Array(50_001).fill(null) }), 'geojson')).toThrow('Zu viele')
  })

  it('rejects excessively nested folders', () => {
    expect(() => parsePoiImport(kml('<Folder>'.repeat(33) + '</Folder>'.repeat(33)), 'kml')).toThrow('32')
  })
})

describe('GeoJSON coordinate system', () => {
  const named = (name: string) => ({ type: 'name', properties: { name } })
  const geometry = { type: 'Point', coordinates: [7, 53] }
  const point = { type: 'Feature', geometry, properties: { crs: 'custom field' } }
  const collection = { type: 'FeatureCollection', features: [point] }
  const preview = (value: unknown) => parsePoiImport(JSON.stringify(value), 'geojson')

  it('keeps geographic coordinates and unrelated metadata', () => {
    for (const crs of [undefined, named('urn:ogc:def:crs:OGC:1.3:CRS84'), named('EPSG:4326')]) {
      const result = preview({ ...collection, crs }).layers[0].data.features[0]
      expect(result.geometry.coordinates).toEqual([7, 53])
      expect(result.properties.sourceProperties).toEqual(point.properties)
    }
  })

  it('rejects the entire preview for unknown, linked or projected coordinates', () => {
    for (const crs of [null, {}, { type: 'link' }, named('EPSG:3857')]) {
      expect(() => preview({ ...collection, crs })).toThrow(/Koordinatensystem/)
      expect(() => preview({ ...collection, features: [point, { ...point, crs }] })).toThrow(/Koordinatensystem/)
      expect(() => preview({ ...collection, features: [point, { ...point, geometry: { ...geometry, crs } }] })).toThrow(/Koordinatensystem/)
    }
  })
})

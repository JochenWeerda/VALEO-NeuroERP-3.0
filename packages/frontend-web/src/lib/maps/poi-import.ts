/** Local import preview only. Never fetch NetworkLinks, geocode, or persist input. */
export type PoiFeature = {
  type: 'Feature'
  geometry: { type: 'Point'; coordinates: [number, number] }
  properties: { name: string; description: string; sourceProperties: Record<string, unknown> }
}
export type PoiLayer = {
  id: string
  name: string
  data: { type: 'FeatureCollection'; features: PoiFeature[] }
}
export type PoiImport = {
  layers: PoiLayer[]
  accepted: number
  rejected: number
  issues: Array<{ item: number; reason: 'coordinates' | 'geometry' | 'feature' }>
}

const MAX_BYTES = 20_000_000
const MAX_ITEMS = 50_000

function record(value: unknown): value is Record<string, unknown> {
  return value !== null && typeof value === 'object' && !Array.isArray(value)
}

function point(value: unknown): [number, number] | null {
  if (!Array.isArray(value) || value.length < 2 || value.length > 3
    || !value.every(n => typeof n === 'number' && Number.isFinite(n))) return null
  const [lng, lat] = value as number[]
  return Math.abs(lng) <= 180 && Math.abs(lat) <= 90 ? [lng, lat] : null
}

function text(value: unknown): string {
  return typeof value === 'string' ? value : ''
}

function layer(layers: PoiLayer[], name: string): PoiLayer {
  const entry: PoiLayer = {
    id: `layer-${layers.length + 1}`, name,
    data: { type: 'FeatureCollection', features: [] },
  }
  layers.push(entry)
  return entry
}

function feature(coordinates: [number, number], name: unknown, description: unknown, sourceProperties: Record<string, unknown> = {}): PoiFeature {
  return { type: 'Feature', geometry: { type: 'Point', coordinates }, properties: {
    name: text(name), description: text(description), sourceProperties,
  } }
}

function finish(layers: PoiLayer[], issues: PoiImport['issues']): PoiImport {
  return {
    layers, issues, rejected: issues.length,
    accepted: layers.reduce((sum, entry) => sum + entry.data.features.length, 0),
  }
}

class UnsupportedCrsError extends Error {
  constructor() {
    super('Unbekanntes oder nicht unterstütztes Koordinatensystem. Bitte als GeoJSON in WGS 84 (Längengrad, Breitengrad) exportieren.')
  }
}

// File and JSON errors can contain private paths or fragments of the input.
export function poiImportMessage(error: unknown): string {
  return error instanceof UnsupportedCrsError
    ? error.message
    : 'Datei nicht lesbar oder ungültig. Bitte vollständigen KML- oder GeoJSON-Export prüfen.'
}

// Legacy GeoJSON can override the coordinate system at each level.
// Never resolve linked definitions or interpret projected metres as degrees.
function checkCrs(value: Record<string, unknown>): void {
  if (!Object.prototype.hasOwnProperty.call(value, 'crs')) return
  const crs = value.crs
  if (record(crs) && crs.type === 'name' && record(crs.properties)) {
    const name = text(crs.properties.name).trim().toUpperCase()
    if (['URN:OGC:DEF:CRS:OGC:1.3:CRS84', 'OGC:CRS84', 'EPSG:4326', 'URN:OGC:DEF:CRS:EPSG::4326'].includes(name)) return
  }
  throw new UnsupportedCrsError()
}

function geojson(source: string, defaultName: string): PoiImport {
  const document: unknown = JSON.parse(source)
  if (!record(document) || document.type !== 'FeatureCollection' || !Array.isArray(document.features)) {
    throw new Error('GeoJSON muss eine FeatureCollection enthalten.')
  }
  if (document.features.length > MAX_ITEMS) throw new Error('Zu viele Einträge für eine Importvorschau.')
  checkCrs(document)
  const layers: PoiLayer[] = []
  const byName = new Map<string, PoiLayer>()
  const issues: PoiImport['issues'] = []
  document.features.forEach((entry: unknown, index: number) => {
    const item = index + 1
    if (!record(entry) || entry.type !== 'Feature') { issues.push({ item, reason: 'feature' }); return }
    checkCrs(entry)
    const properties = record(entry.properties) ? entry.properties : {}
    const name = text(properties.layer).trim() || defaultName
    let target = byName.get(name)
    if (!target) { target = layer(layers, name); byName.set(name, target) }
    if (!record(entry.geometry) || entry.geometry.type !== 'Point') {
      issues.push({ item, reason: 'geometry' }); return
    }
    checkCrs(entry.geometry)
    const coordinates = point(entry.geometry.coordinates)
    if (!coordinates) { issues.push({ item, reason: 'coordinates' }); return }
    target.data.features.push(feature(coordinates, properties.name, properties.description, properties))
  })
  return finish(layers, issues)
}

function childText(element: Element, name: string): string {
  return Array.from(element.children).find(child => child.localName === name)?.textContent?.trim() ?? ''
}

function kmlProperties(entry: Element): Record<string, unknown> {
  const values = new Map<string, string[]>()
  function append(field: Element, value: string) {
    const key = field.getAttribute('name')
    if (!key?.trim()) return
    const previous = values.get(key)
    if (previous) previous.push(value)
    else values.set(key, [value])
  }
  for (const block of Array.from(entry.children)) {
    if (block.localName !== 'ExtendedData') continue
    for (const field of Array.from(block.children)) {
      if (field.localName === 'Data') {
        const value = Array.from(field.children).find(child => child.localName === 'value')
        append(field, value?.textContent ?? '')
      } else if (field.localName === 'SchemaData') {
        // Read inline values only. Never resolve schemaUrl.
        for (const item of Array.from(field.children)) {
          if (item.localName === 'SimpleData') append(item, item.textContent ?? '')
        }
      }
    }
  }
  return Object.fromEntries(Array.from(values, ([key, items]) => [key, items.length === 1 ? items[0] : items]))
}

function kml(source: string, defaultName: string): PoiImport {
  if (/<!\s*(?:DOCTYPE|ENTITY)\b/i.test(source)) throw new Error('XML mit DTD oder Entitäten ist nicht zulässig.')
  const document = new DOMParser().parseFromString(source, 'application/xml')
  if (document.getElementsByTagNameNS('*', 'parsererror').length || document.documentElement.localName !== 'kml') {
    throw new Error('Die KML-Datei ist beschädigt oder hat kein KML-Wurzelelement.')
  }
  if (document.getElementsByTagNameNS('*', 'NetworkLink').length) {
    throw new Error('KML enthält externe Verweise. Bitte einen vollständigen KML-Export verwenden.')
  }
  const placemarks = Array.from(document.getElementsByTagNameNS('*', 'Placemark'))
  const folders = Array.from(document.getElementsByTagNameNS('*', 'Folder'))
  if (placemarks.length + folders.length > MAX_ITEMS) throw new Error('Zu viele Einträge für eine Importvorschau.')
  const layers: PoiLayer[] = []
  const byFolder = new Map<Element, PoiLayer>()
  for (const folder of folders) {
    const names: string[] = []
    for (let ancestor: Element | null = folder; ancestor; ancestor = ancestor.parentElement) {
      if (ancestor.localName === 'Folder') names.unshift(childText(ancestor, 'name') || 'Unbenannte Ebene')
      if (names.length > 32) throw new Error('KML enthält mehr als 32 verschachtelte Ebenen.')
    }
    byFolder.set(folder, layer(layers, names.join(' / ')))
  }
  let root: PoiLayer | undefined
  const issues: PoiImport['issues'] = []
  placemarks.forEach((entry, index) => {
    let ancestor = entry.parentElement
    while (ancestor && ancestor.localName !== 'Folder') ancestor = ancestor.parentElement
    const target = ancestor ? byFolder.get(ancestor) : (root ??= layer(layers, defaultName))
    const points = entry.getElementsByTagNameNS('*', 'Point')
    // A mixed geometry is rejected as one record; it must not become a partial POI.
    const unsupported = ['LineString', 'Polygon', 'MultiGeometry', 'Model', 'Track', 'MultiTrack']
      .some(name => entry.getElementsByTagNameNS('*', name).length > 0)
    if (!target || points.length !== 1 || unsupported) { issues.push({ item: index + 1, reason: 'geometry' }); return }
    const raw = childText(points[0], 'coordinates')
    const tokens = raw.split(',').map(value => value.trim())
    const coordinates = tokens.every(value => value.length > 0 && !/^0[box]/i.test(value)) ? point(tokens.map(Number)) : null
    if (!coordinates) { issues.push({ item: index + 1, reason: 'coordinates' }); return }
    target.data.features.push(feature(coordinates, childText(entry, 'name'), childText(entry, 'description'), kmlProperties(entry)))
  })
  return finish(layers, issues)
}

/** Descriptions remain plain text; callers must never render them as HTML. */
export function parsePoiImport(source: string, format: 'kml' | 'geojson', defaultName = 'Import'): PoiImport {
  if (new TextEncoder().encode(source).length > MAX_BYTES) throw new Error('Die Datei überschreitet 20 MB.')
  if (!source.trim()) throw new Error('Die Datei ist leer.')
  return format === 'kml' ? kml(source, defaultName) : geojson(source, defaultName)
}

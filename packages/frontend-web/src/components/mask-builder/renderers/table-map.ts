import type { PoiLayer } from '@/lib/maps/poi-import'
import type { ScreenTableMap } from '../schema'

function koordinate(wert: unknown): number | undefined {
  if (wert === null || wert === undefined || wert === '') return undefined
  const zahl = typeof wert === 'number' ? wert : Number(String(wert).replace(',', '.'))
  return Number.isFinite(zahl) ? zahl : undefined
}

/** Zeilen mit gueltiger Breite/Laenge als Kartenebene; die anderen bleiben nur in der Tabelle. */
export function tabellenKarte(
  karte: ScreenTableMap, name: string, rows: ReadonlyArray<Record<string, unknown>>,
): PoiLayer {
  const features = rows.flatMap((row) => {
    const lat = koordinate(row[karte.latField])
    const lon = koordinate(row[karte.lonField])
    if (lat === undefined || lon === undefined || Math.abs(lat) > 90 || Math.abs(lon) > 180) return []
    return [{
      type: 'Feature' as const,
      geometry: { type: 'Point' as const, coordinates: [lon, lat] as [number, number] },
      properties: {
        name: karte.labelField ? String(row[karte.labelField] ?? '') : '',
        description: karte.descriptionField ? String(row[karte.descriptionField] ?? '') : '',
        sourceProperties: {},
      },
    }]
  })
  return { id: name, name, data: { type: 'FeatureCollection', features } }
}

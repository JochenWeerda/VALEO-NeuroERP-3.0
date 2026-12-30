import workerUrl from 'maplibre-gl/dist/maplibre-gl-worker.mjs?worker&url'
import { useEffect, useRef, useState } from 'react'
import type { PoiLayer } from '@/lib/maps/poi-import'
import { DISPOSITION_MAP_STYLE } from './stop-map'

export function PoiMap({ layers }: { readonly layers: readonly PoiLayer[] }): JSX.Element {
  const host = useRef<HTMLDivElement>(null)
  const [enabled, setEnabled] = useState(false)
  const [failed, setFailed] = useState(false)
  const [attempt, setAttempt] = useState(0)

  useEffect(() => {
    if (!enabled) return
    let disposed = false
    let remove: (() => void) | undefined
    setFailed(false)
    void import('maplibre-gl').then(({ Map: MapLibreMap, LngLatBounds, Popup, setWorkerUrl }) => {
      if (disposed || !host.current) return
      setWorkerUrl(workerUrl)
      const bounds = new LngLatBounds()
      const points = layers.flatMap(layer => layer.data.features.map(feature => ({
        feature, layer: layer.name,
      })))
      if (!points.length) return
      const features = points.map(({ feature }, index) => {
        bounds.extend(feature.geometry.coordinates)
        return { type: 'Feature' as const, geometry: feature.geometry, properties: { index } }
      })
      const map = new MapLibreMap({
        container: host.current, style: DISPOSITION_MAP_STYLE,
        bounds, fitBoundsOptions: { padding: 32, maxZoom: 14 },
      })
      remove = () => map.remove()
      map.on('error', () => { if (!disposed) setFailed(true) })
      map.on('load', () => {
        if (disposed) return
        map.addSource('poi', { type: 'geojson', data: { type: 'FeatureCollection', features } })
        map.addLayer({ id: 'poi', type: 'circle', source: 'poi', paint: {
          'circle-radius': 7, 'circle-color': '#075985', 'circle-stroke-width': 2, 'circle-stroke-color': '#fff',
        } })
        map.on('click', 'poi', event => {
          const index = event.features?.[0]?.properties.index
          if (!Number.isInteger(index) || !points[index]) return
          const { layer, feature } = points[index]
          new Popup().setLngLat(feature.geometry.coordinates)
            .setText([layer, feature.properties.name, feature.properties.description].filter(Boolean).join(' · '))
            .addTo(map)
        })
      })
    }).catch(() => { if (!disposed) setFailed(true) })
    return () => { disposed = true; remove?.() }
  }, [enabled, layers, attempt])

  return <div className="space-y-2">
    <p>OpenStreetMap erhält beim Laden Ihre IP-Adresse und den Kartenausschnitt. Die Punktdaten bleiben lokal.</p>
    <button type="button" className="rounded border px-3 py-2" onClick={() => setEnabled(!enabled)}>
      {enabled ? 'Karte schließen' : 'OpenStreetMap laden'}
    </button>
    {enabled && <div ref={host} className="h-80 w-full" aria-label="Karte der sichtbaren Punkte" />}
    {enabled && failed && <p role="alert">Karte nicht vollständig geladen. Die Punktliste bleibt verfügbar.</p>}
    {enabled && failed && <button type="button" className="min-h-11 rounded border px-3 py-2" onClick={() => setAttempt(previous => previous + 1)}>Karte erneut laden</button>}
  </div>
}

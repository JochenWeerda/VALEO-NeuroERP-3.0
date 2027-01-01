import { PoiMap } from './poi-map'
import { useEffect, useMemo, useRef, useState } from 'react'
import { parsePoiImport, poiImportMessage, type PoiImport } from '@/lib/maps/poi-import'

const actionClass = 'min-h-11 rounded-md border border-input bg-background px-3 py-2 text-sm font-medium shadow-sm hover:bg-muted focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2 disabled:cursor-not-allowed disabled:opacity-50'
const issueLimit = 10
const issueLabels = {
  feature: 'Ungültiger GeoJSON-Eintrag',
  geometry: 'Genau ein Punkt erforderlich',
  coordinates: 'Ungültige Koordinaten',
}

function attributeText(values: Record<string, unknown>): string {
  try {
    return JSON.stringify(values)
  } catch {
    return 'Attribute sind für die Anzeige zu tief verschachtelt.'
  }
}

export function PoiPreview(): JSX.Element {
  const request = useRef(0)
  // File.text() cannot be aborted. Ignore its result after the dialog closes.
  useEffect(() => () => { request.current += 1 }, [])
  const [data, setData] = useState<PoiImport & { importId: number }>()
  const [message, setMessage] = useState('')
  const [hidden, setHidden] = useState<Set<string>>(new Set())
  const [page, setPage] = useState(0)

  async function load(file?: File) {
    const id = ++request.current
    setData(undefined)
    setHidden(new Set())
    setPage(0)
    setMessage('')
    if (!file) return
    if (file.size > 20_000_000) return setMessage('Die Datei überschreitet 20 MB.')
    const ext = file.name.split('.').pop()?.toLowerCase()
    if (ext !== 'kml' && ext !== 'geojson') return setMessage('Bitte KML oder GeoJSON auswählen.')
    setMessage('Datei wird gelesen …')
    try {
      const source = await file.text()
      if (id !== request.current) return
      setData({ ...parsePoiImport(source, ext), importId: id })
      setMessage('')
    } catch (error) {
      if (id === request.current) setMessage(poiImportMessage(error))
    }
  }

  const visible = useMemo(() => data?.layers.filter(layer => !hidden.has(layer.id)) ?? [], [data, hidden])
  const count = visible.reduce((sum, layer) => sum + layer.data.features.length, 0)
  const start = page * 20
  let offset = 0
  return <section aria-label="Lokale Kartenvorschau" className="min-w-0 space-y-3 [overflow-wrap:anywhere]">
    <label className="flex min-w-0 flex-col gap-2 font-medium">Kartendatei auswählen
      <input className="min-h-11 w-full min-w-0 rounded-md border border-input p-1 text-sm file:mr-3 file:cursor-pointer file:rounded file:bg-primary file:px-3 file:py-2 file:text-primary-foreground focus-visible:outline focus-visible:outline-2" type="file" accept=".kml,.geojson" onChange={event => {
        void load(event.currentTarget.files?.[0])
        event.currentTarget.value = ''
      }} />
    </label>
    <button type="button" className={actionClass} disabled={!data && !message} onClick={() => void load()}>Vorschau löschen</button>
    <p role="status">{message || (data
      ? `${data.accepted} gültig · ${data.rejected} verworfen · ${count} sichtbar`
      : 'KML oder GeoJSON bis 20 MB. Die Vorschau bleibt lokal.')}</p>
    {data && <>
      {data.issues.length > 0 && <section aria-label="Verworfene Einträge">
        <h3>Verworfene Einträge in Dateireihenfolge</h3>
        <ul>
          {data.issues.slice(0, issueLimit).map(issue =>
            <li key={issue.item}>Eintrag {issue.item} – {issueLabels[issue.reason]}</li>)}
        </ul>
        {data.issues.length > issueLimit && <p>Weitere verworfene Einträge: {data.issues.length - issueLimit}</p>}
      </section>}
      <fieldset className="grid min-w-0 gap-2 sm:grid-cols-2">
        <legend>Ebenen</legend>
        {data.layers.length > 1 && <div className="flex flex-wrap gap-3 sm:col-span-2">
          <button type="button" className={actionClass} disabled={!hidden.size} onClick={() => {
            setHidden(new Set())
            setPage(0)
          }}>Alle Ebenen einblenden</button>
          <button type="button" className={actionClass} disabled={!visible.length} onClick={() => {
            setHidden(new Set(data.layers.map(layer => layer.id)))
            setPage(0)
          }}>Alle Ebenen ausblenden</button>
        </div>}
        {data.layers.map((layer, index) => <label key={layer.id} className="flex min-h-11 min-w-0 cursor-pointer items-center gap-2 rounded-md border px-3 py-2 focus-within:ring-2">
          <input className="size-5 shrink-0" type="checkbox" checked={!hidden.has(layer.id)} onChange={() => {
            const next = new Set(hidden)
            if (next.has(layer.id)) next.delete(layer.id)
            else next.add(layer.id)
            setHidden(next)
            setPage(0)
          }} /> {index + 1}. {layer.name} ({layer.data.features.length})
        </label>)}
      </fieldset>
      {count > 0 && <PoiMap key={data.importId} layers={visible} />}
      {visible.map(layer => {
        const first = offset
        offset += layer.data.features.length
        if (offset <= start || first >= start + 20) return null
        const localStart = Math.max(0, start - first)
        return layer.data.features.slice(localStart, start + 20 - first).map(({ properties, geometry }, index) =>
          <details key={`${layer.id}-${localStart + index}`}>
            <summary className="min-h-11 cursor-pointer py-2 font-medium">{layer.name} · {properties.name || 'Ohne Namen'}</summary>
            <p>{geometry.coordinates.join(', ')}</p>
            <p>{properties.description}</p>
            <pre className="whitespace-pre-wrap break-words">{attributeText(properties.sourceProperties)}</pre>
          </details>)
      })}
      {count > 20 && <nav aria-label="Kartenpunkte" className="flex flex-wrap items-center gap-3">
        <button type="button" className={actionClass} disabled={!page} onClick={() => setPage(page - 1)}>Zurück</button>
        <span> Seite {page + 1} von {Math.ceil(count / 20)} </span>
        <button type="button" className={actionClass} disabled={start + 20 >= count} onClick={() => setPage(page + 1)}>Weiter</button>
      </nav>}
    </>}
  </section>
}

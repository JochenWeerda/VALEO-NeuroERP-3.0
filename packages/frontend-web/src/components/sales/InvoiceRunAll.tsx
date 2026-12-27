import { useEffect, useRef, useState } from 'react'
import { toast } from 'sonner'
import { Link } from '@/app/routing/typed-router'
import { Button } from '@/components/ui/button'
import { Dialog, DialogContent, DialogDescription, DialogHeader, DialogTitle, DialogTrigger } from '@/components/ui/dialog'
import { Input } from '@/components/ui/input'
import permissions from '@/components/mask-builder/runtime/beleg-permissions.generated.json'
import { useAuth } from '@/hooks/useAuth'
import { auth } from '@/lib/auth'
import { apiClient } from '@/lib/api-client'
import { businessToday } from '@/lib/business-time'
import { tenantFromToken } from '@/lib/tenant-from-token'

/**
 * VK-05 Fakturierungslauf (L3 ABRECHNUNG > Faktur, F8): alle Kunden einer Niederlassung und eines Zeitraums.
 * Aufbereiten liest nur; der Lauf nimmt genau die aufbereitete Liste und prüft sie je Kunde erneut.
 */
type Delivery = { delivery_id: string, doc_number: string | null, expected_version: number }
type Customer = {
  customer_id: string
  customer_name: string | null
  currency: string
  positions: number
  deliveries: Delivery[]
}
type Result = {
  customer_id: string
  currency: string
  status: 'erzeugt' | 'abgelehnt'
  invoice_id?: string | null
  doc_number?: string | null
  grund?: string | null
}

const endpoint = '/api/v1/sales/o2c/invoice-run-all'
const groupKey = (group: { customer_id: string, currency: string }): string => `${group.customer_id}|${group.currency}`

function RunForm(): JSX.Element {
  const [filter, setFilter] = useState(() => {
    const day = businessToday()
    return { branch_number: '0', start: day, end: day }
  })
  const [groups, setGroups] = useState<Customer[] | null>(null)
  const [selected, setSelected] = useState<Set<string>>(() => new Set())
  const [results, setResults] = useState<Result[] | null>(null)
  const [busy, setBusy] = useState<'overview' | 'run' | null>(null)
  const [error, setError] = useState('')
  // Ein Schlüssel je Aufbereitung: ein erneuter Klick liefert dieselben Rechnungen.
  const runKey = useRef<string | null>(null)
  const active = useRef<AbortController | null>(null)
  useEffect(() => () => active.current?.abort(), [])

  function change(field: keyof typeof filter, value: string): void {
    active.current?.abort()
    active.current = null
    setBusy(null)
    setGroups(null)
    setSelected(new Set())
    setResults(null)
    runKey.current = null
    setError('')
    setFilter(current => ({ ...current, [field]: value }))
  }

  const valid = filter.start && filter.end && filter.start <= filter.end && /^(?:[0-9]|1[0-9])$/.test(filter.branch_number)
  const body = { branch_number: Number(filter.branch_number), start: filter.start, end: filter.end }

  async function run(kind: 'overview' | 'run'): Promise<void> {
    if (!valid || active.current || (kind === 'run' && (!groups || !selected.size))) return
    const controller = new AbortController()
    active.current = controller
    const { signal } = controller
    setBusy(kind)
    setError('')
    try {
      if (kind === 'overview') {
        setResults(null)
        const { data } = await apiClient.post<Customer[]>(`${endpoint}/overview`, body, { signal })
        if (signal.aborted) return
        if (!Array.isArray(data)) throw new Error('Ungültige Aufbereitung')
        setGroups(data)
        setSelected(new Set(data.map(groupKey)))
        runKey.current = crypto.randomUUID()
      } else {
        runKey.current ??= crypto.randomUUID()
        const chosen = (groups ?? []).filter(group => selected.has(groupKey(group)))
        const { data } = await apiClient.post<{ ergebnisse: Result[], erzeugt: number, abgelehnt: number }>(
          endpoint, { ...body, idempotency_key: runKey.current, groups: chosen }, { signal })
        if (signal.aborted) return
        setResults(data.ergebnisse)
        if (data.abgelehnt) toast.warning(`${data.erzeugt} Rechnung(en) erzeugt, ${data.abgelehnt} Kunde(n) abgelehnt`)
        else toast.success(`${data.erzeugt} Rechnung(en) erzeugt (noch nicht gebucht)`)
      }
    } catch {
      if (!signal.aborted) {
        const text = kind === 'run'
          ? 'Fakturierungslauf fehlgeschlagen. Bitte neu aufbereiten.'
          : 'Aufbereitung nicht verfügbar. Bitte Zeitraum und Berechtigung prüfen.'
        setError(text)
        if (kind === 'run') toast.error(text)
      }
    } finally {
      if (active.current === controller) {
        active.current = null
        setBusy(null)
      }
    }
  }

  const name = (id: string): string => groups?.find(group => group.customer_id === id)?.customer_name ?? id
  return (
    <form className="space-y-4" onSubmit={event => { event.preventDefault(); void run('overview') }}>
      <div className="grid gap-3 text-sm sm:grid-cols-3">
        <label>Niederlassung (0–19)<Input type="number" min={0} max={19} required value={filter.branch_number}
          onChange={event => change('branch_number', event.target.value)} /></label>
        <label>Belegdatum von<Input type="date" required value={filter.start}
          onChange={event => change('start', event.target.value)} /></label>
        <label>Belegdatum bis<Input type="date" required min={filter.start} value={filter.end}
          onChange={event => change('end', event.target.value)} /></label>
      </div>
      {filter.start > filter.end && filter.end && <p role="alert">Das Enddatum liegt vor dem Beginn.</p>}
      <div className="flex flex-wrap gap-2">
        <Button type="submit" disabled={!valid || !!busy}>{busy === 'overview' ? 'Lädt…' : 'Aufbereiten'}</Button>
        <Button type="button" disabled={!groups?.length || !selected.size || !!busy || !!results}
          onClick={() => void run('run')}>
          {busy === 'run' ? 'Rechnungen werden erzeugt…' : `Lauf starten (${selected.size})`}
        </Button>
      </div>
      {error && <p role="alert">{error}</p>}
      {groups?.length === 0 && <p role="status">Keine offenen Lieferscheine in dieser Niederlassung und diesem Zeitraum.</p>}
      {!!groups?.length && !results && (
        <table className="w-full text-left text-sm tabular-nums">
          <thead><tr className="border-b text-muted-foreground">
            <th className="w-8"><span className="sr-only">Auswahl</span></th><th>Kunde</th><th>Währung</th>
            <th>Lieferscheine</th><th className="text-right">Positionen</th>
          </tr></thead>
          <tbody>{groups.map(group => (
            <tr key={groupKey(group)} className="border-b">
              <td className="py-2"><input type="checkbox" checked={selected.has(groupKey(group))}
                aria-label={`${group.customer_name ?? group.customer_id} (${group.currency}) abrechnen`}
                onChange={event => setSelected(current => {
                  const next = new Set(current)
                  if (event.target.checked) next.add(groupKey(group))
                  else next.delete(groupKey(group))
                  return next
                })} /></td>
              <td>{group.customer_name ?? group.customer_id}</td>
              <td>{group.currency}</td>
              <td>{group.deliveries.map(delivery => delivery.doc_number ?? delivery.delivery_id).join(', ')}</td>
              <td className="text-right">{group.positions}</td>
            </tr>
          ))}</tbody>
        </table>
      )}
      {results && (
        <table className="w-full text-left text-sm">
          <thead><tr className="border-b text-muted-foreground"><th>Kunde</th><th>Währung</th><th>Ergebnis</th></tr></thead>
          <tbody>{results.map(result => (
            <tr key={groupKey(result)} className="border-b">
              <td className="py-2">{name(result.customer_id)}</td>
              <td>{result.currency}</td>
              <td>{result.status === 'erzeugt' && result.invoice_id
                ? <Link className="underline" to={`/verkauf/rechnung/${result.invoice_id}`}>
                  Rechnung {result.doc_number ?? ''} öffnen</Link>
                : <span className="text-status-warning">Abgelehnt: {result.grund ?? 'unbekannt'}</span>}</td>
            </tr>
          ))}</tbody>
        </table>
      )}
    </form>
  )
}

export function InvoiceRunAll(): JSX.Element | null {
  const { user } = useAuth()
  const tenant = tenantFromToken(auth.getAccessToken())
  const screens = permissions.screens
  if (!tenant || !user?.sub || !user.roles?.some(role => screens['beleg/sales-invoice']['belege.bearbeiten'].includes(role))
    || !user.roles.some(role => screens['beleg/sales-delivery']['belege.lesen'].includes(role))) return null
  return (
    <Dialog key={JSON.stringify([tenant, user.sub])}>
      <DialogTrigger asChild><Button type="button" variant="outline">Fakturierungslauf</Button></DialogTrigger>
      <DialogContent className="max-h-[90vh] overflow-y-auto sm:max-w-5xl">
        <DialogHeader>
          <DialogTitle>Fakturierungslauf über alle Kunden</DialogTitle>
          <DialogDescription>Aufbereiten liest nur. Der Lauf erzeugt je Kunde und Währung eine ungebuchte Rechnung und prüft dabei jede Auswahl erneut.</DialogDescription>
        </DialogHeader>
        <RunForm />
      </DialogContent>
    </Dialog>
  )
}

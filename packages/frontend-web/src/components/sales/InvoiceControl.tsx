import { useEffect, useRef, useState } from 'react'
import { Link } from '@/app/routing/typed-router'
import { toast } from 'sonner'
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { LookupField } from '@/components/mask-builder/renderers/LookupField'
import { Button } from '@/components/ui/button'
import { Dialog, DialogContent, DialogDescription, DialogHeader, DialogTitle, DialogTrigger } from '@/components/ui/dialog'
import { Input } from '@/components/ui/input'
import permissions from '@/components/mask-builder/runtime/beleg-permissions.generated.json'
import { useAuth } from '@/hooks/useAuth'
import { auth } from '@/lib/auth'
import { apiClient } from '@/lib/api-client'
import { businessToday, formatBusinessDate } from '@/lib/business-time'
import { tenantFromToken } from '@/lib/tenant-from-token'

type Position = {
  item_id: string
  delivery_id: string
  version: number
  doc_number: string
  document_date: string
  line_number: number
  article_number: string
  description: string | null
  unit: string
  delivered_quantity: string
  allocated_quantity: string
  open_quantity: string
}
type Group = {
  customer_id: string
  branch_number: number
  currency: string
  items: Position[]
  quantities_by_unit: Record<string, string>
}

const endpoint = '/api/v1/sales/o2c/'
const amount = (value: string): string => value.replace('.', ',')

function addDecimals(values: string[]): string {
  const scale = values.reduce((max, value) => Math.max(max, (value.split('.')[1] ?? '').length), 0)
  const factor = 10n ** BigInt(scale)
  const total = values.reduce((sum, value) => {
    const [whole, fraction = ''] = value.split('.')
    return sum + BigInt(whole) * factor + BigInt(fraction.padEnd(scale, '0') || '0')
  }, 0n)
  if (!scale) return total.toString()
  const whole = total / factor
  const fraction = (total % factor).toString().padStart(scale, '0')
  return `${whole}.${fraction}`
}

function selectedQuantities(items: Position[], selected: Set<string>): Record<string, string> {
  const values = new Map<string, string[]>()
  items.filter(item => selected.has(item.delivery_id)).forEach(item => {
    values.set(item.unit, [...(values.get(item.unit) ?? []), item.open_quantity])
  })
  return Object.fromEntries([...values].map(([unit, quantities]) => [unit, addDecimals(quantities)]))
}

function Results({ group, selected, onToggle }: {
  group: Group
  selected: Set<string>
  onToggle: (deliveryId: string, checked: boolean) => void
}): JSX.Element {
  const deliveries = [...new Map(group.items.map(item => [item.delivery_id, {
    id: item.delivery_id,
    number: item.doc_number,
    version: item.version,
    positions: group.items.filter(candidate => candidate.delivery_id === item.delivery_id).length,
  }])).values()]
  const selectedDeliveries = deliveries.filter(delivery => selected.has(delivery.id))
  const quantities = selectedQuantities(group.items, selected)
  return (
    <section className="space-y-2">
      <h3 className="font-semibold">{group.currency} · {group.items.length} Positionen</h3>
      <fieldset className="grid gap-2 rounded-md border p-3 sm:grid-cols-2">
        <legend className="px-1 text-sm font-medium">Lieferscheine auswählen</legend>
        {deliveries.map(delivery => (
          <label key={delivery.id} className="flex items-start gap-2 text-sm">
            <input type="checkbox" className="mt-1" checked={selected.has(delivery.id)}
              onChange={event => onToggle(delivery.id, event.target.checked)}
              aria-label={`Lieferschein ${delivery.number} auswählen`} />
            <span>{delivery.number} · {delivery.positions} {delivery.positions === 1 ? 'Position' : 'Positionen'}
              <span className="block text-xs text-muted-foreground">Stand {delivery.version}</span></span>
          </label>
        ))}
      </fieldset>
      <div className="overflow-x-auto">
        <table className="w-full whitespace-nowrap text-left text-sm tabular-nums">
          <thead><tr className="border-b text-muted-foreground">
            <th>Datum</th><th>Lieferschein / Pos.</th><th>Artikel</th>
            <th className="text-right">Geliefert</th><th className="text-right">Zugeordnet</th>
            <th className="text-right">Offen</th><th className="pl-2">Einheit</th>
          </tr></thead>
          <tbody>{group.items.map(item => (
            <tr key={item.item_id} className={selected.has(item.delivery_id) ? 'border-b bg-muted/40' : 'border-b'}>
              <td className="py-2 pr-3">{formatBusinessDate(item.document_date)}</td>
              <td className="pr-3">{item.doc_number} / {item.line_number}</td>
              <td className="pr-3">{item.article_number} {item.description}</td>
              <td className="pl-3 text-right">{amount(item.delivered_quantity)}</td>
              <td className="pl-3 text-right">{amount(item.allocated_quantity)}</td>
              <td className="pl-3 text-right font-semibold">{amount(item.open_quantity)}</td>
              <td className="pl-2">{item.unit}</td>
            </tr>
          ))}</tbody>
        </table>
      </div>
      <p className="text-right font-medium">Offen gesamt · {Object.entries(group.quantities_by_unit)
        .map(([unit, value]) => `${amount(value)  } ${  unit}`).join(' · ')}</p>
      <p role="status" className="text-right text-sm">
        {selectedDeliveries.length
          ? `${selectedDeliveries.length} Lieferschein${selectedDeliveries.length === 1 ? '' : 'e'} ausgewählt · ${
             Object.entries(quantities).map(([unit, value]) => `${amount(value)  } ${  unit}`).join(' · ')}`
          : 'Keine Lieferscheine ausgewählt.'}
      </p>
    </section>
  )
}

function ControlForm(): JSX.Element {
  // Treffer bleiben innerhalb des geöffneten Dialogs und seiner Anmeldeidentität.
  const [lookupClient] = useState(() => new QueryClient({
    defaultOptions: { queries: { gcTime: 0, retry: false, refetchOnWindowFocus: false } },
  }))
  const [filter, setFilter] = useState(() => {
    const day = businessToday()
    return { customer_id: '', branch_number: '0', start: day, end: day }
  })
  const [groups, setGroups] = useState<Group[] | null>(null)
  const [selected, setSelected] = useState<Set<string>>(() => new Set())
  const [busy, setBusy] = useState<'preview' | 'selection' | 'pdf' | 'run' | null>(null)
  const [selectionChecked, setSelectionChecked] = useState(false)
  // Sammellauf: ein Schluessel je geprüfter Auswahl - derselbe Klick nochmal liefert dieselbe Rechnung.
  const runKey = useRef<string | null>(null)
  const [invoice, setInvoice] = useState<{ invoice_id: string, doc_number: string | null } | null>(null)
  const [error, setError] = useState('')
  const active = useRef<AbortController | null>(null)
  useEffect(() => () => active.current?.abort(), [])

  function change(field: keyof typeof filter, value: string): void {
    active.current?.abort()
    active.current = null
    setBusy(null)
    setGroups(null)
    setSelected(new Set())
    setSelectionChecked(false)
    setInvoice(null)
    runKey.current = null
    setError('')
    setFilter(current => ({ ...current, [field]: value }))
  }

  const valid = filter.customer_id.trim() && filter.start && filter.end && filter.start <= filter.end
    && /^(?:[0-9]|1[0-9])$/.test(filter.branch_number)

  async function load(kind: 'preview' | 'selection' | 'pdf' | 'run'): Promise<void> {
    if (!valid || active.current || ((kind === 'pdf' || kind === 'selection' || kind === 'run') && !groups?.length)
      || ((kind === 'selection' || kind === 'run') && !selected.size) || (kind === 'run' && !selectionChecked)) return
    const controller = new AbortController()
    active.current = controller
    const { signal } = controller
    setBusy(kind)
    setError('')
    const body = { ...filter, customer_id: filter.customer_id.trim(), branch_number: Number(filter.branch_number) }
    try {
      if (kind === 'preview') {
        setGroups(null)
        setSelected(new Set())
        setSelectionChecked(false)
        setInvoice(null)
        runKey.current = null
        const { data } = await apiClient.post<Group[]>(`${endpoint  }invoice-preview`, body, { signal })
        if (signal.aborted) return
        if (!Array.isArray(data) || data.some(g => g.customer_id !== body.customer_id || g.branch_number !== body.branch_number)) {
          throw new Error('Auswahl stimmt nicht überein')
        }
        setGroups(data)
      } else if (kind === 'selection' || kind === 'run') {
        const deliveries = [...new Map((groups ?? []).flatMap(group => group.items)
          .filter(item => selected.has(item.delivery_id))
          .map(item => [item.delivery_id, { delivery_id: item.delivery_id, expected_version: item.version }])).values()]
        if (kind === 'run') {
          runKey.current ??= crypto.randomUUID()
          const { data } = await apiClient.post<{ invoice_id: string, doc_number: string | null }>(
            `${endpoint  }invoice-run`, { ...body, deliveries, idempotency_key: runKey.current }, { signal })
          if (signal.aborted) return
          setInvoice(data)
          setGroups(null)
          setSelected(new Set())
          setSelectionChecked(false)
          toast.success(`Rechnung ${data.doc_number ?? ''} erzeugt (noch nicht gebucht)`.replace('  ', ' '))
          return
        }
        const { data } = await apiClient.post<Group>(`${endpoint  }invoice-selection`, { ...body, deliveries }, { signal })
        if (signal.aborted) return
        const returned = new Set(data.items.map(item => item.delivery_id))
        if (data.customer_id !== body.customer_id || data.branch_number !== body.branch_number
          || returned.size !== selected.size || [...selected].some(id => !returned.has(id))) {
          throw new Error('Auswahl stimmt nicht ueberein')
        }
        runKey.current = crypto.randomUUID()
        setSelectionChecked(true)
      } else {
        const { data } = await apiClient.post<Blob>(`${endpoint  }invoice-control.pdf`, body, { responseType: 'blob', signal })
        if (signal.aborted) return
        if (!(data instanceof Blob) || !data.size || data.type.split(';')[0] !== 'application/pdf') {
          throw new Error('Ungültiger Probedruck')
        }
        const url = URL.createObjectURL(data)
        try {
          const link = document.createElement('a')
          link.href = url
          link.download = 'mengenkontrolle.pdf'
          link.click()
        } finally {
          window.setTimeout(() => URL.revokeObjectURL(url), 1000)
        }
      }
    } catch (cause) {
      if (!signal.aborted) {
        setGroups(null)
        setSelected(new Set())
        setSelectionChecked(false)
        if (kind === 'run') {
          const status = (cause as { response?: { status?: number } })?.response?.status
          const text = status === 409
            ? 'Auswahl ist nicht mehr aktuell. Bitte Mengen erneut prüfen.'
            : 'Rechnung konnte nicht erzeugt werden. Bitte Auswahl und Berechtigung prüfen.'
          setError(text)
          toast.error(text)
        } else {
          setError('Mengenkontrolle nicht verfügbar. Bitte Auswahl und Berechtigung prüfen.')
        }
      }
    } finally {
      if (active.current === controller) {
        active.current = null
        setBusy(null)
      }
    }
  }

  return (
    <form className="space-y-4" onSubmit={event => { event.preventDefault(); void load('preview') }}>
      <div className="grid gap-3 text-sm sm:grid-cols-2 lg:grid-cols-4">
        <QueryClientProvider client={lookupClient}>
          <LookupField
            field={{ key: 'vk05-customer', label: 'Kunde', componentKind: 'lookup', dataPath: 'customer_id',
              order: 0, required: true, readOnly: false, visible: true, minSearchChars: 2,
              placeholder: 'Suchbegriff, Nummer oder Name', helpText: 'Treffer auswählen. Namenssuche ab drei Zeichen.' }}
            lookupEndpoint="/api/v1/belege/sales_invoice/partner-auswahl"
            currentOnly
            value={filter.customer_id}
            onSelect={value => change('customer_id', value)}
          />
        </QueryClientProvider>
        <label>Niederlassung (0–19)<Input type="number" min={0} max={19} required value={filter.branch_number}
          onChange={event => change('branch_number', event.target.value)} /></label>
        <label>Belegdatum von<Input type="date" required value={filter.start}
          onChange={event => change('start', event.target.value)} /></label>
        <label>Belegdatum bis<Input type="date" required min={filter.start} value={filter.end}
          onChange={event => change('end', event.target.value)} /></label>
      </div>
      {filter.start > filter.end && filter.end && <p role="alert">Das Enddatum liegt vor dem Beginn.</p>}
      <div className="flex flex-wrap gap-2">
        <Button type="submit" disabled={!valid || !!busy}>{busy === 'preview' ? 'Lädt…' : 'Mengen prüfen'}</Button>
        <Button type="button" variant="outline" disabled={!groups?.length || !!busy} onClick={() => void load('pdf')}>
          {busy === 'pdf' ? 'PDF wird erstellt…' : 'Probedruck als PDF'}
        </Button>
        <Button type="button" variant="outline" disabled={!selected.size || !!busy}
          onClick={() => void load('selection')}>
          {busy === 'selection' ? 'Prüft…' : 'Auswahl erneut prüfen'}
        </Button>
        <Button type="button" disabled={!selectionChecked || !selected.size || !!busy}
          onClick={() => void load('run')}>
          {busy === 'run' ? 'Rechnung wird erzeugt…' : 'Rechnung erzeugen'}
        </Button>
      </div>
      {invoice && <p role="status">Rechnung {invoice.doc_number ?? ''} erzeugt (noch nicht gebucht) ·{' '}
        <Link className="underline" to={`/verkauf/rechnung/${invoice.invoice_id}`}>Rechnung öffnen</Link></p>}
      {error && <p role="alert">{error}</p>}
      {groups?.length === 0 && <p role="status">Keine offenen Lieferpositionen für diese Auswahl.</p>}
      {selectionChecked && <p role="status">Auswahl aktuell geprüft. Vor der Übernahme wird erneut geprüft.</p>}
      {groups?.map(group => <Results key={group.currency} group={group} selected={selected}
        onToggle={(deliveryId, checked) => setSelected(current => {
          setSelectionChecked(false)
          const next = new Set(current)
          if (checked) next.add(deliveryId)
          else next.delete(deliveryId)
          return next
        })} />)}
    </form>
  )
}

export function InvoiceControl(): JSX.Element | null {
  const { user } = useAuth()
  const tenant = tenantFromToken(auth.getAccessToken())
  const screens = permissions.screens
  if (!tenant || !user?.sub || !user.roles?.some(role => screens['beleg/sales-invoice']['belege.bearbeiten'].includes(role))
    || !user.roles.some(role => screens['beleg/sales-delivery']['belege.lesen'].includes(role))) return null
  return (
    <Dialog key={JSON.stringify([tenant, user.sub])}>
      <DialogTrigger asChild><Button type="button" variant="outline">Sammelfakturierung prüfen</Button></DialogTrigger>
      <DialogContent className="max-h-[90vh] overflow-y-auto sm:max-w-5xl">
        <DialogHeader>
          <DialogTitle>Offene Liefermengen</DialogTitle>
          <DialogDescription>Es wird nichts reserviert oder gebucht. Der Probedruck liest die Mengen erneut und kann von der Vorschau abweichen.</DialogDescription>
        </DialogHeader>
        <ControlForm />
      </DialogContent>
    </Dialog>
  )
}

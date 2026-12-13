import { useEffect, useRef, useState } from 'react'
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

function Results({ group }: { group: Group }): JSX.Element {
  return (
    <section className="space-y-2">
      <h3 className="font-semibold">{group.currency} · {group.items.length} Positionen</h3>
      <div className="overflow-x-auto">
        <table className="w-full whitespace-nowrap text-left text-sm tabular-nums">
          <thead><tr className="border-b text-muted-foreground">
            <th>Datum</th><th>Lieferschein / Pos.</th><th>Artikel</th>
            <th className="text-right">Geliefert</th><th className="text-right">Zugeordnet</th>
            <th className="text-right">Offen</th><th className="pl-2">Einheit</th>
          </tr></thead>
          <tbody>{group.items.map(item => (
            <tr key={item.item_id} className="border-b">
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
        .map(([unit, value]) => amount(value) + ' ' + unit).join(' · ')}</p>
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
  const [busy, setBusy] = useState<'preview' | 'pdf' | null>(null)
  const [error, setError] = useState('')
  const active = useRef<AbortController | null>(null)
  useEffect(() => () => active.current?.abort(), [])

  function change(field: keyof typeof filter, value: string): void {
    active.current?.abort()
    active.current = null
    setBusy(null)
    setGroups(null)
    setError('')
    setFilter(current => ({ ...current, [field]: value }))
  }

  const valid = filter.customer_id.trim() && filter.start && filter.end && filter.start <= filter.end
    && /^(?:[0-9]|1[0-9])$/.test(filter.branch_number)

  async function load(kind: 'preview' | 'pdf'): Promise<void> {
    if (!valid || active.current || (kind === 'pdf' && !groups?.length)) return
    const controller = new AbortController()
    active.current = controller
    const { signal } = controller
    setBusy(kind)
    setError('')
    const body = { ...filter, customer_id: filter.customer_id.trim(), branch_number: Number(filter.branch_number) }
    try {
      if (kind === 'preview') {
        setGroups(null)
        const { data } = await apiClient.post<Group[]>(endpoint + 'invoice-preview', body, { signal })
        if (signal.aborted) return
        if (!Array.isArray(data) || data.some(g => g.customer_id !== body.customer_id || g.branch_number !== body.branch_number)) {
          throw new Error('Auswahl stimmt nicht überein')
        }
        setGroups(data)
      } else {
        const { data } = await apiClient.post<Blob>(endpoint + 'invoice-control.pdf', body, { responseType: 'blob', signal })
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
    } catch {
      if (!signal.aborted) {
        setGroups(null)
        setError('Mengenkontrolle nicht verfügbar. Bitte Auswahl und Berechtigung prüfen.')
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
      </div>
      {error && <p role="alert">{error}</p>}
      {groups?.length === 0 && <p role="status">Keine offenen Lieferpositionen für diese Auswahl.</p>}
      {groups?.map(group => <Results key={group.currency} group={group} />)}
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

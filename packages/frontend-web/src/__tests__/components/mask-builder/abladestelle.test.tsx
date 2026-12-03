import { afterEach, describe, expect, it, vi } from 'vitest'
import * as domMatchers from '@testing-library/jest-dom/matchers'
import { render, screen, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { useState, type ReactNode } from 'react'
import { apiClient } from '@/lib/api-client'
import { FieldRenderer } from '@/components/mask-builder/renderers/FieldRenderer'
import { TableFieldRenderer } from '@/components/mask-builder/renderers/TableFieldRenderer'
import { BezugsKontext, mitBezug } from '@/components/mask-builder/runtime/BezugsKontext'
import type { ScreenFieldDefinition } from '@/components/mask-builder/schema'

expect.extend(domMatchers)
afterEach(() => vi.restoreAllMocks())

const WEG = '/api/v1/belege/sales_delivery/abladestellen?partner={partner}'
const feld: ScreenFieldDefinition = {
  key: 'lieferung__abladestelle', label: 'Abladestelle', type: 'lookup', minSearchChars: 1, suggestOnFocus: true,
  lookupEndpoint: WEG, createEndpoint: WEG, createLabel: 'Neue Abladestelle',
  createFields: [{ key: 'name_1', label: 'Name', type: 'text', required: true },
    { key: 'city', label: 'Ort', type: 'text', required: true }],
}

function Umgebung({ partner, children }: { partner?: string; children: ReactNode }): JSX.Element {
  return <QueryClientProvider client={new QueryClient({ defaultOptions: { queries: { retry: false } } })}>
    <BezugsKontext.Provider value={{ partner }}>{children}</BezugsKontext.Provider>
  </QueryClientProvider>
}

function Feld({ beobachter }: { beobachter: (wert: unknown) => void }): JSX.Element {
  const [wert, setWert] = useState<unknown>('')
  return <FieldRenderer field={feld} value={wert} voiceEnabled={false} onChange={(neu) => { beobachter(neu); setWert(neu) }} />
}

describe('Abladestelle im Belegkopf', () => {
  it('setzt den Partner in den Suchweg ein und sucht ohne Partner nicht', () => {
    expect(mitBezug(WEG, { customer_id: 'kd 1' }, {})).toBe('/api/v1/belege/sales_delivery/abladestellen?partner=kd%201')
    expect(mitBezug(WEG, {}, { partner: 'kd-2' })).toBe('/api/v1/belege/sales_delivery/abladestellen?partner=kd-2')
    expect(mitBezug(WEG, {}, {})).toBeUndefined()
    expect(mitBezug('/api/v1/x', {}, {})).toBe('/api/v1/x')
  })

  it('zeigt beim Fokussieren die Vorschlaege des Partners, zuletzt benutzte zuerst', async () => {
    const user = userEvent.setup()
    const get = vi.spyOn(apiClient, 'get').mockResolvedValue({ data: { items: [
      { value: 'adr-2', label: 'Silo Sued, Weg 3, 26600 Ihlow · zuletzt 23.11.2026' },
      { value: 'adr-1', label: 'Stall Nord, Weg 2, 26600 Wiesmoor' }] } } as never)
    const beobachter = vi.fn()
    render(<Umgebung partner="kd-abl"><Feld beobachter={beobachter} /></Umgebung>)
    expect(screen.queryByRole('option')).not.toBeInTheDocument()
    await user.click(screen.getByLabelText('Abladestelle'))
    await user.click(await screen.findByRole('option', { name: /Silo Sued/ }))
    expect(beobachter).toHaveBeenCalledWith('adr-2')
    expect(get.mock.calls[0][0]).toBe('/api/v1/belege/sales_delivery/abladestellen?partner=kd-abl')
    expect(screen.getByLabelText('Abladestelle')).toHaveValue('Silo Sued, Weg 3, 26600 Ihlow · zuletzt 23.11.2026')
  })

  it('zeigt fuer eine gespeicherte Abladestelle die Bezeichnung statt der Kennung', async () => {
    vi.spyOn(apiClient, 'get').mockResolvedValue({ data: { items: [{ value: 'adr-1', label: 'Stall Nord, Wiesmoor' }] } } as never)
    render(<Umgebung partner="kd-abl"><FieldRenderer field={feld} value="adr-1" voiceEnabled={false} onChange={vi.fn()} /></Umgebung>)
    await waitFor(() => expect(screen.getByLabelText('Abladestelle')).toHaveValue('Stall Nord, Wiesmoor'))
    expect(screen.queryByRole('option')).not.toBeInTheDocument()
  })

  it('ohne Partner bittet das Feld zuerst um den Partner', () => {
    render(<Umgebung><Feld beobachter={vi.fn()} /></Umgebung>)
    expect(screen.getByLabelText('Abladestelle')).toHaveAttribute('placeholder', 'Erst den Partner wählen')
    expect(screen.queryByRole('button', { name: 'Neue Abladestelle' })).not.toBeInTheDocument()
  })

  it('legt eine neue Abladestelle an und uebernimmt sie', async () => {
    const user = userEvent.setup()
    vi.spyOn(apiClient, 'get').mockResolvedValue({ data: { items: [] } } as never)
    const post = vi.spyOn(apiClient, 'post').mockResolvedValue({ data: { value: 'adr-neu', label: 'Weide West, Ihlow' } } as never)
    const beobachter = vi.fn()
    render(<Umgebung partner="kd-abl"><Feld beobachter={beobachter} /></Umgebung>)
    await user.click(screen.getByRole('button', { name: 'Neue Abladestelle' }))
    const speichern = screen.getByTestId('schnellanlage-speichern')
    expect(speichern).toBeDisabled()
    await user.type(screen.getByLabelText(/^Name/), 'Weide West')
    await user.type(screen.getByLabelText(/^Ort/), 'Ihlow')
    await user.click(speichern)
    await waitFor(() => expect(beobachter).toHaveBeenCalledWith('adr-neu'))
    expect(post).toHaveBeenCalledWith('/api/v1/belege/sales_delivery/abladestellen?partner=kd-abl',
      { name_1: 'Weide West', city: 'Ihlow' })
    expect(screen.getByLabelText('Abladestelle')).toHaveValue('Weide West, Ihlow')
  })

  it('meldet eine gescheiterte Anlage im Dialog', async () => {
    const user = userEvent.setup()
    vi.spyOn(apiClient, 'get').mockResolvedValue({ data: { items: [] } } as never)
    vi.spyOn(apiClient, 'post').mockRejectedValue(new Error('Keine Berechtigung'))
    render(<Umgebung partner="kd-abl"><Feld beobachter={vi.fn()} /></Umgebung>)
    await user.click(screen.getByRole('button', { name: 'Neue Abladestelle' }))
    await user.type(screen.getByLabelText(/^Name/), 'Weide West')
    await user.type(screen.getByLabelText(/^Ort/), 'Ihlow')
    await user.click(screen.getByTestId('schnellanlage-speichern'))
    expect(await screen.findByRole('alert')).toHaveTextContent('Keine Berechtigung')
  })
})

describe('Positionsvorbelegung im Dialog "Beleg bearbeiten"', () => {
  it('nimmt den Partner aus dem offenen Beleg', async () => {
    const user = userEvent.setup()
    const get = vi.spyOn(apiClient, 'get').mockImplementation(async (url: string) => (url.endsWith('artikel-auswahl')
      ? { data: { items: [{ value: 'BA-1', label: 'BA-1' }] } } : { data: { article_number: 'BA-1' } }) as never)
    const tabelle: ScreenFieldDefinition = { key: 'items', label: 'Positionen', type: 'table', rowFields: [
      { key: 'article_number', label: 'Artikel', type: 'lookup', lookupEndpoint: '/api/v1/belege/sales_offer/artikel-auswahl',
        fillEndpoint: '/api/v1/belege/sales_offer/artikel-vorbelegung' }] }
    function Tabelle(): JSX.Element {
      const [zeilen, setZeilen] = useState<unknown>([{}])
      return <TableFieldRenderer field={tabelle} value={zeilen} onChange={setZeilen}
        renderCell={() => null} />
    }
    render(<Umgebung partner="kd-beleg"><Tabelle /></Umgebung>)
    await user.type(screen.getByLabelText('Artikel, Zeile 1'), 'ba')
    await user.click(await screen.findByRole('option', { name: 'BA-1' }))
    await waitFor(() => expect(get).toHaveBeenCalledWith('/api/v1/belege/sales_offer/artikel-vorbelegung',
      { params: { artikel: 'BA-1', partner: 'kd-beleg', menge: 1 } }))
  })
})

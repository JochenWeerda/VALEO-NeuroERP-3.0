import { afterEach, describe, expect, it, vi } from 'vitest'
import * as domMatchers from '@testing-library/jest-dom/matchers'
import { render, screen, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { useState } from 'react'
import { apiClient } from '@/lib/api-client'
import { TableFieldRenderer } from '@/components/mask-builder/renderers/TableFieldRenderer'
import { FieldRenderer } from '@/components/mask-builder/renderers/FieldRenderer'
import { validTableInputStructure } from '@/components/mask-builder/runtime/table-input-contract'
import {
  vorbelegungAnwenden, vorbelegungHinweise, type PositionsVorbelegung,
} from '@/components/mask-builder/runtime/positions-vorbelegung'
import type { ScreenFieldDefinition } from '@/components/mask-builder/schema'

expect.extend(domMatchers)
afterEach(() => vi.restoreAllMocks())

const daten: PositionsVorbelegung = {
  article_number: 'BA-4711', description: 'Milchleistungsfutter 18/4', unit: 'dt', tax_code: '1', charge: 'CH-FRUEH',
  chargenpflicht: true, chargen: [{ charge: 'CH-FRUEH', mhd: '2027-01-15', menge: 5, einheit: 'dt' }],
  lagerplatz: 'HL-T',
  letzter_preis_erhalten: { preis: 30, rabatt_prozent: 2, einheit: 'dt', belegart: 'sales_invoice', beleg_nr: 'RE-1', datum: '2026-11-20' },
  letzter_preis_angeboten: null,
  preis: { unit_price: 32.5, discount_percent: 0, quelle: 'base' },
}

describe('Vorbelegung der Position', () => {
  it('uebernimmt nur in vorhandene Spalten und laesst die Menge stehen', () => {
    const spalten = new Set(['article_number', 'description', 'quantity', 'unit', 'charge', 'lagerplatz'])
    expect(vorbelegungAnwenden({ quantity: 3, description: 'alt' }, daten, spalten)).toEqual({
      quantity: 3, article_number: 'BA-4711', description: 'Milchleistungsfutter 18/4', unit: 'dt', charge: 'CH-FRUEH',
      lagerplatz: 'HL-T' })
    const mitPreis = vorbelegungAnwenden({}, daten, new Set(['article_number', 'unit_price', 'discount_percent', 'tax_code']))
    expect(mitPreis).toMatchObject({ unit_price: 32.5, discount_percent: 0, tax_code: '1' })
    expect(vorbelegungAnwenden({}, { ...daten, preis: { unit_price: null, discount_percent: null, quelle: null } },
      new Set(['unit_price']))).toEqual({})
  })

  it('zeigt letzten Preis und Chargen; warnt ohne Charge und ohne Preis', () => {
    const texte = vorbelegungHinweise(daten).map(h => h.text)
    expect(texte[0]).toMatch(/^Zuletzt erhalten: 30,00\s€\/dt −2 % am 20\.11\.2026 \(Rechnung RE-1\)$/)
    expect(texte[1]).toBe('Chargenpflichtig – Vorschlag nach MHD: CH-FRUEH (MHD 15.01.2027), 5 dt')
    const warnungen = vorbelegungHinweise({ ...daten, chargen: [], preis: { unit_price: null, discount_percent: null,
      quelle: null, fehler: 'Preisliste nicht lesbar' } }).filter(h => h.warnung).map(h => h.text)
    expect(warnungen).toEqual(['Kein Preisvorschlag: Preisliste nicht lesbar',
      'Chargenpflichtig – keine Charge am Lager. Bitte Charge angeben.'])
  })

  it('nennt die Kursangabe eines umgerechneten Preises', () => {
    const texte = vorbelegungHinweise({ ...daten, preis: { unit_price: 35.28, discount_percent: 0, quelle: 'base',
      umrechnung: '1 EUR = 1,0856 USD, EZB Euro-Referenzkurs, 02.12.2026' } }).map(h => h.text)
    expect(texte).toContain('Preis umgerechnet: 1 EUR = 1,0856 USD, EZB Euro-Referenzkurs, 02.12.2026')
  })

  it('laesst eine Suchzelle nur mit eigenem API-Suchweg zu', () => {
    const tabelle = (spalte: Partial<ScreenFieldDefinition>): ScreenFieldDefinition => ({
      key: 'items', label: 'Positionen', type: 'table', rowFields: [{ key: 'article_number', label: 'Artikel', type: 'lookup', ...spalte }] })
    expect(validTableInputStructure(tabelle({ lookupEndpoint: '/api/v1/belege/sales_offer/artikel-auswahl' }), [])).toBe(true)
    expect(validTableInputStructure(tabelle({}), [])).toBe(false)
    expect(validTableInputStructure(tabelle({ lookupEndpoint: 'https://fremd.example/suche' }), [])).toBe(false)
    expect(validTableInputStructure(tabelle({ lookupEndpoint: '/api/x', fillEndpoint: '//fremd' }), [])).toBe(false)
  })
})

describe('Artikelwahl in der Positionstabelle', () => {
  const feld: ScreenFieldDefinition = {
    key: 'items', label: 'Positionen', type: 'table', tableEditing: { allowAdd: true, allowDelete: true },
    rowFields: [
      { key: 'article_number', label: 'Artikel', type: 'lookup', minSearchChars: 2,
        lookupEndpoint: '/api/v1/belege/sales_offer/artikel-auswahl', fillEndpoint: '/api/v1/belege/sales_offer/artikel-vorbelegung' },
      { key: 'description', label: 'Bezeichnung', type: 'text' },
      { key: 'quantity', label: 'Menge', type: 'number' },
      { key: 'unit', label: 'Einheit', type: 'text' },
      { key: 'unit_price', label: 'Einzelpreis', type: 'currency' },
    ],
  }

  function Tabelle({ beobachter }: { beobachter: (zeilen: unknown) => void }): JSX.Element {
    const [zeilen, setZeilen] = useState<unknown>([{ quantity: 4 }])
    return <TableFieldRenderer field={feld} value={zeilen} onChange={next => { beobachter(next); setZeilen(next) }}
      renderCell={(column, wert, change) => <FieldRenderer field={column} value={wert} onChange={change} voiceEnabled={false} />} />
  }

  it('fuellt die Zeile nach der Wahl vor und zeigt die Hinweise', async () => {
    const user = userEvent.setup()
    const get = vi.spyOn(apiClient, 'get').mockImplementation(async (url: string) => (url.endsWith('artikel-auswahl')
      ? { data: { items: [{ value: 'BA-4711', label: 'Mueller MLF · BA-4711 · Milchleistungsfutter 18/4' }] } }
      : { data: daten }) as never)
    const beobachter = vi.fn()
    render(<QueryClientProvider client={new QueryClient({ defaultOptions: { queries: { retry: false } } })}>
      <Tabelle beobachter={beobachter} /></QueryClientProvider>)
    await user.type(screen.getByLabelText('Artikel, Zeile 1'), 'mue')
    await user.click(await screen.findByRole('option', { name: /BA-4711/ }))
    await waitFor(() => expect(beobachter).toHaveBeenLastCalledWith([{ quantity: 4, article_number: 'BA-4711',
      description: 'Milchleistungsfutter 18/4', unit: 'dt', unit_price: 32.5 }]))
    expect(get).toHaveBeenCalledWith('/api/v1/belege/sales_offer/artikel-vorbelegung',
      { params: { artikel: 'BA-4711', partner: undefined, menge: 4 } })
    expect(screen.getByTestId('items-hinweis-0')).toHaveTextContent('Zuletzt erhalten')
  })

  it('meldet eine gescheiterte Vorbelegung an der Zeile', async () => {
    const user = userEvent.setup()
    vi.spyOn(apiClient, 'get').mockImplementation(async (url: string) => {
      if (url.endsWith('artikel-auswahl')) return { data: { items: [{ value: 'BA-4711', label: 'BA-4711' }] } } as never
      throw new Error('Artikel im Mandanten nicht gefunden')
    })
    render(<QueryClientProvider client={new QueryClient({ defaultOptions: { queries: { retry: false } } })}>
      <Tabelle beobachter={vi.fn()} /></QueryClientProvider>)
    await user.type(screen.getByLabelText('Artikel, Zeile 1'), 'ba')
    await user.click(await screen.findByRole('option', { name: 'BA-4711' }))
    expect(await screen.findByText(/Keine Vorbelegung/)).toBeInTheDocument()
  })
})

describe('Positionsfelder als Auswahl', () => {
  const feld: ScreenFieldDefinition = {
    key: 'items', label: 'Positionen', type: 'table',
    rowFields: [
      { key: 'article_number', label: 'Artikel', type: 'text' },
      { key: 'charge', label: 'Charge', type: 'lookup', minSearchChars: 1, suggestOnFocus: true,
        lookupEndpoint: '/api/v1/belege/sales_delivery/positionsauswahl/charge?artikel={article_number}' },
      { key: 'contract_ref', label: 'Kontrakt', type: 'lookup', minSearchChars: 1, suggestOnFocus: true,
        lookupEndpoint: '/api/v1/belege/sales_delivery/positionsauswahl/kontrakt?partner={partner}' },
    ],
  }

  function Tabelle({ start, beobachter }: { start: Record<string, unknown>[]; beobachter: (z: unknown) => void }): JSX.Element {
    const [zeilen, setZeilen] = useState<unknown>(start)
    return <TableFieldRenderer field={feld} value={zeilen} onChange={next => { beobachter(next); setZeilen(next) }}
      renderCell={(column, wert, change) => <FieldRenderer field={column} value={wert} onChange={change} voiceEnabled={false} />} />
  }

  it('schlaegt die Chargen des Artikels der Zeile vor und uebernimmt die Wahl', async () => {
    const user = userEvent.setup()
    const get = vi.spyOn(apiClient, 'get').mockResolvedValue({ data: { items: [
      { value: 'CH-1', label: 'CH-1 · MHD 15.01.2027 · 5 dt' }] } } as never)
    const beobachter = vi.fn()
    render(<QueryClientProvider client={new QueryClient({ defaultOptions: { queries: { retry: false } } })}>
      <Tabelle start={[{ article_number: 'BA 1' }]} beobachter={beobachter} /></QueryClientProvider>)
    expect(screen.getByLabelText('Kontrakt, Zeile 1')).toHaveAttribute('placeholder', 'Erst den Partner wählen')
    await user.click(screen.getByLabelText('Charge, Zeile 1'))
    await user.click(await screen.findByRole('option', { name: /CH-1/ }))
    expect(beobachter).toHaveBeenLastCalledWith([{ article_number: 'BA 1', charge: 'CH-1' }])
    expect(get.mock.calls[0][0]).toBe('/api/v1/belege/sales_delivery/positionsauswahl/charge?artikel=BA%201')
  })

  it('sucht ohne Artikel keine Chargen', () => {
    const get = vi.spyOn(apiClient, 'get')
    render(<QueryClientProvider client={new QueryClient()}><Tabelle start={[{}]} beobachter={vi.fn()} /></QueryClientProvider>)
    expect(screen.getByLabelText('Charge, Zeile 1')).toHaveAttribute('placeholder', 'Erst den Artikel wählen')
    expect(get).not.toHaveBeenCalled()
  })
})

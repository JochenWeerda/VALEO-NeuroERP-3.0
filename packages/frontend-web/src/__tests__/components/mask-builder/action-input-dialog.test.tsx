import { fireEvent, render, screen, waitFor } from '@testing-library/react'
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import type { ReactNode } from 'react'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import { ActionInputDialog } from '@/components/mask-builder/renderers/ActionInputDialog'
import type { ScreenActionDefinition } from '@/components/mask-builder/schema'

const mocks = vi.hoisted(() => ({ get: vi.fn() }))
vi.mock('@/lib/api-client', () => ({ apiClient: { get: mocks.get } }))

// Die Eingaben einer Aktion stehen in der Screen Definition; der Mask-Builder
// zeichnet sie. Keine handgebaute Eingabemaske je Aktion.
const WARENEINGANG: ScreenActionDefinition = {
  key: 'wareneingang',
  label: 'Wareneingang buchen',
  commandEndpoint: '/api/v1/einkauf/anlieferavis/{entity_id}/actions/wareneingang',
  inputFields: [
    { key: 'lieferschein_nr', label: 'Lieferschein-Nr.', type: 'text', required: true },
    {
      key: 'lager_id',
      label: 'Lager',
      type: 'select',
      required: true,
      optionsSource: { endpoint: '/api/v1/inventory/warehouses', valueKey: 'id', labelKey: 'name' },
    },
    { key: 'bemerkung', label: 'Bemerkung', type: 'textarea' },
  ],
}

function mitAbfragen(kind: ReactNode) {
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } })
  return <QueryClientProvider client={client}>{kind}</QueryClientProvider>
}

beforeEach(() => {
  vi.clearAllMocks()
  mocks.get.mockResolvedValue({ data: { items: [{ id: 'l-1', name: 'Silo Nord' }, { id: 'l-2', name: 'Halle 2' }] } })
})

describe('ActionInputDialog', () => {
  it('übergibt die gewählte Artikel-ID und Menge einer Umlagerungsposition', async () => {
    const onSubmit = vi.fn()
    mocks.get.mockResolvedValue({ data: [{ value: 'artikel-7', label: 'ART-07 · Weizen (kg)' }] })
    const action: ScreenActionDefinition = { key: 'anlegen', label: 'Umlagerung anlegen', inputFields: [{
      key: 'lines', label: 'Positionen', type: 'table', required: true,
      tableEditing: { allowAdd: true }, rowFields: [
        { key: 'article_id', label: 'Artikel', type: 'lookup', required: true, lookupEndpoint: '/api/v1/articles/lookup' },
        { key: 'quantity', label: 'Menge', type: 'number', required: true },
      ],
    }] }
    render(mitAbfragen(<ActionInputDialog action={action} open onCancel={vi.fn()} onSubmit={onSubmit} />))
    fireEvent.click(screen.getByRole('button', { name: 'Zeile hinzufügen' }))
    fireEvent.change(screen.getByRole('combobox', { name: /Artikel/ }), { target: { value: 'Weizen' } })
    fireEvent.click(await screen.findByRole('option', { name: 'ART-07 · Weizen (kg)' }))
    fireEvent.change(screen.getByRole('spinbutton', { name: /Menge/ }), { target: { value: '12' } })
    fireEvent.click(screen.getByRole('button', { name: 'Weiter' }))
    expect(onSubmit).toHaveBeenCalledWith({ lines: [{ article_id: 'artikel-7', quantity: 12 }] })
  })

  it('zeichnet die Felder der Aktion aus der Screen Definition', async () => {
    render(mitAbfragen(<ActionInputDialog action={WARENEINGANG} open onCancel={vi.fn()} onSubmit={vi.fn()} />))
    expect(screen.getByRole('dialog', { name: 'Wareneingang buchen' })).toBeInTheDocument()
    expect(screen.getByLabelText(/Lieferschein-Nr\./)).toBeInTheDocument()
    expect(screen.getByLabelText(/Bemerkung/)).toBeInTheDocument()
    // Optionen aus der deklarierten Quelle, nicht fest verdrahtet.
    await waitFor(() => expect(screen.getByRole('option', { name: 'Silo Nord' })).toBeInTheDocument())
    expect(mocks.get).toHaveBeenCalledWith('/api/v1/inventory/warehouses')
  })

  it('haelt bei fehlenden Pflichtfeldern an und zeigt, was fehlt', async () => {
    const onSubmit = vi.fn()
    render(mitAbfragen(<ActionInputDialog action={WARENEINGANG} open onCancel={vi.fn()} onSubmit={onSubmit} />))
    fireEvent.click(screen.getByRole('button', { name: 'Weiter' }))
    expect(onSubmit).not.toHaveBeenCalled()
    expect(await screen.findAllByText(/ist ein Pflichtfeld/)).not.toHaveLength(0)
  })

  it('gibt die Eingaben weiter', async () => {
    const onSubmit = vi.fn()
    render(mitAbfragen(<ActionInputDialog action={WARENEINGANG} open onCancel={vi.fn()} onSubmit={onSubmit} />))
    await screen.findByRole('option', { name: 'Halle 2' })
    fireEvent.change(screen.getByLabelText(/Lieferschein-Nr\./), { target: { value: 'LS-4711' } })
    fireEvent.change(screen.getByRole('combobox', { name: 'Lager' }), { target: { value: 'l-2' } })
    fireEvent.click(screen.getByRole('button', { name: 'Weiter' }))
    expect(onSubmit).toHaveBeenCalledWith({ lieferschein_nr: 'LS-4711', lager_id: 'l-2' })
  })

  it('sendet deklarierte Zahlen typisiert, bewahrt Null und Textkennungen', () => {
    const onSubmit = vi.fn()
    const action: ScreenActionDefinition = { key: 'root', label: 'Budget', inputFields: [
      { key: 'tokens', label: 'Tokens', type: 'number', required: true },
      { key: 'max_children', label: 'Unterkontingente', type: 'number', required: true },
      { key: 'optional', label: 'Optional', type: 'number' },
      { key: 'reference', label: 'Kennung', type: 'text' },
    ] }
    render(mitAbfragen(<ActionInputDialog action={action} open onCancel={vi.fn()} onSubmit={onSubmit} />))
    fireEvent.change(screen.getByRole('spinbutton', { name: 'Tokens' }), { target: { value: '10000' } })
    fireEvent.change(screen.getByRole('spinbutton', { name: 'Unterkontingente' }), { target: { value: '0' } })
    fireEvent.change(screen.getByLabelText('Kennung'), { target: { value: '000051' } })
    fireEvent.click(screen.getByRole('button', { name: 'Weiter' }))
    expect(onSubmit).toHaveBeenCalledWith({ tokens: 10000, max_children: 0, reference: '000051' })
  })

  it('gruppiert Abschnitte und begrenzt die Dialoghoehe', () => {
    const action: ScreenActionDefinition = { key: 'edit', label: 'Bearbeiten', inputFields: [
      { key: 'name', label: 'Name', type: 'text', section: 'Stammdaten' },
      { key: 'email', label: 'E-Mail', type: 'text', section: 'Kontakt' },
    ] }
    render(mitAbfragen(<ActionInputDialog action={action} open onCancel={vi.fn()} onSubmit={vi.fn()} />))
    expect(screen.getByRole('group', { name: 'Stammdaten' })).toContainElement(screen.getByLabelText('Name'))
    expect(screen.getByRole('group', { name: 'Kontakt' })).toContainElement(screen.getByLabelText('E-Mail'))
    expect(screen.getByRole('dialog')).toHaveClass('max-h-[90vh]', 'overflow-y-auto')
  })

  it('sendet null fuer geleerte vorbelegte clearable Felder und behaelt Altverhalten', () => {
    const onSubmit = vi.fn()
    const action: ScreenActionDefinition = { key: 'edit', label: 'Bearbeiten', inputFields: [
      { key: 'email', label: 'E-Mail', type: 'text', clearable: true },
      { key: 'amount', label: 'Betrag', type: 'number', clearable: true },
      { key: 'empty', label: 'Leer', type: 'text', clearable: true },
      { key: 'legacy', label: 'Alt', type: 'text' },
    ] }
    render(mitAbfragen(<ActionInputDialog action={action} open initialValues={{ email: 'a@b.de', amount: 0, empty: '', legacy: 'x' }} onCancel={vi.fn()} onSubmit={onSubmit} />))
    fireEvent.change(screen.getByLabelText('E-Mail'), { target: { value: '' } })
    fireEvent.change(screen.getByLabelText('Betrag'), { target: { value: '' } })
    fireEvent.change(screen.getByLabelText('Alt'), { target: { value: '' } })
    fireEvent.click(screen.getByRole('button', { name: 'Weiter' }))
    expect(onSubmit).toHaveBeenCalledWith({ email: null, amount: null, legacy: '' })
  })

  it('Abbrechen gibt nichts weiter', () => {
    const onSubmit = vi.fn()
    const onCancel = vi.fn()
    render(mitAbfragen(<ActionInputDialog action={WARENEINGANG} open onCancel={onCancel} onSubmit={onSubmit} />))
    fireEvent.click(screen.getByRole('button', { name: 'Abbrechen' }))
    expect(onCancel).toHaveBeenCalled()
    expect(onSubmit).not.toHaveBeenCalled()
  })

  it('meldet, wenn die Optionsquelle nicht laedt', async () => {
    mocks.get.mockRejectedValue(new Error('503'))
    render(mitAbfragen(<ActionInputDialog action={WARENEINGANG} open onCancel={vi.fn()} onSubmit={vi.fn()} />))
    expect(await screen.findByText(/Lager: Auswahl nicht geladen/)).toBeInTheDocument()
  })
})

import { act, cleanup, fireEvent, render, screen, waitFor } from '@testing-library/react'
import { afterEach, beforeEach, expect, it, vi } from 'vitest'
import { InvoiceControl } from '@/components/sales/InvoiceControl'

const session = vi.hoisted(() => ({ tenant: 'T1', roles: ['SALES_BEARBEITEN'], get: vi.fn(), post: vi.fn() }))
vi.mock('@/hooks/useAuth', () => ({ useAuth: () => ({ user: { sub: 'U1', roles: session.roles } }) }))
vi.mock('@/lib/auth', () => ({ auth: { getAccessToken: () => 'x.' + btoa(JSON.stringify({ tenant_id: session.tenant })) + '.x' } }))
vi.mock('@/lib/api-client', () => ({ apiClient: { get: session.get, post: session.post } }))
vi.mock('@/app/routing/typed-router', () => ({
  Link: ({ to, children, className }: { to: string, children: unknown, className?: string }) =>
    <a href={to} className={className}>{children as never}</a>,
}))
vi.mock('sonner', () => ({ toast: { success: vi.fn(), error: vi.fn() } }))

const group = {
  customer_id: 'K1', branch_number: 0, currency: 'EUR', quantities_by_unit: { kg: '12.001', EH: '2.000' },
  items: [{ item_id: 'P1', delivery_id: 'D1', version: 4, doc_number: 'LS-8', line_number: 3,
    document_date: '2026-03-29T10:00:00Z',
    article_number: 'A1', description: 'Weizen', unit: 'kg', delivered_quantity: '13.000',
    allocated_quantity: '0.999', open_quantity: '12.001' }],
}
const click = (name: string): void => { fireEvent.click(screen.getByRole('button', { name })) }
const change = (label: string, value: string): void => {
  fireEvent.change(screen.getByLabelText(label), { target: { value } })
}
async function openControl() {
  const view = render(<InvoiceControl />)
  click('Sammelfakturierung prüfen')
  change('Kunde', ' Hof ')
  fireEvent.click(await screen.findByRole('option', { name: '1001 · Hof' }))
  change('Belegdatum von', '2026-03-29')
  change('Belegdatum bis', '2026-03-29')
  return view
}

beforeEach(() => {
  session.tenant = 'T1'
  session.roles = ['SALES_BEARBEITEN']
  session.get.mockReset().mockResolvedValue({ data: { items: [{ value: 'K1', label: '1001 · Hof' }] } })
  session.post.mockReset()
})
afterEach(() => { cleanup(); vi.restoreAllMocks(); vi.unstubAllGlobals() })

it('blendet die Kontrolle ohne Bearbeitungsrecht oder Mandant aus', () => {
  session.roles = ['SALES_LESEN']
  const view = render(<InvoiceControl />)
  expect(screen.queryByRole('button')).toBeNull()
  session.roles = ['SALES_ADMIN']
  session.tenant = ''
  view.rerender(<InvoiceControl />)
  expect(screen.queryByRole('button')).toBeNull()
  expect(session.post).not.toHaveBeenCalled()
})

it('bewahrt Dezimalstellen, trennt Währungen und lädt nur das PDF derselben Auswahl', async () => {
  const create = vi.fn(() => 'blob:kontrolle')
  const download = vi.spyOn(HTMLAnchorElement.prototype, 'click').mockImplementation(() => {})
  const revoke = vi.fn()
  vi.stubGlobal('URL', class extends URL { static createObjectURL = create; static revokeObjectURL = revoke })
  const pdf = new Blob(['%PDF-1.4'], { type: 'application/pdf' })
  session.post.mockResolvedValueOnce({ data: [group, { ...group, currency: 'CHF' }] }).mockResolvedValueOnce({ data: pdf })
  await openControl()
  click('Mengen prüfen')
  expect(await screen.findAllByText('12,001')).toHaveLength(2)
  expect(screen.getAllByText('LS-8 / 3')).toHaveLength(2)
  expect(screen.getByText(/^CHF ·/)).toBeTruthy()
  expect(screen.getAllByText(/12,001 kg · 2,000 EH/)).toHaveLength(2)
  const filter = { customer_id: 'K1', branch_number: 0, start: '2026-03-29', end: '2026-03-29' }
  expect(session.post).toHaveBeenNthCalledWith(1, '/api/v1/sales/o2c/invoice-preview', filter, expect.anything())
  click('Probedruck als PDF')
  await waitFor(() => expect(download).toHaveBeenCalledOnce())
  expect(create).toHaveBeenCalledWith(pdf)
  expect(session.post).toHaveBeenNthCalledWith(2, '/api/v1/sales/o2c/invoice-control.pdf', filter,
    expect.objectContaining({ responseType: 'blob' }))
  change('Kunde', 'K2')
  expect(screen.queryByText(/^CHF ·/)).toBeNull()
  expect(screen.getByRole('button', { name: 'Probedruck als PDF' }).hasAttribute('disabled')).toBe(true)
  await waitFor(() => expect(revoke).toHaveBeenCalledWith('blob:kontrolle'), { timeout: 2000 })
})

it('wählt pro Lieferschein und summiert dessen Positionen ohne Schreibanforderung', async () => {
  const selectionGroup = {
    ...group,
    quantities_by_unit: { kg: '3.001', EH: '3.000' },
    items: [
      { ...group.items[0], item_id: 'P1', delivery_id: 'D1', doc_number: 'LS-8', line_number: 1,
        unit: 'kg', open_quantity: '1.001' },
      { ...group.items[0], item_id: 'P2', delivery_id: 'D1', doc_number: 'LS-8', line_number: 2,
        unit: 'kg', open_quantity: '2.000' },
      { ...group.items[0], item_id: 'P3', delivery_id: 'D2', version: 5, doc_number: 'LS-9', line_number: 1,
        unit: 'EH', open_quantity: '3.000' },
    ],
  }
  session.post
    .mockResolvedValueOnce({ data: [selectionGroup] })
    .mockResolvedValueOnce({ data: [{ ...selectionGroup, branch_number: 1 }] })
  await openControl()
  click('Mengen prüfen')
  expect(await screen.findAllByRole('checkbox')).toHaveLength(2)
  expect(screen.getByText('Keine Lieferscheine ausgewählt.')).toBeTruthy()

  fireEvent.click(screen.getByRole('checkbox', { name: 'Lieferschein LS-8 auswählen' }))
  expect(screen.getByText(/1 Lieferschein ausgewählt · 3,001 kg/)).toBeTruthy()
  expect(screen.getAllByRole('row').filter(row => row.className.includes('bg-muted'))).toHaveLength(2)

  fireEvent.click(screen.getByRole('checkbox', { name: 'Lieferschein LS-9 auswählen' }))
  expect(screen.getByText(/2 Lieferscheine ausgewählt · 3,001 kg · 3,000 EH/)).toBeTruthy()

  change('Niederlassung (0–19)', '1')
  expect(screen.queryByRole('checkbox')).toBeNull()
  click('Mengen prüfen')
  expect(await screen.findAllByRole('checkbox')).toHaveLength(2)
  expect(screen.getByText('Keine Lieferscheine ausgewählt.')).toBeTruthy()
  expect(session.post).toHaveBeenCalledTimes(2)
  expect(session.post.mock.calls.every(call => call[0].endsWith('invoice-preview'))).toBe(true)
})

it('prüft nur die gewählten Lieferschein-IDs mit ihren Versionen erneut', async () => {
  const selectionGroup = { ...group, items: [
    group.items[0],
    { ...group.items[0], item_id: 'P2', delivery_id: 'D2', version: 5, doc_number: 'LS-9' },
  ] }
  session.post.mockResolvedValueOnce({ data: [selectionGroup] }).mockResolvedValueOnce({ data: selectionGroup })
  await openControl()
  click('Mengen prüfen')
  fireEvent.click(await screen.findByRole('checkbox', { name: 'Lieferschein LS-8 auswählen' }))
  fireEvent.click(screen.getByRole('checkbox', { name: 'Lieferschein LS-9 auswählen' }))
  click('Auswahl erneut prüfen')
  await screen.findByText(/Auswahl aktuell geprüft/)
  expect(session.post).toHaveBeenNthCalledWith(2, '/api/v1/sales/o2c/invoice-selection', {
    customer_id: 'K1', branch_number: 0, start: '2026-03-29', end: '2026-03-29',
    deliveries: [
      { delivery_id: 'D1', expected_version: 4 },
      { delivery_id: 'D2', expected_version: 5 },
    ],
  }, expect.anything())
  fireEvent.click(screen.getByRole('checkbox', { name: 'Lieferschein LS-8 auswählen' }))
  expect(screen.queryByText(/Auswahl aktuell geprüft/)).toBeNull()
})

it('verwirft verspätete Ergebnisse bei Filterwechsel', async () => {
  let finish!: (value: unknown) => void
  session.post.mockReturnValueOnce(new Promise(resolve => { finish = resolve }))
  await openControl()
  click('Mengen prüfen')
  change('Niederlassung (0–19)', '12')
  expect(session.post.mock.calls[0][2].signal.aborted).toBe(true)
  await act(async () => { finish({ data: [group] }) })
  expect(screen.queryByText('LS-8 / 3')).toBeNull()
})

it('löscht die Ansicht bei Wechsel des Mandanten', async () => {
  session.post.mockResolvedValue({ data: [group] })
  const view = await openControl()
  click('Mengen prüfen')
  await screen.findByText('LS-8 / 3')
  session.tenant = 'T2'
  view.rerender(<InvoiceControl />)
  expect(screen.queryByRole('dialog')).toBeNull()
})

it('verhindert Rückwärtszeiträume und unterscheidet leere von fremden Ergebnissen', async () => {
  session.post.mockResolvedValueOnce({ data: [] }).mockResolvedValueOnce({ data: [{ ...group, customer_id: 'K2' }] })
  await openControl()
  change('Belegdatum bis', '2026-03-28')
  click('Mengen prüfen')
  expect(session.post).not.toHaveBeenCalled()
  change('Belegdatum bis', '2026-03-29')
  click('Mengen prüfen')
  await screen.findByRole('status')
  click('Mengen prüfen')
  await screen.findByRole('alert')
  expect(screen.queryByText('LS-8 / 3')).toBeNull()
})

it('verwirft eine HTML-Fehlerseite statt sie als PDF zu speichern', async () => {
  const download = vi.spyOn(HTMLAnchorElement.prototype, 'click').mockImplementation(() => {})
  session.post.mockResolvedValueOnce({ data: [group] })
    .mockResolvedValueOnce({ data: new Blob(['Fehler'], { type: 'text/html' }) })
  await openControl()
  click('Mengen prüfen')
  await screen.findByText('LS-8 / 3')
  click('Probedruck als PDF')
  await screen.findByRole('alert')
  expect(download).not.toHaveBeenCalled()
})

it('nutzt die Partner-ID der Beleganlage statt Kundennummer oder Freitext', async () => {
  render(<InvoiceControl />)
  click('Sammelfakturierung prüfen')
  change('Kunde', '1001')
  await screen.findByRole('option', { name: '1001 · Hof' })
  expect(session.get).toHaveBeenCalledWith('/api/v1/belege/sales_invoice/partner-auswahl',
    expect.objectContaining({ params: { q: '1001', limit: 25 } }))
  click('Mengen prüfen')
  expect(session.post).not.toHaveBeenCalled()
  session.post.mockResolvedValueOnce({ data: [] })
  fireEvent.keyDown(screen.getByLabelText('Kunde'), { key: 'ArrowDown' })
  fireEvent.keyDown(screen.getByLabelText('Kunde'), { key: 'Enter' })
  click('Mengen prüfen')
  await screen.findByText(/Keine offenen Lieferpositionen/)
  expect(session.post.mock.calls[0][1].customer_id).toBe('K1')
})

it('entfernt alte Treffer sofort und trennt keine Treffer von einem Suchfehler', async () => {
  render(<InvoiceControl />)
  click('Sammelfakturierung prüfen')
  change('Kunde', 'Hof')
  await screen.findByRole('option')
  session.get.mockResolvedValueOnce({ data: { items: [] } }).mockRejectedValueOnce(new Error('intern'))
  change('Kunde', 'Hof B')
  expect(screen.queryByRole('option')).toBeNull()
  await screen.findByText(/Kein Treffer/)
  change('Kunde', 'Hof C')
  await screen.findByText(/Suche fehlgeschlagen/)
  expect(screen.queryByText('intern')).toBeNull()
  expect(session.post).not.toHaveBeenCalled()
})

it('bricht die offene Kundensuche beim Mandantenwechsel ab', async () => {
  session.get.mockReturnValueOnce(new Promise(() => {}))
  const view = render(<InvoiceControl />)
  click('Sammelfakturierung prüfen')
  change('Kunde', 'Hof')
  await waitFor(() => expect(session.get).toHaveBeenCalledOnce())
  session.tenant = 'T2'
  view.rerender(<InvoiceControl />)
  expect(session.get.mock.calls[0][1].signal.aborted).toBe(true)
  expect(screen.queryByRole('dialog')).toBeNull()
  expect(session.post).not.toHaveBeenCalled()
})


it('erzeugt aus der geprüften Auswahl eine Rechnung und schickt bei Wiederholung denselben Schlüssel', async () => {
  vi.stubGlobal('crypto', { ...globalThis.crypto, randomUUID: () => 'lauf-0000-0001' })
  session.post
    .mockResolvedValueOnce({ data: [group] })
    .mockResolvedValueOnce({ data: group })
    .mockRejectedValueOnce({ response: { status: 409 } })
  await openControl()
  click('Mengen prüfen')
  fireEvent.click(await screen.findByRole('checkbox', { name: 'Lieferschein LS-8 auswählen' }))
  expect(screen.getByRole('button', { name: 'Rechnung erzeugen' })).toBeDisabled()
  click('Auswahl erneut prüfen')
  await screen.findByText(/Auswahl aktuell geprüft/)
  click('Rechnung erzeugen')
  await screen.findByText('Auswahl ist nicht mehr aktuell. Bitte Mengen erneut prüfen.')
  expect(session.post).toHaveBeenNthCalledWith(3, '/api/v1/sales/o2c/invoice-run', {
    customer_id: 'K1', branch_number: 0, start: '2026-03-29', end: '2026-03-29',
    deliveries: [{ delivery_id: 'D1', expected_version: 4 }], idempotency_key: 'lauf-0000-0001',
  }, expect.anything())

  session.post
    .mockResolvedValueOnce({ data: [group] })
    .mockResolvedValueOnce({ data: group })
    .mockResolvedValueOnce({ data: { invoice_id: 'R1', doc_number: 'SIN-2026-000001' } })
  click('Mengen prüfen')
  fireEvent.click(await screen.findByRole('checkbox', { name: 'Lieferschein LS-8 auswählen' }))
  click('Auswahl erneut prüfen')
  await screen.findByText(/Auswahl aktuell geprüft/)
  click('Rechnung erzeugen')
  const link = await screen.findByRole('link', { name: 'Rechnung öffnen' })
  expect(link.getAttribute('href')).toBe('/verkauf/rechnung/R1')
  expect(screen.getByText(/Rechnung SIN-2026-000001 erzeugt \(noch nicht gebucht\)/)).toBeTruthy()
})


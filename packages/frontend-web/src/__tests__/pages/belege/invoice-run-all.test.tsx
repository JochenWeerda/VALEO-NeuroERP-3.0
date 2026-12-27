import { cleanup, fireEvent, render, screen } from '@testing-library/react'
import { afterEach, beforeEach, expect, it, vi } from 'vitest'
import { InvoiceRunAll } from '@/components/sales/InvoiceRunAll'

const session = vi.hoisted(() => ({ tenant: 'T1', roles: ['SALES_BEARBEITEN'], post: vi.fn() }))
vi.mock('@/hooks/useAuth', () => ({ useAuth: () => ({ user: { sub: 'U1', roles: session.roles } }) }))
vi.mock('@/lib/auth', () => ({ auth: { getAccessToken: () => 'x.' + btoa(JSON.stringify({ tenant_id: session.tenant })) + '.x' } }))
vi.mock('@/lib/api-client', () => ({ apiClient: { post: session.post } }))
vi.mock('@/app/routing/typed-router', () => ({
  Link: ({ to, children, className }: { to: string, children: unknown, className?: string }) =>
    <a href={to} className={className}>{children as never}</a>,
}))
vi.mock('sonner', () => ({ toast: { success: vi.fn(), warning: vi.fn(), error: vi.fn() } }))

const overview = [
  { customer_id: 'K1', customer_name: 'Hof Janssen', currency: 'EUR', positions: 2,
    deliveries: [{ delivery_id: 'D1', doc_number: 'LS-1', expected_version: 3 }] },
  { customer_id: 'K2', customer_name: 'Hof Weber', currency: 'EUR', positions: 1,
    deliveries: [{ delivery_id: 'D2', doc_number: 'LS-2', expected_version: 1 }] },
]
const click = (name: string | RegExp): void => { fireEvent.click(screen.getByRole('button', { name })) }
const change = (label: string, value: string): void => {
  fireEvent.change(screen.getByLabelText(label), { target: { value } })
}

beforeEach(() => {
  session.tenant = 'T1'
  session.roles = ['SALES_BEARBEITEN']
  session.post.mockReset()
  vi.stubGlobal('crypto', { ...globalThis.crypto, randomUUID: () => 'lauf-alle-0001' })
})
afterEach(() => { cleanup(); vi.unstubAllGlobals() })

it('blendet den Lauf ohne Bearbeitungsrecht aus', () => {
  session.roles = ['SALES_LESEN']
  render(<InvoiceRunAll />)
  expect(screen.queryByRole('button', { name: 'Fakturierungslauf' })).toBeNull()
})

it('bereitet alle Kunden auf und rechnet nur die gewählten mit derselben Liste ab', async () => {
  session.post
    .mockResolvedValueOnce({ data: overview })
    .mockResolvedValueOnce({ data: { erzeugt: 1, abgelehnt: 0, ergebnisse: [
      { customer_id: 'K1', currency: 'EUR', status: 'erzeugt', invoice_id: 'R1', doc_number: 'SIV-1' }] } })
  render(<InvoiceRunAll />)
  click('Fakturierungslauf')
  change('Belegdatum von', '2026-12-01')
  change('Belegdatum bis', '2026-12-31')
  click('Aufbereiten')
  expect(await screen.findByText('Hof Weber')).toBeTruthy()
  expect(session.post).toHaveBeenNthCalledWith(1, '/api/v1/sales/o2c/invoice-run-all/overview',
    { branch_number: 0, start: '2026-12-01', end: '2026-12-31' }, expect.anything())
  fireEvent.click(screen.getByRole('checkbox', { name: 'Hof Weber (EUR) abrechnen' }))
  click('Lauf starten (1)')
  const link = await screen.findByRole('link', { name: /Rechnung SIV-1 öffnen/ })
  expect(link.getAttribute('href')).toBe('/verkauf/rechnung/R1')
  expect(session.post).toHaveBeenNthCalledWith(2, '/api/v1/sales/o2c/invoice-run-all', {
    branch_number: 0, start: '2026-12-01', end: '2026-12-31', idempotency_key: 'lauf-alle-0001',
    groups: [overview[0]],
  }, expect.anything())
  expect(screen.getByRole('button', { name: /Lauf starten/ })).toBeDisabled()
})

it('zeigt abgelehnte Kunden mit Grund', async () => {
  session.post
    .mockResolvedValueOnce({ data: overview })
    .mockResolvedValueOnce({ data: { erzeugt: 1, abgelehnt: 1, ergebnisse: [
      { customer_id: 'K1', currency: 'EUR', status: 'erzeugt', invoice_id: 'R1', doc_number: 'SIV-1' },
      { customer_id: 'K2', currency: 'EUR', status: 'abgelehnt', grund: 'Auswahl ist nicht mehr aktuell' }] } })
  render(<InvoiceRunAll />)
  click('Fakturierungslauf')
  click('Aufbereiten')
  await screen.findByText('Hof Weber')
  click('Lauf starten (2)')
  expect(await screen.findByText('Abgelehnt: Auswahl ist nicht mehr aktuell')).toBeTruthy()
})

it('meldet einen gescheiterten Lauf sichtbar', async () => {
  session.post.mockResolvedValueOnce({ data: overview }).mockRejectedValueOnce(new Error('500'))
  render(<InvoiceRunAll />)
  click('Fakturierungslauf')
  click('Aufbereiten')
  await screen.findByText('Hof Weber')
  click('Lauf starten (2)')
  expect(await screen.findByText('Fakturierungslauf fehlgeschlagen. Bitte neu aufbereiten.')).toBeTruthy()
})

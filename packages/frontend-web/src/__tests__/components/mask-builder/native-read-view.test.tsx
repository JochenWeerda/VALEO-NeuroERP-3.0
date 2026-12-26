import { render, screen, within } from '@testing-library/react'
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { beforeEach, expect, it, vi } from 'vitest'
import { ReadViewDialog, readViewEndpoint } from '@/components/mask-builder/renderers/ReadViewDialog'
import type { ScreenActionDefinition } from '@/components/mask-builder/schema'
const { get, state } = vi.hoisted(() => ({ get: vi.fn(), state: { tenant: 'tenant-a', actor: 'actor-a' } }))
vi.mock('@/hooks/useAuth', () => ({ useAuth: () => ({ user: { sub: state.actor } }) }))
vi.mock('@/lib/auth', () => ({ auth: { getAccessToken: () => state.tenant } }))
vi.mock('@/lib/tenant-from-token', () => ({ tenantFromToken: (token: string) => token }))
vi.mock('@/lib/api-client', () => ({ apiClient: { get } }))
vi.mock('@/lib/api/ux-overlays', () => ({ useUserScreenOverlay: () => ({ data: undefined }), overlayKeys: { screen: (s: string) => [s] } }))
vi.mock('@/components/mask-builder/runtime/useFlowSpineCatalogRuntime', () => ({ useFlowSpineCatalogRuntime: () => ({ loading: false, failed: false }) }))
const action: ScreenActionDefinition = { key: 'history', label: 'Zustellversuche', localEffect: 'view', readView: {
  endpoint: '/api/v1/webhooks/{id}/zustellversuche', columns: [{ key: 'fehler', label: 'Fehler' }],
} }
beforeEach(() => { vi.clearAllMocks(); state.tenant = 'tenant-a'; state.actor = 'actor-a' })
function view(allowed = true) { return <ReadViewDialog screenId="admin/webhooks-liste" action={action} row={{ id: 'wh-1' }} identity={JSON.stringify(['tenant-a', 'actor-a'])} allowed={allowed} onClose={() => {}} /> }
it('loads real related rows via GET through the universal runtime', async () => {
  get.mockResolvedValue({ data: [{ fehler: 'HTTP 500' }] })
  render(<QueryClientProvider client={new QueryClient()}>{view()}</QueryClientProvider>)
  expect(await screen.findByText('HTTP 500')).toBeVisible()
  expect(screen.getByRole('dialog')).toHaveAccessibleDescription('Lesende Ansicht zum ausgewählten Eintrag.')
  expect(get).toHaveBeenCalledTimes(1)
  expect(get.mock.calls[0][0]).toMatch(/^\/api\/v1\/webhooks\/wh-1\/zustellversuche\?/)
  expect(get.mock.calls[0][0]).not.toContain('/masks/')
})
it('hides loaded rows after identity change and makes no foreign request', async () => {
  get.mockResolvedValue({ data: [{ fehler: 'private-row' }] })
  const client = new QueryClient()
  const mounted = render(<QueryClientProvider client={client}>{view()}</QueryClientProvider>)
  await screen.findByText('private-row')
  state.tenant = 'tenant-b'
  mounted.rerender(<QueryClientProvider client={client}>{view()}</QueryClientProvider>)
  expect(screen.queryByText('private-row')).not.toBeInTheDocument()
  expect(screen.getByRole('alert')).toBeVisible()
  expect(get).toHaveBeenCalledTimes(1)
})
it('blocks missing permission before HTTP', () => {
  render(<QueryClientProvider client={new QueryClient()}>{view(false)}</QueryClientProvider>)
  expect(screen.getByRole('alert')).toBeVisible()
  expect(get).not.toHaveBeenCalled()
})
it.each(['.', '..', '', Number.NaN, undefined])('rejects invalid object identity %s', id => {
  expect(() => readViewEndpoint(action, { id })).toThrow()
})
it.each(['/api/v1/x/{tenant_id}', '/api/v1/x/{mandant}', 'https://foreign.test/x', '/api/v1/x?tenant_id=b'])('rejects unsafe template %s', endpoint => {
  expect(() => readViewEndpoint({ ...action, readView: { columns: [], endpoint } }, { id: 'wh-1', tenant_id: 'b', mandant: 'b' })).toThrow()
})

it('hides previously loaded rows when permission is withdrawn', async () => {
  get.mockResolvedValue({ data: [{ fehler: 'revoked-row' }] })
  const client = new QueryClient()
  const mounted = render(<QueryClientProvider client={client}>{view()}</QueryClientProvider>)
  await screen.findByText('revoked-row')
  mounted.rerender(<QueryClientProvider client={client}>{view(false)}</QueryClientProvider>)
  expect(screen.queryByText('revoked-row')).not.toBeInTheDocument()
  expect(screen.getByRole('alert')).toBeVisible()
  expect(get).toHaveBeenCalledTimes(1)
})

it('keeps inventory quantities, signed differences and units on their own rows', async () => {
  const positions: ScreenActionDefinition = {
    key: 'positionen', label: 'Positionen anzeigen', localEffect: 'view',
    readView: {
      endpoint: '/api/v1/inventory/counts/{entity_id}/lines',
      columns: [
        { key: 'article_id', label: 'Artikel-ID' },
        { key: 'batch_number', label: 'Charge' },
        { key: 'expected_qty', label: 'Soll', renderKind: 'quantity' },
        { key: 'counted_qty', label: 'Gezählt', renderKind: 'quantity' },
        { key: 'difference', label: 'Differenz', renderKind: 'quantity' },
        { key: 'unit', label: 'Lagereinheit' },
      ],
    },
  }
  get.mockResolvedValue({ data: [
    { id: 'a', article_id: 'Korn', batch_number: 'C1', expected_qty: 2, counted_qty: 1.875, difference: -0.125, unit: 't' },
    { id: 'b', article_id: 'Mehl', batch_number: 'C2', expected_qty: 0, counted_qty: 4, difference: 4, unit: 'kg' },
  ] })
  render(<QueryClientProvider client={new QueryClient()}>
    <ReadViewDialog screenId="lager/inventur-liste" action={positions} row={{ id: 'count-7' }}
      identity={JSON.stringify(['tenant-a', 'actor-a'])} allowed onClose={() => {}} />
  </QueryClientProvider>)
  // Zellwerte statt Zeilenname: Der zugaengliche Name verkettet inline gerenderte Zellen ohne
  // Leerzeichen (jsdom 27 rechnet hier wie die Spezifikation); geprueft wird, dass jede Groesse
  // in ihrer eigenen Zelle derselben Zeile steht.
  const cells = (row: HTMLElement) => within(row).getAllByRole('cell').map((cell) => cell.textContent)
  const korn = (await screen.findByText('Korn')).closest('[role="row"]') as HTMLElement
  expect(korn).toBeVisible()
  expect(cells(korn)).toEqual(['Korn', 'C1', '2', '1,875', '-0,125', 't'])
  const mehl = screen.getByText('Mehl').closest('[role="row"]') as HTMLElement
  expect(cells(mehl)).toEqual(['Mehl', 'C2', '0', '4', '4', 'kg'])
  expect(get).toHaveBeenCalledTimes(1)
  expect(get.mock.calls[0][0].split('?')[0]).toBe('/api/v1/inventory/counts/count-7/lines')
})

it('gibt einer Leseansicht mit vielen Spalten die breite Dialogform', () => {
  const columns = Array.from({ length: 9 }, (_, i) => ({ key: `s${i}`, label: `Spalte ${i}` }))
  get.mockResolvedValue({ data: [] })
  const breit = render(<QueryClientProvider client={new QueryClient()}>
    <ReadViewDialog screenId="einkauf/wareneingangsabgleich" action={{ ...action, readView: { ...action.readView!, columns } }}
      row={{ id: 'wh-1' }} identity={JSON.stringify(['tenant-a', 'actor-a'])} allowed onClose={() => {}} />
  </QueryClientProvider>)
  expect(screen.getByRole('dialog').className).toContain('sm:max-w-7xl')
  breit.unmount()
  render(<QueryClientProvider client={new QueryClient()}>{view()}</QueryClientProvider>)
  expect(screen.getByRole('dialog').className).toContain('sm:max-w-5xl')
})

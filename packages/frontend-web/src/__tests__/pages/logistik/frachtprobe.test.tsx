import { fireEvent, render, screen, waitFor } from '@testing-library/react'
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { expect, it, vi } from 'vitest'
import TourFrachtArbeitsraumPage from '@/pages/logistik/tour-fracht-arbeitsraum'

const { simulate } = vi.hoisted(() => ({ simulate: vi.fn() }))

vi.mock('@/app/routing/typed-router', () => ({ useNavigate: () => vi.fn() }))
vi.mock('@/hooks/use-toast', () => ({ useToast: () => ({ toast: vi.fn() }) }))
vi.mock('@/hooks/useTenant', () => ({ useTenant: () => ({ tenantId: 'test' }) }))
vi.mock('@/hooks/useTouchDevice', () => ({ useTouchDevice: () => true }))
vi.mock('@/lib/api/logistics-freight', () => ({
  listFreightTariffs: async () => [{ carrier_id: 'regional', status: 'AKTIV' }],
  simulateFreightCost: simulate,
  cancelFreightTariff: vi.fn(),
}))
vi.mock('@/lib/api/misc-modules', () => ({
  useTouren: () => ({ data: { tourenListe: [], heute: 0, offen: 0, unterwegs: 0 } }),
  useFrachtbriefe: () => ({ data: [] }),
}))
vi.mock('@/lib/api/supply-chain', () => ({ useSupplyChainOverview: () => ({}) }))
vi.mock('@/components/mask-builder/runtime/screen-permissions', () => ({ useScreenPermissions: () => ['logistics:read'] }))
vi.mock('@/components/mask-builder/UniversalMaskRenderer', () => ({
  UniversalMaskRenderer: ({ onAction }: { onAction: (key: string, values: object) => void }) => (
    <button onClick={() => onAction('probe', {})}>Probe berechnen</button>
  ),
}))

it('berechnet die Frachtprobe erst mit den eingegebenen Werten', async () => {
  simulate.mockResolvedValue({ carrier_id: 'regional', freight_cost_eur: 42 })
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } })
  render(<QueryClientProvider client={client}><TourFrachtArbeitsraumPage /></QueryClientProvider>)

  await waitFor(() => expect(client.getQueryData(['logistik', 'freight-tariffs'])).toBeDefined())
  fireEvent.click(screen.getByRole('button', { name: 'Probe berechnen' }))
  expect(screen.getByRole('dialog')).toBeVisible()
  expect(simulate).not.toHaveBeenCalled()

  fireEvent.change(screen.getByLabelText(/Spediteur/), { target: { value: 'regional' } })
  fireEvent.change(screen.getByLabelText(/Entfernung/), { target: { value: '62' } })
  fireEvent.change(screen.getByLabelText(/Gewicht/), { target: { value: '850' } })
  fireEvent.change(screen.getByLabelText(/Abgangs-PLZ/), { target: { value: '01067' } })
  fireEvent.change(screen.getByLabelText(/Ziel-PLZ/), { target: { value: '04109' } })
  fireEvent.click(screen.getByRole('button', { name: 'Berechnen' }))

  await waitFor(() => expect(simulate).toHaveBeenCalledWith({
    carrier_id: 'regional', distance_km: 62, weight_kg: 850, postal_code_from: '01067', postal_code_to: '04109',
  }))
})

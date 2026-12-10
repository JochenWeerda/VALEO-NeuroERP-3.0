import { fireEvent, render, screen, waitFor } from '@testing-library/react'
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { beforeEach, expect, it, vi } from 'vitest'
import { NativeListPage } from '@/components/mask-builder/NativeListPage'
import type { ScreenDefinition } from '@/components/mask-builder/schema'

const { request } = vi.hoisted(() => ({ request: vi.fn() }))
const definition = {
  schemaVersion: 1, id: 'admin-suite/standardartikel', domain: 'inventory', mode: 'list', title: 'Standardartikel',
  dataSources: [{ key: 'list', endpoint: '/api/v1/stammdaten/standardartikel/vorschlaege' }],
  actions: [],
  tables: [{ key: 'list', label: 'Standardartikel', dataSourceKey: 'list', columns: [{ key: 'bezeichnung', label: 'Bezeichnung' }],
    rowActions: [],
    bulkActions: [{ key: 'auswahl_uebernehmen', label: 'Auswahl uebernehmen', dangerLevel: 'moderate', method: 'POST',
      commandEndpoint: '/api/v1/stammdaten/standardartikel/auswahl-uebernehmen' }] }],
} as unknown as ScreenDefinition

vi.mock('@/lib/api/masks', () => ({ useScreenDefinition: () => ({ data: definition }) }))
vi.mock('@/components/mask-builder/runtime/screen-permissions', () => ({ useScreenPermissions: () => [] }))
vi.mock('@/app/routing/typed-router', () => ({ useNavigate: () => vi.fn() }))
vi.mock('@/hooks/use-toast', () => ({ useToast: () => ({ toast: vi.fn() }) }))
vi.mock('@/lib/api-client', () => ({ apiClient: { request, get: vi.fn() }, getAxiosErrorMessage: (e: Error) => e.message }))
vi.mock('@/components/mask-builder/UniversalNativeCockpitPage', () => ({
  UniversalNativeCockpitPage: ({ onAction }: { onAction: (key: string, payload: object) => void }) => (
    <button onClick={() => onAction('auswahl_uebernehmen', { selectedIds: ['ernte.trocknung', 'pfand.gitterbox'], selectedRows: [] })}>
      Markierte uebernehmen
    </button>
  ),
}))

beforeEach(() => { vi.clearAllMocks() })

it('Sammelaktion schickt die markierten Zeilen als ids an ihren Kommandoweg - erst nach Bestaetigung', async () => {
  request.mockResolvedValue({ data: { success: true, summary: '2 angelegt' } })
  render(<QueryClientProvider client={new QueryClient()}><NativeListPage screenId="admin-suite/standardartikel" /></QueryClientProvider>)
  fireEvent.click(screen.getByRole('button', { name: 'Markierte uebernehmen' }))
  expect(request).not.toHaveBeenCalled()
  fireEvent.click(await screen.findByRole('button', { name: 'Auswahl uebernehmen' }))
  await waitFor(() => expect(request).toHaveBeenCalledTimes(1))
  expect(request.mock.calls[0][0]).toMatchObject({
    url: '/api/v1/stammdaten/standardartikel/auswahl-uebernehmen', method: 'POST',
    data: expect.objectContaining({ ids: ['ernte.trocknung', 'pfand.gitterbox'] }),
  })
})

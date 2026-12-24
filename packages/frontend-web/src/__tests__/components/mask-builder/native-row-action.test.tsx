import { fireEvent, render, screen, waitFor } from '@testing-library/react'
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import { UniversalNativeDetailPage } from '@/components/mask-builder/UniversalNativeDetailPage'

// Zeilenaktionen der Register auf der Detailseite (24.12.2026): bis dahin fand die Seite nur Kopfaktionen und
// meldete jede Zeilenaktion als gesperrt; das Kommando haette zudem die Seiten- statt der Zeilenkennung getroffen.
const mocks = vi.hoisted(() => ({ execute: vi.fn(), readDownload: vi.fn(), saveReadDownload: vi.fn(), toast: vi.fn(),
  row: {} as Record<string, unknown>, key: '' }))

const SD = {
  id: 'crm/customer-360',
  title: 'Kunde',
  adapter: { temporary: false },
  permissions: [],
  actions: [{ key: 'bearbeiten', label: 'Bearbeiten', dangerLevel: 'safe' }],
  tabs: [{ key: 'unterlagen', label: 'Unterlagen', tables: [{ key: 'unterlagen', label: 'Unterlagen', columns: [],
    rowActions: [
      { key: 'unterlage_ansehen', label: 'Ansehen', dangerLevel: 'safe', localEffect: 'download',
        download: { endpoint: '/api/v1/crm/kunden-unterlagen/{entity_id}/inhalt', contentField: 'pdf',
          filenameField: 'dateiname', mediaType: 'application/pdf', contentEncoding: 'base64' } },
      { key: 'unterlage_entfernen', label: 'Entfernen', dangerLevel: 'moderate', requiresConfirmation: true,
        commandEndpoint: '/api/v1/crm/kunden-unterlagen/{entity_id}/actions/entfernen', method: 'POST',
        inputFields: [{ key: 'grund', label: 'Grund', type: 'text', required: true }] },
      { key: 'gesperrt', label: 'Ohne Recht', permission: 'crm.admin',
        commandEndpoint: '/api/v1/x/{entity_id}', method: 'POST' },
    ] }] }],
}

vi.mock('@tanstack/react-router', () => ({ useNavigate: () => vi.fn() }))
vi.mock('@/hooks/use-toast', () => ({ useToast: () => ({ toast: mocks.toast }) }))
vi.mock('@/features/mask-pilot/use-mask-pilot-state', () => ({ useMaskPilotState: () => ({ onTabChange: vi.fn() }) }))
vi.mock('@/lib/api/masks', () => ({
  useScreenDefinition: () => ({ data: SD, isLoading: false, isFetching: false, error: null, refetch: vi.fn() }),
}))
vi.mock('@/lib/api-client', () => ({
  // Das Merken "zuletzt geoeffnet" (recent-documents/touch) erwartet ein Promise.
  apiClient: { post: vi.fn(() => Promise.resolve({ data: {} })), get: vi.fn(() => Promise.resolve({ data: {} })) },
  getAxiosErrorMessage: (e: unknown) => String(e),
}))
vi.mock('@/components/mask-builder/runtime/read-download', () => ({
  readDownload: mocks.readDownload, saveReadDownload: mocks.saveReadDownload,
}))
vi.mock('@/components/mask-builder/runtime/useUniversalMaskRuntime', () => ({
  useUniversalMaskRuntime: () => ({
    plan: { actions: SD.actions }, entityData: { id: 'kunde-1', firma: 'Musterhof eG', version: 3 }, entityError: null,
    tableRows: {}, tableQueryStates: {}, tableTotals: {}, messages: [], lookupBindings: {},
    setTableQuery: vi.fn(), updateUserOverlay: vi.fn(), resetUserOverlay: vi.fn(), refetch: vi.fn(),
    isEntityLoading: false, userOverlay: undefined,
  }),
}))
vi.mock('@/components/mask-builder/runtime/useActionRuntime', () => ({
  useHumanActionDispatch: () => ({ executeAction: mocks.execute, loadingActionKey: null }),
}))
vi.mock('@/components/mask-builder/UniversalMaskRenderer', () => ({
  // Die Seite reicht Aktionsfehler als messages an den Renderer; der Mock zeigt sie.
  UniversalMaskRenderer: ({ onAction, messages }: {
    onAction: (k: string, p: Record<string, unknown>) => void
    messages?: { key: string; message: string }[]
  }) => (
    <div>
      <button onClick={() => onAction(mocks.key, mocks.row)}>Zeilenaktion</button>
      {(messages ?? []).map(m => <p key={m.key}>{m.message}</p>)}
    </div>
  ),
}))

function zeigen() {
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } })
  return render(
    <QueryClientProvider client={client}>
      <UniversalNativeDetailPage screenId="crm/customer-360" entityId="kunde-1" />
    </QueryClientProvider>,
  )
}

beforeEach(() => {
  vi.clearAllMocks()
  mocks.execute.mockResolvedValue({ actionKey: 'unterlage_entfernen', mode: 'execute', success: true })
  mocks.readDownload.mockResolvedValue({ content: 'JVBERi0=', filename: 'vertrag.pdf', mediaType: 'application/pdf' })
})

describe('Detailseite: Zeilenaktionen der Register', () => {
  it('laedt die Datei der Zeile, nicht der Seite', async () => {
    mocks.key = 'unterlage_ansehen'
    mocks.row = { id: 'unterlage-7', bezeichnung: 'Pachtvertrag' }
    zeigen()
    fireEvent.click(screen.getByRole('button', { name: 'Zeilenaktion' }))
    await waitFor(() => expect(mocks.saveReadDownload).toHaveBeenCalledTimes(1))
    expect(mocks.readDownload.mock.calls[0][0]).toMatchObject({ key: 'unterlage_ansehen' })
    expect(mocks.readDownload.mock.calls[0][2]).toBe('unterlage-7')
    expect(mocks.execute).not.toHaveBeenCalled()
  })

  it('fragt Eingaben und Bestaetigung und schickt das Kommando an die Zeile, nur mit deklarierten Eingaben', async () => {
    mocks.key = 'unterlage_entfernen'
    mocks.row = { id: 'unterlage-7', bezeichnung: 'Pachtvertrag', sha256: 'abc' }
    zeigen()
    fireEvent.click(screen.getByRole('button', { name: 'Zeilenaktion' }))
    await screen.findByRole('dialog', { name: 'Entfernen' })
    fireEvent.change(screen.getByLabelText(/Grund/), { target: { value: 'Doppelt abgelegt' } })
    fireEvent.click(screen.getByRole('button', { name: 'Weiter' }))
    fireEvent.click(await screen.findByRole('button', { name: /Bestätigen|Ausführen|Fortfahren/ }))
    await waitFor(() => expect(mocks.execute).toHaveBeenCalledTimes(1))
    expect(mocks.execute.mock.calls[0][0]).toMatchObject({
      actionKey: 'unterlage_entfernen', entityId: 'unterlage-7', mode: 'execute', payload: { grund: 'Doppelt abgelegt' },
    })
    expect(mocks.execute.mock.calls[0][0].payload).not.toHaveProperty('sha256')
  })

  it('ohne Recht wird die Zeilenaktion nicht ausgefuehrt', async () => {
    mocks.key = 'gesperrt'
    mocks.row = { id: 'unterlage-7' }
    zeigen()
    fireEvent.click(screen.getByRole('button', { name: 'Zeilenaktion' }))
    expect(await screen.findByText(/gesperrt/)).toBeInTheDocument()
    expect(mocks.execute).not.toHaveBeenCalled()
  })

  it('ohne Zeilenkennung kein Aufruf', async () => {
    mocks.key = 'unterlage_ansehen'
    mocks.row = { bezeichnung: 'ohne Kennung' }
    zeigen()
    fireEvent.click(screen.getByRole('button', { name: 'Zeilenaktion' }))
    expect(await screen.findByText('Zur Zeile fehlt die Kennung.')).toBeInTheDocument()
    expect(mocks.readDownload).not.toHaveBeenCalled()
  })
})

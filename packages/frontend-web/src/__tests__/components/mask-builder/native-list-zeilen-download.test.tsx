import { fireEvent, render, screen, waitFor } from '@testing-library/react'
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { beforeEach, expect, it, vi } from 'vitest'
import { NativeListPage } from '@/components/mask-builder/NativeListPage'
import type { ScreenDefinition } from '@/components/mask-builder/schema'

// Abnahme KS-22 (27.12.2026): "Ernteerklärung drucken" je Zeile oeffnete einen leeren Dialog, dessen Knopf nichts
// tat - readDownload bekam die Zeilenkennung nicht und brach vor dem Abruf ab ({entity_id} fehlte).
const { get, dialog, gespeichert } = vi.hoisted(() => ({ get: vi.fn(), dialog: vi.fn(), gespeichert: vi.fn() }))
const definition = {
  schemaVersion: 1, id: 'strecke/nawaro-ernterklaerung-drucken', domain: 'agrar', mode: 'list', title: 'NaWaRo',
  dataSources: [{ key: 'list', endpoint: '/api/v1/agrar/nawaro/uebersicht' }],
  actions: [{ key: 'uebersicht', label: 'Übersicht drucken', dangerLevel: 'safe', localEffect: 'download', zone: 'header',
    inputFields: [{ key: 'erntejahr', label: 'Erntejahr', type: 'number' }],
    download: { endpoint: '/api/v1/agrar/nawaro/uebersicht/druck', contentField: 'pdf', filenameField: 'dateiname',
      mediaType: 'application/pdf', contentEncoding: 'base64' } }],
  tables: [{ key: 'list', label: 'NaWaRo', dataSourceKey: 'list', columns: [{ key: 'erzeuger', label: 'Erzeuger' }],
    rowActions: [{ key: 'drucken', label: 'Ernteerklärung drucken', dangerLevel: 'safe', localEffect: 'download',
      download: { endpoint: '/api/v1/agrar/nawaro/ernteerklaerung/{entity_id}/druck', contentField: 'pdf',
        filenameField: 'dateiname', mediaType: 'application/pdf', contentEncoding: 'base64' } }] }],
} as unknown as ScreenDefinition

vi.mock('@/lib/api/masks', () => ({ useScreenDefinition: () => ({ data: definition }) }))
vi.mock('@/components/mask-builder/runtime/screen-permissions', () => ({ useScreenPermissions: () => [] }))
vi.mock('@/app/routing/typed-router', () => ({ useNavigate: () => vi.fn() }))
vi.mock('@/hooks/use-toast', () => ({ useToast: () => ({ toast: vi.fn() }) }))
vi.mock('@/lib/api-client', () => ({ apiClient: { get, request: vi.fn() }, getAxiosErrorMessage: (e: Error) => e.message }))
vi.mock('@/components/mask-builder/runtime/read-download', async (original) => ({
  ...(await original<typeof import('@/components/mask-builder/runtime/read-download')>()),
  saveReadDownload: gespeichert,
}))
vi.mock('@/components/mask-builder/renderers/ActionInputDialog', () => ({
  ActionInputDialog: () => { dialog(); return null },
}))
vi.mock('@/components/mask-builder/UniversalNativeCockpitPage', () => ({
  UniversalNativeCockpitPage: ({ onAction }: { onAction: (key: string, payload: object) => void }) => (
    <>
      <button onClick={() => onAction('drucken', { id: 'erz-1|2026|RAPS', erzeuger: 'Hof Janssen' })}>Zeile drucken</button>
      <button onClick={() => onAction('uebersicht', {})}>Kopf drucken</button>
    </>
  ),
}))

beforeEach(() => { vi.clearAllMocks() })

it('Zeilendownload ohne Eingaben: kein Dialog, Abruf mit der Zeilenkennung, PDF direkt gespeichert', async () => {
  get.mockResolvedValue({ data: { pdf: 'JVBERi0=', dateiname: 'NaWaRo_Ernteerklaerung.pdf' } })
  render(<QueryClientProvider client={new QueryClient()}><NativeListPage screenId="strecke/nawaro-ernterklaerung-drucken" /></QueryClientProvider>)
  fireEvent.click(screen.getByRole('button', { name: 'Zeile drucken' }))
  await waitFor(() => expect(gespeichert).toHaveBeenCalledTimes(1))
  expect(dialog).not.toHaveBeenCalled()
  expect(get.mock.calls[0][0]).toBe('/api/v1/agrar/nawaro/ernteerklaerung/erz-1%7C2026%7CRAPS/druck')
  expect(gespeichert.mock.calls[0][0]).toMatchObject({ filename: 'NaWaRo_Ernteerklaerung.pdf', encoding: 'base64' })
  // Binaerinhalt nie in die Textvorschau.
  expect(screen.queryByText('JVBERi0=')).toBeNull()
})

it('Kopfdownload mit Eingabe oeffnet den Eingabedialog', () => {
  render(<QueryClientProvider client={new QueryClient()}><NativeListPage screenId="strecke/nawaro-ernterklaerung-drucken" /></QueryClientProvider>)
  fireEvent.click(screen.getByRole('button', { name: 'Kopf drucken' }))
  expect(dialog).toHaveBeenCalled()
})

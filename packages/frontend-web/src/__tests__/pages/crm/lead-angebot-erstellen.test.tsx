import { beforeEach, describe, expect, it, vi } from 'vitest'
import { fireEvent, render, screen, waitFor, within } from '@testing-library/react'
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { MemoryRouter } from '@/app/routing/test-router'
import Page from '@/pages/crm/lead-detail'
import definition from './lead-angebot.fixture.json'

const m = vi.hoisted(() => ({ get: vi.fn(), post: vi.fn(), request: vi.fn(), navigate: vi.fn() }))
vi.mock('@/app/routing/typed-router', async original => ({ ...await original<object>(), useParams: () => ({ id: 'lead-1' }), useNavigate: () => m.navigate }))
vi.mock('@tanstack/react-router', async original => ({ ...await original<object>(), useNavigate: () => m.navigate }))
vi.mock('@/hooks/useAuth', () => ({ useAuth: () => ({ user: { sub: 'test', scopes: [], roles: ['admin'] } }) }))
vi.mock('@/lib/api/masks', () => ({ useScreenDefinition: () => ({ data: definition, isError: false }) }))
vi.mock('@/lib/api-client', () => ({ apiClient: { get: m.get, post: m.post, request: m.request }, getAxiosErrorMessage: (e: unknown) => String(e) }))
vi.mock('@/lib/api/ux-overlays', () => ({ useUserScreenOverlay: () => ({ data: undefined, refetch: vi.fn().mockResolvedValue({}) }), deleteUserOverlay: vi.fn(), saveUserOverlay: vi.fn(), overlayKeys: {} }))

const lead = { id: 'lead-1', tenant_id: 'tenant-a', company_name: 'Moorhof Ahlers', status: 'NEW', source: 'MANUAL', priority: 'low' }
const erfolg = { actionKey: 'angebot-erstellen', mode: 'execute', success: true, summary: 'Kunde L1; Angebotsentwurf AN-1 angelegt.', affectedIds: ['lead-1', 'angebot-9'] }

function mount() {
  const client = new QueryClient({ defaultOptions: { queries: { retry: false }, mutations: { retry: false } } })
  render(<MemoryRouter><QueryClientProvider client={client}><Page /></QueryClientProvider></MemoryRouter>)
}

async function ausloesen() {
  fireEvent.click(await screen.findByRole('button', { name: 'Angebot erstellen' }))
  const dialog = await screen.findByRole('dialog').catch(() => null)
  if (dialog) {
    const weiter = within(dialog).queryAllByRole('button').find(b => /Weiter|Ausführen|Bestätigen|Ja/.test(b.textContent ?? ''))
    if (weiter) fireEvent.click(weiter)
  }
}

beforeEach(() => {
  vi.clearAllMocks()
  m.get.mockResolvedValue({ data: lead })
  m.post.mockResolvedValue({ data: erfolg })
  m.request.mockResolvedValue({ data: erfolg })
})

describe('Lead-Maske: Angebot erstellen (Nutzervorgabe 28.12.2026)', () => {
  it('ruft den Kommandoweg und oeffnet den angelegten Angebotsentwurf', async () => {
    mount()
    await ausloesen()
    await waitFor(() => expect(m.navigate).toHaveBeenCalledWith(expect.objectContaining({ to: '/sales/angebot/angebot-9' })))
    const aufrufe = [...m.post.mock.calls.map(c => String(c[0])), ...m.request.mock.calls.map(c => String(c[0]?.url))]
    expect(aufrufe).toContain('/api/v1/crm/leads/lead-1/actions/angebot-erstellen')
  })

  it('bleibt bei einer Ablehnung in der Lead-Maske', async () => {
    const abgelehnt = { ...erfolg, success: false, error: 'Lead nicht gefunden', affectedIds: undefined }
    m.post.mockResolvedValue({ data: abgelehnt }); m.request.mockResolvedValue({ data: abgelehnt })
    mount()
    await ausloesen()
    expect(await screen.findAllByText(/Lead nicht gefunden/)).not.toHaveLength(0)
    expect(m.navigate).not.toHaveBeenCalledWith(expect.objectContaining({ to: expect.stringContaining('/sales/angebot/') }))
  })
})

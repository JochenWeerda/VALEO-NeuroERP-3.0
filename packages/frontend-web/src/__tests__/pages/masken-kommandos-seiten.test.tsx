import { beforeEach, describe, expect, it, vi } from 'vitest'
import { render } from '@testing-library/react'

/** Seiten mit Zeilenaktionen rufen die Maskenkommandos aus ihrer ScreenDefinition (dieselben Wege wie CLI/MCP). */
const mocks = vi.hoisted(() => ({ post: vi.fn(), onAction: undefined as undefined | ((key: string, row: Record<string, unknown>) => unknown) }))
vi.mock('@/components/mask-builder/UniversalNativeCockpitPage', () => ({
  UniversalNativeCockpitPage: (p: { onAction?: (key: string, row: Record<string, unknown>) => unknown }) => {
    mocks.onAction = p.onAction
    return <div />
  },
}))
vi.mock('@tanstack/react-query', () => ({ useQueryClient: () => ({ invalidateQueries: vi.fn() }) }))
vi.mock('@/hooks/use-toast', () => ({ useToast: () => ({ toast: vi.fn() }) }))
vi.mock('@/lib/api-client', () => ({ apiClient: { post: mocks.post, get: vi.fn() } }))

import RechnungstapelPage from '@/pages/finance/rechnungstapel'
import FremdwarePage from '@/pages/lager/fremdware'
import InventurNebenlaeufePage from '@/pages/lager/inventur-nebenlaeufe'
import ProduktionsleitstandPage from '@/pages/produktion/produktionsleitstand'
import MdeInboxPage from '@/pages/schnittstelle/mde-inbox'
import TankAdapterInboxPage from '@/pages/tankstelle/adapter-inbox'

const FAELLE: Array<[string, () => JSX.Element, string, string, Record<string, unknown>]> = [
  ['Rechnungsstapel freigeben', RechnungstapelPage, 'release', '/api/v1/billing-batches/b-1/actions/release', {}],
  ['Stapelzeile wiederholen', RechnungstapelPage, 'retry', '/api/v1/billing-batches/lines/b-1/actions/retry', {}],
  ['Fremdware abschliessen', FremdwarePage, 'complete', '/api/v1/foreign-goods/b-1/actions/complete', { remaining_quantity: 0 }],
  ['Inventur-Nebenlauf freigeben', InventurNebenlaeufePage, 'approve', '/api/v1/inventory/auxiliary/batches/b-1/actions/approve', {}],
  ['Produktion starten', ProduktionsleitstandPage, 'start', '/api/v1/production-control/operations/b-1/actions/start', {}],
  ['MDE wiederholen', MdeInboxPage, 'retry_event', '/api/v1/mobile/sync-queue/b-1/actions/retry_event', {}],
  ['Tankeingang pruefen', TankAdapterInboxPage, 'validate', '/api/v1/tank-adapter/intake/b-1/actions/validate', {}],
]

describe('Zeilenaktionen ueber Maskenkommandos', () => {
  beforeEach(() => {
    mocks.post.mockReset().mockResolvedValue({ data: { success: true, summary: 'ok' } })
    vi.spyOn(window, 'prompt').mockImplementation((frage?: string) => (frage?.startsWith('Restmenge') ? '0' : 'Pruefung im Test'))
  })

  it.each(FAELLE)('%s', async (_name, Seite, aktion, pfad, eingaben) => {
    render(<Seite />)
    await mocks.onAction?.(aktion, { id: 'b-1', status: 'x' })
    await vi.waitFor(() => expect(mocks.post).toHaveBeenCalledTimes(1))
    const [url, body] = mocks.post.mock.calls[0] as [string, Record<string, unknown>]
    expect(url).toBe(pfad)
    expect(body).toMatchObject({ ...eingaben, _auditReason: 'Pruefung im Test' })
    expect(typeof body._idempotencyKey).toBe('string')
  })

  it('eine fachliche Ablehnung ist kein Erfolg und gibt die Zeile wieder frei', async () => {
    mocks.post.mockResolvedValueOnce({ data: { success: false, error: 'Vier-Augen-Prinzip' } })
    render(<RechnungstapelPage />)
    await mocks.onAction?.('release', { id: 'b-1' })
    await mocks.onAction?.('release', { id: 'b-1' })
    await vi.waitFor(() => expect(mocks.post).toHaveBeenCalledTimes(2))
  })
})

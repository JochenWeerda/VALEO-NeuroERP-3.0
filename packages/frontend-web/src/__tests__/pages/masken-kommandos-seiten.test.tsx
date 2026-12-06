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
import BestellInboxPage from '@/pages/crm/bestell-inbox'
import KlaerfallInboxPage from '@/pages/crm/klaerfall-inbox'
import ArtefaktFreigabePage from '@/pages/docflow/artefakt-freigabe'
import DocflowWiedervorlagenPage from '@/pages/docflow/wiedervorlagen'
import GobdExportPage from '@/pages/docflow/gobd-export'
import MailArbeitsplatzPage from '@/pages/crm/mail-arbeitsplatz'

const FAELLE: Array<[string, () => JSX.Element, string, string, Record<string, unknown>]> = [
  ['Rechnungsstapel freigeben', RechnungstapelPage, 'release', '/api/v1/billing-batches/b-1/actions/release', {}],
  ['Stapelzeile wiederholen', RechnungstapelPage, 'retry', '/api/v1/billing-batches/lines/b-1/actions/retry', {}],
  ['Fremdware abschliessen', FremdwarePage, 'complete', '/api/v1/foreign-goods/b-1/actions/complete', { remaining_quantity: 0 }],
  ['Inventur-Nebenlauf freigeben', InventurNebenlaeufePage, 'approve', '/api/v1/inventory/auxiliary/batches/b-1/actions/approve', {}],
  ['Inventur-Kontrolllauf', InventurNebenlaeufePage, 'create_control', '/api/v1/inventory/auxiliary/actions/create_control', { inventory_count_id: 'Pruefung im Test' }],
  ['Inventur vorläufig bewerten', InventurNebenlaeufePage, 'create_valuation', '/api/v1/inventory/auxiliary/actions/create_valuation', { inventory_count_id: 'Pruefung im Test' }],
  ['Produktion starten', ProduktionsleitstandPage, 'start', '/api/v1/production-control/operations/b-1/actions/start', {}],
  ['MDE wiederholen', MdeInboxPage, 'retry_event', '/api/v1/mobile/sync-queue/b-1/actions/retry_event', {}],
  ['Tankeingang pruefen', TankAdapterInboxPage, 'validate', '/api/v1/tank-adapter/intake/b-1/actions/validate', {}],
  ['Mail senden', MailArbeitsplatzPage, 'queue', '/api/v1/mail-workspace/b-1/actions/queue', {}],
  ['Anhang ins DMS', MailArbeitsplatzPage, 'transfer', '/api/v1/mail-workspace/attachments/b-1/actions/transfer', {}],
]

/** Fachwege ohne Pflichtbegruendung: Pfad und Nutzdaten, nie ein Bearbeiter aus dem Client. */
const OHNE_GRUND: Array<[string, () => JSX.Element, string, string, Record<string, unknown>]> = [
  ['Bestellung bestaetigen', BestellInboxPage, 'bestaetigen', '/api/v1/crm/bestell-inbox/b-1/bestaetigen', {}],
  ['Klaerfall zuordnen', KlaerfallInboxPage, 'assign', '/api/v1/crm/kim/capture-inbox/b-1/assign', { kundenNr: 'K-7 Test' }],
  ['Artefakt archivieren', ArtefaktFreigabePage, 'archivieren', '/api/v1/docflow/evidence/artifacts/b-1/actions/archivieren', {}],
  ['Wiedervorlage erledigen', DocflowWiedervorlagenPage, 'complete', '/api/v1/docflow/evidence/followups/b-1/complete', {}],
  ['Mail zuordnen', MailArbeitsplatzPage, 'assign', '/api/v1/mail-workspace/b-1/assign', { reason: 'K-7 Test' }],
  ['GoBD-Paket', GobdExportPage, 'export_gobd', '/api/v1/docflow/evidence/gobd-export', { doc: 'RE-1' }],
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

  it.each(OHNE_GRUND)('%s', async (_name, Seite, aktion, pfad, nutzdaten) => {
    vi.spyOn(window, 'prompt').mockReturnValue('K-7 Test')
    vi.spyOn(window, 'confirm').mockReturnValue(true)
    mocks.post.mockResolvedValue({ data: { id: 'b-1' } })
    render(<Seite />)
    await mocks.onAction?.(aktion, { id: 'b-1', doc_number: 'RE-1' })
    await vi.waitFor(() => expect(mocks.post).toHaveBeenCalledTimes(1))
    const [url, body] = mocks.post.mock.calls[0] as [string, Record<string, unknown>]
    expect(url).toBe(pfad)
    expect(body).toMatchObject(nutzdaten)
    expect(body).not.toHaveProperty('_auditReason')
    expect(Object.keys(body).some(k => /bediener|resolved/i.test(k))).toBe(false)
  })

  it('verworfene Rueckfrage sendet nichts', async () => {
    vi.spyOn(window, 'confirm').mockReturnValue(false)
    render(<BestellInboxPage />)
    await mocks.onAction?.('verwerfen', { id: 'b-1' })
    expect(mocks.post).not.toHaveBeenCalled()
  })

  it('eine fachliche Ablehnung ist kein Erfolg und gibt die Zeile wieder frei', async () => {
    mocks.post.mockResolvedValueOnce({ data: { success: false, error: 'Vier-Augen-Prinzip' } })
    render(<RechnungstapelPage />)
    await mocks.onAction?.('release', { id: 'b-1' })
    await mocks.onAction?.('release', { id: 'b-1' })
    await vi.waitFor(() => expect(mocks.post).toHaveBeenCalledTimes(2))
  })
})

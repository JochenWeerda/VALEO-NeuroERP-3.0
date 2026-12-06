import { beforeEach, describe, expect, it, vi } from 'vitest'
import { render } from '@testing-library/react'

/** Eingaben, Abbrueche und Fehlerwege der Zeilenaktionen: was abbricht, sendet nichts; was scheitert, meldet sich. */
const mocks = vi.hoisted(() => ({
  post: vi.fn(), get: vi.fn(), patch: vi.fn(), toast: vi.fn(),
  onAction: undefined as undefined | ((key: string, row: Record<string, unknown>) => unknown),
}))
vi.mock('@/components/mask-builder/UniversalNativeCockpitPage', () => ({
  UniversalNativeCockpitPage: (p: { onAction?: (key: string, row: Record<string, unknown>) => unknown }) => {
    mocks.onAction = p.onAction
    return <div />
  },
}))
vi.mock('@tanstack/react-query', () => ({ useQueryClient: () => ({ invalidateQueries: vi.fn() }) }))
vi.mock('@/hooks/use-toast', () => ({ useToast: () => ({ toast: mocks.toast }) }))
vi.mock('@/lib/api-client', () => ({ apiClient: { post: mocks.post, get: mocks.get, patch: mocks.patch } }))

import FremdwarePage from '@/pages/lager/fremdware'
import TankAdapterInboxPage from '@/pages/tankstelle/adapter-inbox'
import MailArbeitsplatzPage from '@/pages/crm/mail-arbeitsplatz'
import AenderungshistoriePage from '@/pages/auswertungen/aenderungshistorie'
import ChargenBearbeitenPage from '@/pages/produktion/chargen-bearbeiten'

/** Antworten je Rueckfrage (Anfang des Fragetexts); fehlende Frage = abgebrochen. */
function antworte(antworten: Record<string, string | null>): void {
  vi.spyOn(window, 'prompt').mockImplementation((frage?: string) => {
    const treffer = Object.keys(antworten).find(anfang => frage?.startsWith(anfang))
    return treffer === undefined ? null : antworten[treffer]
  })
}

async function ausloesen(aktion: string, row: Record<string, unknown> = { id: 'b-1' }): Promise<void> {
  await mocks.onAction?.(aktion, row)
  // Seiten rufen ihre Handler mit ``void``; die Rueckfragen laufen danach.
  await new Promise(resolve => setTimeout(resolve, 0))
}

beforeEach(() => {
  vi.restoreAllMocks()
  mocks.post.mockReset().mockResolvedValue({ data: { success: true, summary: 'ok' } })
  mocks.get.mockReset()
  mocks.patch.mockReset().mockResolvedValue({ data: {} })
  mocks.toast.mockReset()
})

describe('Fremdware umlagern', () => {
  it('sendet Ziellager und Lagerort', async () => {
    antworte({ Ziellager: 'L-2', Lagerort: 'R1', Grund: 'Umlagerung Test' })
    render(<FremdwarePage />)
    await ausloesen('transfer', { id: 'b-1', warehouse_id: 'L-1' })
    await vi.waitFor(() => expect(mocks.post).toHaveBeenCalledOnce())
    expect(mocks.post.mock.calls[0]).toEqual(['/api/v1/foreign-goods/b-1/actions/transfer',
      expect.objectContaining({ warehouse_id: 'L-2', location: 'R1', _auditReason: 'Umlagerung Test' })])
  })

  it('ohne Ziellager sendet sie nichts', async () => {
    antworte({ Ziellager: '' })
    render(<FremdwarePage />)
    await ausloesen('transfer')
    expect(mocks.post).not.toHaveBeenCalled()
  })

  it('bricht auch bei abgebrochener Lagerortabfrage ohne Schreibzugriff ab', async () => {
    vi.spyOn(window, 'prompt').mockReturnValueOnce('L-2').mockReturnValueOnce(null)
    render(<FremdwarePage />)
    await ausloesen('transfer')
    expect(mocks.post).not.toHaveBeenCalled()
  })
})

describe('Tankanlagen-Eingang wiederholen', () => {
  it('nimmt ein korrigiertes Payload als JSON', async () => {
    antworte({ Korrigiertes: '{"liter": 10}', Grund: 'Korrektur Test' })
    render(<TankAdapterInboxPage />)
    await ausloesen('retry')
    await vi.waitFor(() => expect(mocks.post).toHaveBeenCalledOnce())
    expect(mocks.post.mock.calls[0][1]).toMatchObject({ corrected_payload: { liter: 10 } })
  })

  it('ungueltiges JSON bricht mit Hinweis ab', async () => {
    antworte({ Korrigiertes: '{kaputt', Grund: 'Korrektur Test' })
    render(<TankAdapterInboxPage />)
    await ausloesen('retry')
    expect(mocks.post).not.toHaveBeenCalled()
    expect(mocks.toast).toHaveBeenCalledWith(expect.objectContaining({ title: 'Ungueltiges JSON', variant: 'destructive' }))
  })
})

describe('Mail-Arbeitsplatz: neuer Entwurf', () => {
  const vollstaendig = { Rollenpostfach: 'vertrieb', Empfaenger: 'kunde@example.org', Betreff: 'Angebot',
    Nachricht: 'Hallo', Grund: 'Kundenanfrage' }

  it('legt den Entwurf im Rollenpostfach an', async () => {
    antworte(vollstaendig)
    render(<MailArbeitsplatzPage />)
    await ausloesen('draft')
    await vi.waitFor(() => expect(mocks.post).toHaveBeenCalledOnce())
    expect(mocks.post).toHaveBeenCalledWith('/api/v1/mail-workspace/drafts', { role_key: 'vertrieb',
      to_addresses: ['kunde@example.org'], subject: 'Angebot', body_text: 'Hallo', reason: 'Kundenanfrage' })
    await vi.waitFor(() => expect(mocks.toast).toHaveBeenCalledWith({ title: 'Entwurf angelegt' }))
  })

  it('ohne ausreichenden Grund sendet er nichts', async () => {
    antworte({ ...vollstaendig, Grund: 'kurz' })
    render(<MailArbeitsplatzPage />)
    await ausloesen('draft')
    expect(mocks.post).not.toHaveBeenCalled()
  })

  it('meldet einen gescheiterten Entwurf', async () => {
    antworte(vollstaendig)
    mocks.post.mockRejectedValue(new Error('Postfach gesperrt'))
    render(<MailArbeitsplatzPage />)
    await ausloesen('draft')
    await vi.waitFor(() => expect(mocks.toast).toHaveBeenCalledWith(expect.objectContaining({
      title: 'Entwurf fehlgeschlagen', description: 'Postfach gesperrt', variant: 'destructive' })))
  })
})

describe('Aenderungshistorie: Audit-Kette pruefen', () => {
  it.each([
    [{ valid: true, checked: 3 }, 'Audit-Kette gueltig', 'default'],
    [{ valid: false, checked: 4 }, 'Audit-Kette fehlerhaft', 'destructive'],
  ])('meldet das Ergebnis %#', async (antwort, titel, variante) => {
    mocks.get.mockResolvedValue({ data: antwort })
    render(<AenderungshistoriePage />)
    await ausloesen('validate_chain')
    expect(mocks.get).toHaveBeenCalledWith('/api/v1/audit/trail/validate')
    expect(mocks.toast).toHaveBeenCalledWith(expect.objectContaining({ title: titel, variant: variante }))
  })

  it('meldet eine gescheiterte Pruefung', async () => {
    mocks.get.mockRejectedValue(new Error('Dienst nicht erreichbar'))
    render(<AenderungshistoriePage />)
    await ausloesen('validate_chain')
    expect(mocks.toast).toHaveBeenCalledWith(expect.objectContaining({ title: 'Pruefung fehlgeschlagen', variant: 'destructive' }))
  })
})

describe('Chargen bearbeiten', () => {
  it('aendert Lieferanten-Charge und Anerkennungs-Nr.', async () => {
    antworte({ 'Lieferanten-Charge': ' LC-9 ', 'Anerkennungs-Nr.': '' })
    render(<ChargenBearbeitenPage />)
    await ausloesen('edit_metadata', { id: 'ch-1' })
    await vi.waitFor(() => expect(mocks.patch).toHaveBeenCalledOnce())
    expect(mocks.patch).toHaveBeenCalledWith('/api/v1/chargen/ch-1', { lieferanten_charge: 'LC-9', anerkennungs_nr: null })
  })
})

import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { act, fireEvent, render, screen, waitFor, within } from '@testing-library/react'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import KasseSurface from '@/components/mask-builder/specialized/pos/kasse-surface'
import { notbetriebHinderung } from '@/components/mask-builder/specialized/pos/notbetrieb'
import { ablegen, nachreichen, wartende } from '@/components/mask-builder/specialized/pos/notbon-warteschlange'
import type { BonBeleg, Kachel, KassentagStand, Notbon, Tagesabschluss } from '@/components/mask-builder/specialized/pos/pos-api'
import { bonDrucker, bonZeilen, notbonZeilen, zBonZeilen } from '@/lib/services/bon-druck'
import type { RenderPlan } from '@/components/mask-builder/render-plan/types'

const { get, post, meldung, token } = vi.hoisted(() => {
  const teil = (wert: object): string => btoa(JSON.stringify(wert)).replace(/=+$/, '')
  return {
    get: vi.fn(), post: vi.fn(), meldung: { error: vi.fn(), warning: vi.fn(), success: vi.fn(), info: vi.fn() },
    token: { wert: `${teil({ alg: 'none' })}.${teil({ tenant_id: 'syn-mandant' })}.x` as string | null },
  }
})
vi.mock('@/lib/api-client', () => ({ apiClient: { get, post, put: vi.fn() } }))
vi.mock('@/lib/auth', () => ({ getAccessToken: () => token.wert }))
vi.mock('sonner', () => ({ toast: meldung }))
vi.mock('@/components/crm/CustomerCombobox', () => ({ CustomerCombobox: () => <div>Kundenwahl</div> }))

const M = 'syn-mandant'
const TAG = '/api/v1/pos/kassentag'
const plan = { screenId: 'pos/terminal', actions: [{ key: 'positionen_setzen' }] } as unknown as RenderPlan
const kachel = (mehr: Partial<Kachel>): Kachel => ({
  artikelnummer: 'SYN-ZANGE', bezeichnung: 'Drahtzange', einheit: 'Stk', warengruppe: null, bild: null, bestand: '5',
  preis_brutto: '9.98', sachkunde_noetig: false, hinderung: null, ...mehr,
})
const KACHELN = [kachel({}), kachel({ artikelnummer: 'SYN-PROFI', bezeichnung: 'Profimittel', sachkunde_noetig: true, preis_brutto: '30' })]
const offen: KassentagStand = {
  kasse: 'K1', heute: '2026-12-21', simuliert: true, heute_abgeschlossen: false, vortag_bestand: null, hinderung: null,
  tag: { id: 't1', datum: '2026-12-21', status: 'OFFEN', anfangsbestand: '100', bestand: '100', karte: '0', bewegungen: [] },
}
const notbon = (kennung: string): Notbon => ({
  kennung, zeit: '2026-12-21T10:00:00Z', gegeben: '20', zahlungen: [{ art: 'bar', betrag: '19.96' }],
  positionen: [{ artikelnummer: 'SYN-ZANGE', bezeichnung: 'Drahtzange', einheit: 'Stk', menge: '2', preis_brutto: '9.98' }],
})
const http = (status: number): Error => Object.assign(new Error(`HTTP ${status}`), { response: { status, data: { detail: `abgelehnt ${status}` } } })
let stand: KassentagStand

const netz = (an: boolean): void => {
  Object.defineProperty(navigator, 'onLine', { value: an, configurable: true })
  act(() => { window.dispatchEvent(new Event(an ? 'online' : 'offline')) })
}

beforeEach(() => {
  vi.clearAllMocks()
  localStorage.clear()
  token.wert = token.wert ?? null
  stand = offen
  get.mockImplementation(async (url: string) => {
    if (url === TAG) return { data: stand }
    if (url.endsWith('/kacheln')) return { data: KACHELN }
    return { data: [] }
  })
  post.mockImplementation(async (_url: string, body: { kennung: string }) => ({
    data: { kennung: body.kennung, bon: null, klaerfaelle: [{ id: 'k1', anlass: 'preis', text: 'Preis prüfen' }] },
  }))
})
afterEach(() => { netz(true) }) // auch React Query hört auf das Ereignis und hielte sonst alle Abfragen an

const oeffne = (): void => {
  render(<QueryClientProvider client={new QueryClient({ defaultOptions: { queries: { retry: false } } })}><KasseSurface plan={plan} /></QueryClientProvider>)
}

describe('Notbon-Warteschlange', () => {
  it('reicht der Reihe nach ein und behält, was der Server nicht annimmt', async () => {
    ablegen(M, notbon('a'))
    ablegen(M, notbon('b'))
    ablegen(M, notbon('c'))
    ablegen('anderer-mandant', notbon('fremd'))
    const senden = vi.fn()
      .mockResolvedValueOnce({ kennung: 'a', bon: null, klaerfaelle: [{ id: 'k', anlass: 'preis', text: 't' }] })
      .mockRejectedValueOnce(http(422))
      .mockRejectedValueOnce(http(409))
    expect(await nachreichen(M, senden)).toEqual({ angenommen: 1, klaerfaelle: 1, offen: 2, unterbrochen: true })
    expect(wartende(M).map((n) => [n.kennung, n.versuche])).toEqual([['b', 1], ['c', 1]])
    expect(wartende(M)[0].fehler).toBe('abgelehnt 422')
    expect(wartende('anderer-mandant')).toHaveLength(1) // getrennt je Mandant
  })

  it('bricht ohne Netz ab und wartet', async () => {
    ablegen(M, notbon('a'))
    ablegen(M, notbon('b'))
    const senden = vi.fn().mockRejectedValue(new Error('Network Error'))
    expect(await nachreichen(M, senden)).toMatchObject({ angenommen: 0, offen: 2, unterbrochen: true })
    expect(senden).toHaveBeenCalledTimes(1)
  })

  it('überschreibt einen beschädigten Speicher nicht', () => {
    localStorage.setItem(`valeo-kasse-notbons:${M}`, '{kaputt')
    expect(wartende(M)).toEqual([])
    expect(() => ablegen(M, notbon('a'))).toThrow()
    expect(localStorage.getItem(`valeo-kasse-notbons:${M}`)).toBe('{kaputt')
  })
})

describe('Druck im Ausfall', () => {
  it('Notbon nennt Netzausfall, Summe und Rückgeld', () => {
    const text = notbonZeilen(notbon('0123456789abcdef')).map((z) => `${z.links} ${z.rechts ?? ''}`.trim())
    expect(text).toEqual(expect.arrayContaining(['NOTBON - Netzausfall', 'ohne TSE, wird nachgebucht', 'Kennung 0123456789abc',
      'Summe EUR 19,96', 'Bar 19,96', 'Bar erhalten 20,00', 'Rückgeld 0,04']))
  })

  it('Bon im TSE-Ausfall trägt den Vermerk statt Signaturangaben', () => {
    const bon = {
      nummer: 'POS-1', art: 'verkauf', kunde: null, original_nummer: null, grund: null, positionen: [], zahlungen: [], gegeben: null,
      rueckgeld: null, steuern: [], gesamt: '0', verkaeufer: { name: 'Probehandel', strasse: null, plz: null, ort: null, ust_id: null, steuernummer: null },
      tse: { zustand: 'AUSFALL', ausfall: true, simuliert: false, beginn: '2026-12-21T10:00:00Z', ende: '2026-12-21T10:01:00Z', kasse: 'K1',
        transaktion: 'x', transaktionsnummer: 'x', seriennummer: null, signatur: null, signaturzaehler: null, qr_code: null },
    } as unknown as BonBeleg
    const text = bonZeilen(bon).map((z) => z.links)
    expect(text).toContain('TSE AUSGEFALLEN - Beleg ohne Signatur')
    expect(text.some((t) => t.startsWith('Prüfwert'))).toBe(false)
  })

  it('Z-Bon nennt die Vorgänge ohne TSE', () => {
    const z = { verkaeufer: { name: 'P' }, datum: '2026-12-21', kasse_id: 'K1', vorgaenge: 3, ohne_tse: 2 } as unknown as Tagesabschluss
    expect(zBonZeilen(z)).toContainEqual({ art: 'paar', links: 'davon ohne TSE', rechts: '2' })
  })

  it('sperrt Pflanzenschutz, gesperrte und preislose Artikel', () => {
    expect(notbetriebHinderung(KACHELN[1])).toBe('Pflanzenschutz nur mit Verbindung')
    expect(notbetriebHinderung(kachel({ hinderung: 'Kein Bestand' }))).toBe('Kein Bestand')
    expect(notbetriebHinderung(kachel({ preis_brutto: null }))).toBe('Ohne Preis')
    expect(notbetriebHinderung(KACHELN[0])).toBeNull()
  })
})

describe('Kasse im Ausfall', () => {
  it('verkauft ohne Netz mit den geladenen Preisen und bucht beim Beenden nach', async () => {
    const druck = vi.spyOn(bonDrucker, 'druckeNotbon').mockResolvedValue()
    oeffne()
    await screen.findByRole('button', { name: /Drahtzange/ })
    netz(false)
    fireEvent.click(await screen.findByRole('button', { name: 'Notbetrieb starten' }))
    const artikel = within(screen.getByRole('region', { name: 'Artikel im Notbetrieb' }))
    expect(artikel.getByRole('button', { name: /Profimittel/ })).toBeDisabled()
    fireEvent.click(artikel.getByRole('button', { name: /Drahtzange/ }))
    const bon = within(screen.getByRole('region', { name: 'Notbon' }))
    fireEvent.click(bon.getByRole('button', { name: 'Drahtzange mehr' }))
    fireEvent.click(bon.getByRole('button', { name: 'Drahtzange mehr' }))
    fireEvent.click(bon.getByRole('button', { name: 'Drahtzange weniger' }))
    expect(bon.getByText('19,96 €')).toBeInTheDocument()
    const kassieren = bon.getByRole('button', { name: 'Kassieren und Notbon drucken' })
    expect(kassieren).toBeDisabled()
    fireEvent.change(bon.getByLabelText('Bar erhalten'), { target: { value: '20' } })
    fireEvent.click(kassieren)
    await waitFor(() => expect(druck).toHaveBeenCalledTimes(1))
    expect(meldung.success).toHaveBeenCalledWith(expect.stringMatching(/^Notbon gespeichert. Rückgeld 0,04\s€$/))
    const [abgelegt] = wartende(M)
    expect(abgelegt.positionen).toEqual([{ artikelnummer: 'SYN-ZANGE', bezeichnung: 'Drahtzange', einheit: 'Stk', menge: '2', preis_brutto: '9.98' }])
    expect(abgelegt.zahlungen).toEqual([{ art: 'bar', betrag: '19.96' }])
    expect(await screen.findByText(/1 wartend/)).toBeInTheDocument()

    netz(true)
    fireEvent.click(screen.getByRole('button', { name: 'Notbetrieb beenden' }))
    await waitFor(() => expect(post).toHaveBeenCalledWith('/api/v1/pos/notbons', expect.objectContaining({
      kennung: abgelegt.kennung, positionen: [{ artikelnummer: 'SYN-ZANGE', menge: '2', preis_brutto: '9.98' }] })))
    await waitFor(() => expect(wartende(M)).toEqual([]))
    expect(meldung.warning).toHaveBeenCalledWith('1 Klärfall angelegt, siehe Klärliste.')
  })

  it('nimmt eine Karte im Notbetrieb und meldet, wenn der Druck scheitert', async () => {
    vi.spyOn(bonDrucker, 'druckeNotbon').mockRejectedValue(new Error('Papier leer'))
    oeffne()
    await screen.findByRole('button', { name: /Drahtzange/ })
    netz(false)
    fireEvent.click(await screen.findByRole('button', { name: 'Notbetrieb starten' }))
    fireEvent.change(screen.getByLabelText('Artikelnummer scannen oder suchen'), { target: { value: 'syn-profi' } })
    fireEvent.submit(screen.getByLabelText('Artikelnummer scannen oder suchen'))
    expect(meldung.error).toHaveBeenCalledWith('Profimittel: Pflanzenschutz nur mit Verbindung')
    fireEvent.change(screen.getByLabelText('Artikelnummer scannen oder suchen'), { target: { value: 'SYN-ZANGE' } })
    fireEvent.submit(screen.getByLabelText('Artikelnummer scannen oder suchen'))
    fireEvent.click(screen.getByRole('radio', { name: 'Karte' }))
    fireEvent.click(screen.getByRole('button', { name: 'Kassieren und Notbon drucken' }))
    await waitFor(() => expect(meldung.error).toHaveBeenCalledWith('Der Notbon wurde nicht gedruckt: Papier leer'))
    expect(wartende(M)[0]).toMatchObject({ zahlungen: [{ art: 'karte', betrag: '9.98' }], gegeben: null })
  })

  it('verkauft nicht, wenn der Notbon nicht gespeichert werden kann', async () => {
    localStorage.setItem(`valeo-kasse-notbons:${M}`, '{kaputt')
    const druck = vi.spyOn(bonDrucker, 'druckeNotbon').mockResolvedValue()
    oeffne()
    await screen.findByRole('button', { name: /Drahtzange/ })
    netz(false)
    fireEvent.click(await screen.findByRole('button', { name: 'Notbetrieb starten' }))
    fireEvent.click(within(screen.getByRole('region', { name: 'Artikel im Notbetrieb' })).getByRole('button', { name: /Drahtzange/ }))
    fireEvent.click(screen.getByRole('radio', { name: 'Karte' }))
    fireEvent.click(screen.getByRole('button', { name: 'Kassieren und Notbon drucken' }))
    await waitFor(() => expect(meldung.error).toHaveBeenCalledWith(expect.stringContaining('bitte nicht kassieren')))
    expect(druck).not.toHaveBeenCalled()
  })

  it('zeigt den TSE-Ausfall und sperrt den Abschluss, solange Notbons warten', async () => {
    stand = { ...offen, tse_ausfall: { beginn: '2026-12-21T09:00:00Z', grund: 'TSE nicht erreichbar', vorgaenge: 3 } }
    ablegen(M, notbon('a'))
    post.mockRejectedValue(http(409))
    oeffne()
    expect(await screen.findByText('TSE ausgefallen')).toBeInTheDocument()
    expect(screen.getByText(/3 Vorgänge ohne Signatur festgehalten/)).toBeInTheDocument()
    expect(await screen.findByText(/1 Notbon aus dem Notbetrieb noch nicht nachgebucht/)).toBeInTheDocument()
    fireEvent.click(screen.getByRole('button', { name: 'Jetzt nachbuchen' }))
    await waitFor(() => expect(meldung.error).toHaveBeenCalledWith('1 Notbon noch nicht nachgebucht: abgelehnt 409'))
    fireEvent.click(screen.getByRole('button', { name: 'Kassentag' }))
    fireEvent.click(await screen.findByRole('button', { name: 'Zum Tagesabschluss' }))
    expect(await screen.findByText(/Erst den Notbon aus dem Notbetrieb nachbuchen/)).toBeInTheDocument()
  })
})

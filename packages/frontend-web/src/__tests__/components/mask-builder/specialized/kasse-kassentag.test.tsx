import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { fireEvent, render, screen, waitFor, within } from '@testing-library/react'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import KasseSurface from '@/components/mask-builder/specialized/pos/kasse-surface'
import type { KassentagStand, Tagesabschluss } from '@/components/mask-builder/specialized/pos/pos-api'
import { bonDrucker, zBonZeilen } from '@/lib/services/bon-druck'
import type { RenderPlan } from '@/components/mask-builder/render-plan/types'

const { get, post, meldung } = vi.hoisted(() => ({
  get: vi.fn(), post: vi.fn(), meldung: { error: vi.fn(), warning: vi.fn(), success: vi.fn(), info: vi.fn() },
}))
vi.mock('@/lib/api-client', () => ({ apiClient: { get, post, put: vi.fn() } }))
vi.mock('sonner', () => ({ toast: meldung }))
vi.mock('@/components/crm/CustomerCombobox', () => ({ CustomerCombobox: () => <div>Kundenwahl</div> }))

const TAG = '/api/v1/pos/kassentag'
const plan = { screenId: 'pos/terminal', actions: [{ key: 'positionen_setzen' }] } as unknown as RenderPlan
const zu: KassentagStand = { kasse: 'K1', heute: '2026-12-21', simuliert: true, heute_abgeschlossen: false, vortag_bestand: null, hinderung: null, tag: null }
const offen = (mehr: Partial<NonNullable<KassentagStand['tag']>> = {}): KassentagStand => ({ ...zu, tag: {
  id: 't1', datum: '2026-12-21', status: 'OFFEN', anfangsbestand: '100', bestand: '100', karte: '0', bewegungen: [
    { id: 'b1', art: 'anfangsbestand', zweck: 'bestand', betrag: '100', grund: 'Anfangsbestand', erstellt_von: 'anna', erstellt_am: '2026-12-21T07:00:00Z', signiert: true }], ...mehr } })
const abschluss: Tagesabschluss = {
  id: 't1', datum: '2026-12-21', z_nr: 7, z_bon_nr: 'KA-2026-12-21', kasse_id: 'K1', simuliert: true, vorgaenge: 3, umsatz_brutto_eur: '30.67',
  umsatz_bar: '20.69', umsatz_karte: '9.98', anfangsbestand: '100', einlagen: '0', entnahmen: '0', soll_bestand: '120.69', gezaehlt: '120.50',
  differenz: '-0.19', begruendung: 'Fehlbetrag', karte_abgerechnet: '9.98', abgeschlossen_von: 'anna', abgeschlossen_am: '2026-12-21T17:00:00Z',
  steuern: { '19': '19.98', '7': '10.69' }, bewegungen: [],
  verkaeufer: { name: 'Probehandel', strasse: null, plz: '26000', ort: 'Probedorf', ust_id: null, steuernummer: 'SYN-1' },
}
let stand: KassentagStand

beforeEach(() => {
  vi.clearAllMocks()
  stand = zu
  get.mockImplementation(async (url: string) => {
    if (url === TAG) return { data: stand }
    if (url === `${TAG}/abschluesse`) return { data: [abschluss] }
    if (url === `${TAG}/abschluesse/t1`) return { data: abschluss }
    if (url.endsWith('/kacheln')) return { data: [{ artikelnummer: 'A1', bezeichnung: 'Drahtzange', einheit: 'Stk', warengruppe: null, bild: null, bestand: '1', preis_brutto: '9.98', sachkunde_noetig: false, hinderung: null }] }
    return { data: [] }
  })
  post.mockImplementation(async (url: string) => {
    if (url.endsWith('/abschliessen')) return { data: abschluss }
    stand = offen()
    return { data: stand }
  })
})
const oeffne = (): void => {
  render(<QueryClientProvider client={new QueryClient({ defaultOptions: { queries: { retry: false } } })}><KasseSurface plan={plan} /></QueryClientProvider>)
}
const dialog = async (): Promise<ReturnType<typeof within>> => within(await screen.findByRole('dialog'))

describe('Kassentag', () => {
  it('verkauft erst nach dem Öffnen mit gezähltem Anfangsbestand', async () => {
    oeffne()
    expect(await screen.findByText('Die Kasse ist geschlossen')).toBeInTheDocument()
    expect(await screen.findByRole('button', { name: /Drahtzange/ })).toBeDisabled()
    const knopf = screen.getByRole('button', { name: 'Kasse öffnen' })
    expect(knopf).toBeDisabled()
    fireEvent.change(screen.getByLabelText(/Bargeld in der Kasse/), { target: { value: '100,00' } })
    fireEvent.click(knopf)
    await waitFor(() => expect(post).toHaveBeenCalledWith(`${TAG}/oeffnen`, { anfangsbestand: '100.00' }))
    await waitFor(() => expect(screen.getByRole('button', { name: /Drahtzange/ })).toBeEnabled())
    expect(screen.queryByText('Die Kasse ist geschlossen')).toBeNull()
  })

  it('übernimmt den Endbestand des Vortags ohne Eingabe', async () => {
    stand = { ...zu, vortag_bestand: '87.5' }
    oeffne()
    expect(await screen.findByText(/87,50/)).toBeInTheDocument()
    fireEvent.click(screen.getByRole('button', { name: 'Kasse öffnen' }))
    await waitFor(() => expect(post).toHaveBeenCalledWith(`${TAG}/oeffnen`, { anfangsbestand: null }))
  })

  it('druckt nach dem Abschluss den letzten Z-Bon', async () => {
    stand = { ...zu, heute_abgeschlossen: true, vortag_bestand: '120.5' }
    const druck = vi.spyOn(bonDrucker, 'druckeZBon').mockRejectedValueOnce(new Error('Papier leer'))
    oeffne()
    fireEvent.click(await screen.findByRole('button', { name: 'Z-Bon drucken' }))
    await waitFor(() => expect(druck).toHaveBeenCalledWith(abschluss))
    await waitFor(() => expect(meldung.error).toHaveBeenCalledWith('Der Z-Bon wurde nicht gedruckt: Papier leer'))
    expect(screen.queryByRole('button', { name: 'Kasse öffnen' })).toBeNull()
  })

  it('bucht eine Einlage und wiederholt nach einem Ausfall denselben Vorgang', async () => {
    stand = offen()
    oeffne()
    await waitFor(() => expect(screen.getByRole('button', { name: 'Kassentag' })).toBeEnabled())
    fireEvent.click(screen.getByRole('button', { name: 'Kassentag' }))
    const d = await dialog()
    fireEvent.click(d.getByRole('button', { name: 'Einlage' }))
    fireEvent.change(d.getByLabelText('Betrag'), { target: { value: '50' } })
    post.mockRejectedValueOnce(Object.assign(new Error('503'), { response: { status: 503, data: { detail: 'TSE: aus' } } }))
    fireEvent.click(d.getByRole('button', { name: 'Einlage buchen' }))
    await waitFor(() => expect(meldung.error).toHaveBeenCalledWith('TSE: aus'))
    await waitFor(() => expect(d.getByRole('button', { name: 'Einlage buchen' })).toBeEnabled())
    fireEvent.click(d.getByRole('button', { name: 'Einlage buchen' }))
    await waitFor(() => expect(meldung.success).toHaveBeenCalledWith('Einlage gebucht.'))
    await waitFor(() => expect(meldung.info).toHaveBeenCalledWith(expect.stringContaining('Schublade')))
    const [erster, zweiter] = post.mock.calls
    expect(erster[1]).toMatchObject({ art: 'einlage', zweck: 'bank', betrag: '50', grund: 'Wechselgeld geholt' })
    expect(zweiter).toEqual(erster)
  })

  it('holt eine fehlende Signatur nach', async () => {
    const [anfang] = offen().tag?.bewegungen ?? []
    stand = offen({ bewegungen: [{ ...anfang, id: 'b2', art: 'entnahme', zweck: 'privat', signiert: false }] })
    oeffne()
    await waitFor(() => expect(screen.getByRole('button', { name: 'Kassentag' })).toBeEnabled())
    fireEvent.click(screen.getByRole('button', { name: 'Kassentag' }))
    fireEvent.click((await dialog()).getByRole('button', { name: 'Signatur nachholen' }))
    await waitFor(() => expect(post).toHaveBeenCalledWith(`${TAG}/bewegungen/b2/signieren`, {}))
  })

  it('zählt nach Stückelung, zeigt den Sollbestand erst danach und druckt den Z-Bon', async () => {
    stand = offen()
    oeffne()
    await waitFor(() => expect(screen.getByRole('button', { name: 'Kassentag' })).toBeEnabled())
    fireEvent.click(screen.getByRole('button', { name: 'Kassentag' }))
    const d = await dialog()
    fireEvent.click(d.getByRole('button', { name: 'Zum Tagesabschluss' }))
    const abschliessen = d.getByRole('button', { name: 'Kassentag abschließen' })
    expect(abschliessen).toBeDisabled()
    expect(d.queryByText(/Bestand laut Kasse/)).toBeNull()
    fireEvent.change(d.getByLabelText(/^Anzahl 100,00/), { target: { value: '1' } })
    fireEvent.change(d.getByLabelText(/^Anzahl 0,50/), { target: { value: 'x' } })
    expect(d.getByText('Anzahl prüfen')).toBeInTheDocument()
    fireEvent.change(d.getByLabelText(/^Anzahl 0,50/), { target: { value: '41' } })
    fireEvent.change(d.getByLabelText(/Kassenschnitt/), { target: { value: '9,98' } })
    fireEvent.change(d.getByLabelText(/Begründung/), { target: { value: 'Fehlbetrag' } })
    fireEvent.click(abschliessen)
    await waitFor(() => expect(post).toHaveBeenCalledWith(`${TAG}/abschliessen`, {
      gezaehlt: '120.50', zaehlung: { '100': 1, '0.50': 41 }, karte_abgerechnet: '9.98', begruendung: 'Fehlbetrag' }))
    expect(await d.findByText('Bestand laut Kasse')).toBeInTheDocument()
    expect(d.getByText(/Dieser Tag wird nicht in die Finanzbuchhaltung gebucht/)).toBeInTheDocument()
    const druck = vi.spyOn(bonDrucker, 'druckeZBon').mockResolvedValueOnce()
    fireEvent.click(d.getByRole('button', { name: 'Z-Bon drucken' }))
    await waitFor(() => expect(druck).toHaveBeenCalledWith(abschluss))
    fireEvent.click(d.getByRole('button', { name: 'Fertig' }))
    await waitFor(() => expect(screen.queryByRole('dialog')).toBeNull())
  })

  it('führt einen alten oder unterbrochenen Kassentag zum Abschluss', async () => {
    stand = { ...offen({ status: 'IN_ABSCHLUSS', datum: '2026-12-20' }), hinderung: 'Der Kassentag wird gerade abgeschlossen.' }
    oeffne()
    fireEvent.click(await screen.findByRole('button', { name: 'Zum Tagesabschluss' }))
    const d = await dialog()
    expect(d.getByText(/Zählung steht fest/)).toBeInTheDocument()
    fireEvent.click(d.getByRole('button', { name: 'Kassentag abschließen' }))
    await waitFor(() => expect(post).toHaveBeenCalledWith(`${TAG}/abschliessen`, expect.objectContaining({ zaehlung: null })))
  })

  it('meldet, wenn der Kassentag nicht geladen wird', async () => {
    get.mockImplementation(async (url: string) => { if (url === TAG) throw new Error('Netz weg'); return { data: [] } })
    oeffne()
    expect(await screen.findByText(/Kassentag nicht geladen/)).toBeInTheDocument()
  })

  it('druckt auf den Z-Bon alle Bestände und die Steuersätze', () => {
    const text = zBonZeilen(abschluss).map((z) => `${z.links} ${z.rechts ?? ''}`).join('\n')
    for (const teil of ['Probehandel', 'TAGESABSCHLUSS Z-NR. 7', 'TESTBETRIEB', 'KA-2026-12-21', 'Umsatz EUR 30,67', 'brutto zu 19 % USt 19,98',
      'Anfangsbestand 100,00', 'Bestand Soll 120,69', 'Gezählt 120,50', 'Differenz -0,19', 'Begründung: Fehlbetrag', 'Abgeschlossen von: anna']) {
      expect(text).toContain(teil)
    }
  })
})

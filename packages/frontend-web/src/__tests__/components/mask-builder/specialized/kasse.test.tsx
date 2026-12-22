import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { fireEvent, render, screen, waitFor, within } from '@testing-library/react'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import KasseSurface from '@/components/mask-builder/specialized/pos/kasse-surface'
import { PosWorkbench } from '@/components/mask-builder/specialized/pos/pos-workbench'
import { eingabe, type Bon, type BonBeleg, type PositionEingabe } from '@/components/mask-builder/specialized/pos/pos-api'
import { bonBytes, bonHtml } from '@/lib/services/bon-druck'
import type { RenderPlan } from '@/components/mask-builder/render-plan/types'

const { get, post, put, meldung } = vi.hoisted(() => ({
  get: vi.fn(), post: vi.fn(), put: vi.fn(),
  meldung: { error: vi.fn(), warning: vi.fn(), success: vi.fn(), info: vi.fn() },
}))
vi.mock('@/lib/api-client', () => ({ apiClient: { get, post, put } }))
vi.mock('sonner', () => ({ toast: meldung }))
vi.mock('@/components/crm/CustomerCombobox', () => ({ CustomerCombobox: () => <div>Kundenwahl</div> }))

const WEG = '/api/v1/pos/verkauf'
const plan = { screenId: 'pos/terminal', actions: [{ key: 'positionen_setzen' }] } as unknown as RenderPlan
const ohneRecht = { screenId: 'pos/terminal', actions: [{ key: 'positionen_setzen', disabled: true }] } as unknown as RenderPlan
const KACHELN = [
  { artikelnummer: 'A1', bezeichnung: 'Drahtzange', einheit: 'Stk', warengruppe: null, bild: null, bestand: '10.000', preis_brutto: '9.98', sachkunde_noetig: false, hinderung: null },
  { artikelnummer: 'A2', bezeichnung: 'Ohne Preis', einheit: 'Stk', warengruppe: null, bild: null, bestand: null, preis_brutto: null, sachkunde_noetig: false, hinderung: 'Artikel A2 hat keinen Verkaufspreis.' },
]

function bon(positionen: PositionEingabe[], mehr: Partial<Bon> = {}): Bon {
  const gesamt = positionen.reduce((s, p) => s + Number(p.menge) * 9.98, 0).toFixed(2)
  return {
    id: 'b1', nummer: 'POS-1', art: 'verkauf', grund: null, original_nummer: null, status: 'draft', version: 1, kunde_id: null, kunde: null, notiz: null,
    positionen: positionen.map((p, i) => ({
      position: i + 1, artikelnummer: p.artikelnummer, bezeichnung: 'Drahtzange', menge: p.menge, einheit: 'Stk', preis_brutto: '9.98',
      rabatt_prozent: p.rabatt_prozent ?? '0', rabatt_gewaehlt: p.rabatt_prozent, steuersatz: '19', gesamt_brutto: gesamt, charge: p.charge, charge_fehlt: false,
    })),
    steuern: [{ steuersatz: '19', netto: '8.39', steuer: '1.59', brutto: gesamt }], netto: '8.39', steuer: '1.59', gesamt,
    zahlungen: [], gegeben: null, rueckgeld: null, sachkunde: { erforderlich: false, erfuellt: true, positionen: [] },
    tse: { zustand: 'ACTIVE', transaktion: 'b1', transaktionsnummer: '77', kasse: 'CLIENT-1', seriennummer: 'TSE-SERIE', signatur: null, signaturzaehler: null, qr_code: null, beginn: '2026-12-21T10:00:00Z', ende: null, simuliert: true },
    ...mehr,
  }
}

const beleg: BonBeleg = {
  ...bon([{ artikelnummer: 'A1', menge: '2', rabatt_prozent: null, charge: null }], {
    status: 'completed', gesamt: '19.96', zahlungen: [{ art: 'bar', betrag: '19.96' }], gegeben: '50', rueckgeld: '30.04',
    tse: { zustand: 'FINISHED', transaktion: 'b1', transaktionsnummer: '77', kasse: 'CLIENT-1', seriennummer: 'TSE-SERIE', signatur: 'S'.repeat(120), signaturzaehler: 42, qr_code: 'V0;Kasse;77', beginn: '2026-12-21T10:00:00Z', ende: '2026-12-21T10:02:00Z', simuliert: true },
  }),
  verkaeufer: { name: 'Probe & Söhne <Landhandel>', strasse: 'Hofweg 1', plz: '26000', ort: 'Probedorf', ust_id: null, steuernummer: 'SYN-1' },
  fehlende_angaben: ['Straße des Unternehmens'],
}

const rueckgabe: Bon = {
  ...bon([{ artikelnummer: 'A1', menge: '-2', rabatt_prozent: null, charge: null }]), id: 'r1', nummer: 'PRT-1', art: 'retoure',
  status: 'completed', grund: 'Ware defekt', original_nummer: 'POS-1', gesamt: '-19.95', zahlungen: [{ art: 'bar', betrag: '-19.95' }],
}
const position = { artikelnummer: 'A1', bezeichnung: 'Drahtzange', einheit: 'Stk', charge: null }
const stand = {
  id: 'b1', nummer: 'POS-1', status: 'completed', kunde: null, gesamt: '29.93', bezahlt_am: '2026-12-21T10:02:00Z', hinderung: null,
  storno_moeglich: true, karte_offen: '0', ruecknahmen: [],
  positionen: [{ ...position, position: 1, menge: '3.000', gesamt_brutto: '29.93', rest_menge: '3.000', rest_brutto: '29.93' }],
}

let offene: unknown[]

beforeEach(() => {
  vi.clearAllMocks()
  offene = []
  get.mockImplementation((url: string) => {
    if (url === `${WEG}/kacheln`) return Promise.resolve({ data: KACHELN })
    if (url === `${WEG}/warengruppen`) return Promise.resolve({ data: [] })
    if (url === `${WEG}/offene`) return Promise.resolve({ data: offene })
    if (url === `${WEG}/artikel`) return Promise.resolve({ data: { artikelnummer: 'A1', bezeichnung: 'Drahtzange', einheit: 'Stk', code_einheit: null } })
    if (url === `${WEG}/b1/beleg`) return Promise.resolve({ data: beleg })
    if (url === `${WEG}/r1/beleg`) return Promise.resolve({ data: { ...beleg, ...rueckgabe } })
    if (url === `${WEG}/bons`) return Promise.resolve({ data: [
      { id: 'b1', nummer: 'POS-1', art: 'verkauf', status: 'completed', datum: '2026-12-21T10:02:00Z', gesamt: '29.93', kunde: null, original_nummer: null }] })
    if (url === `${WEG}/b1/ruecknahme`) return Promise.resolve({ data: stand })
    return Promise.reject(new Error(`unerwartet: ${url}`))
  })
  post.mockImplementation((url: string, rumpf: { positionen: PositionEingabe[] }) => {
    if (url === WEG) return Promise.resolve({ data: bon(rumpf.positionen) })
    if (url === `${WEG}/b1/abschliessen`) return Promise.resolve({ data: beleg })
    return Promise.reject(new Error(`unerwartet: ${url}`))
  })
  put.mockImplementation((_url: string, rumpf: { positionen: PositionEingabe[] }) => Promise.resolve({ data: bon(rumpf.positionen) }))
})

function oeffne(p = plan): void {
  render(<QueryClientProvider client={new QueryClient({ defaultOptions: { queries: { retry: false } } })}><KasseSurface plan={p} /></QueryClientProvider>)
}

const scanne = (code: string): void => {
  const feld = screen.getByRole('searchbox', { name: 'Artikel scannen oder suchen' })
  fireEvent.change(feld, { target: { value: code } })
  fireEvent.submit(feld)
}

describe('Kasse', () => {
  it('verliert beim schnellen Scannen nichts und beginnt nur einen Bon', async () => {
    oeffne()
    scanne('4006381333931')
    scanne('4006381333931')
    scanne('4006381333931')
    await waitFor(() => expect(put).toHaveBeenCalledTimes(2))
    expect(post).toHaveBeenCalledTimes(1)
    expect(put.mock.lastCall?.[1]).toEqual({ version: 1, positionen: [{ artikelnummer: 'A1', menge: '3', rabatt_prozent: null, charge: null }] })
    expect(await screen.findByText(/3 Stk ×/)).toBeInTheDocument()
  })

  it('übernimmt die Charge aus dem QR-Code und trennt Positionen je Charge', async () => {
    const qr = 'https://id.gs1.org/01/04006381333931/10/LOS-7'
    get.mockImplementation((url: string, optionen?: { params?: { code?: string } }) => {
      if (url === `${WEG}/artikel`) {
        const los = optionen?.params?.code === qr ? 'LOS-7' : null
        return Promise.resolve({ data: { artikelnummer: 'A1', bezeichnung: 'Drahtzange', einheit: 'Stk', code_einheit: null, charge_aus_code: los } })
      }
      if (url === `${WEG}/kacheln`) return Promise.resolve({ data: KACHELN })
      if (url === `${WEG}/offene`) return Promise.resolve({ data: [] })
      return Promise.resolve({ data: [] })
    })
    oeffne()
    scanne(qr)
    scanne(qr)
    scanne('4006381333931')
    await waitFor(() => expect(put).toHaveBeenCalledTimes(2))
    expect(get).toHaveBeenCalledWith(`${WEG}/artikel`, { params: { code: qr } })
    expect(put.mock.lastCall?.[1]).toEqual({ version: 1, positionen: [
      { artikelnummer: 'A1', menge: '2', rabatt_prozent: null, charge: 'LOS-7' },
      { artikelnummer: 'A1', menge: '1', rabatt_prozent: null, charge: null }] })
  })

  it('zeigt unverkäufliche Artikel mit Grund und sperrt sie', async () => {
    oeffne()
    expect(await screen.findByRole('button', { name: /Ohne Preis/ })).toBeDisabled()
    expect(screen.getByText('Artikel A2 hat keinen Verkaufspreis.')).toBeInTheDocument()
    expect(screen.getByRole('button', { name: 'Bezahlen' })).toBeDisabled()
  })

  it('kassiert bar mit Rückgeld und nennt fehlende Bonangaben', async () => {
    oeffne()
    fireEvent.click(await screen.findByRole('button', { name: /Drahtzange/ }))
    await waitFor(() => expect(screen.getByRole('button', { name: 'Bezahlen' })).toBeEnabled())
    fireEvent.click(screen.getByRole('button', { name: 'Bezahlen' }))
    const dialog = await screen.findByRole('dialog')
    const gegeben = within(dialog).getByLabelText(/Bar erhalten/)
    fireEvent.change(gegeben, { target: { value: '5' } })
    expect(within(dialog).getByText('Der Betrag reicht nicht aus.')).toBeInTheDocument()
    expect(within(dialog).getByRole('button', { name: /Bon abschließen/ })).toBeDisabled()
    fireEvent.click(within(dialog).getByRole('button', { name: /^50,00/ }))
    expect(within(dialog).getByText(/40,02/)).toBeInTheDocument()
    fireEvent.submit(gegeben)
    await waitFor(() => expect(post).toHaveBeenCalledWith(`${WEG}/b1/abschliessen`, { zahlungen: [{ art: 'bar', betrag: '9.98' }], gegeben: '50.00' }))
    expect(await screen.findByText('Bon POS-1 bezahlt')).toBeInTheDocument()
    // Bargeld geflossen, kein Bondrucker verbunden: Die Kasse sagt, dass die Schublade nicht von selbst aufgeht.
    await waitFor(() => expect(meldung.info).toHaveBeenCalledWith(expect.stringContaining('Schublade mit dem Schlüssel')))
    expect(await screen.findByText(/fehlen Pflichtangaben: Straße des Unternehmens/)).toBeInTheDocument()
    expect(screen.getByText(/TSE ist simuliert/)).toBeInTheDocument()
    fireEvent.click(screen.getByRole('button', { name: 'Neuer Verkauf' }))
    expect(screen.getByRole('heading', { name: 'Neuer Bon' })).toBeInTheDocument()
  })

  it('teilt die Zahlung erst nach Bestätigung des Kartenterminals', async () => {
    oeffne()
    fireEvent.click(await screen.findByRole('button', { name: /Drahtzange/ }))
    await waitFor(() => expect(screen.getByRole('button', { name: 'Bezahlen' })).toBeEnabled())
    fireEvent.click(screen.getByRole('button', { name: 'Bezahlen' }))
    const dialog = await screen.findByRole('dialog')
    fireEvent.click(within(dialog).getByRole('button', { name: 'Geteilt' }))
    fireEvent.change(within(dialog).getByLabelText('Davon mit Karte'), { target: { value: '4,98' } })
    const abschluss = within(dialog).getByRole('button', { name: /Bon abschließen/ })
    expect(abschluss).toBeDisabled()
    fireEvent.click(within(dialog).getByRole('checkbox'))
    fireEvent.click(abschluss)
    await waitFor(() => expect(post).toHaveBeenCalledWith(`${WEG}/b1/abschliessen`, {
      zahlungen: [{ art: 'bar', betrag: '5.00' }, { art: 'karte', betrag: '4.98' }], gegeben: null }))
  })

  it('sperrt Bezahlen ohne Sachkundenachweis', async () => {
    post.mockImplementation((_url: string, rumpf: { positionen: PositionEingabe[] }) => Promise.resolve({
      data: bon(rumpf.positionen, { sachkunde: { erforderlich: true, erfuellt: false, positionen: [{ position: 1, artikelnummer: 'A1' }] } }) }))
    oeffne()
    fireEvent.click(await screen.findByRole('button', { name: /Drahtzange/ }))
    fireEvent.click(await screen.findByRole('button', { name: 'Sachkundenachweis erfassen' }))
    expect(within(await screen.findByRole('dialog')).getByRole('button', { name: 'Nachweis übernehmen' })).toBeDisabled()
    expect(screen.queryByText('Bezahlen')).toBeNull()
  })

  it('liest nach einem fremden Stand den Bon neu und meldet den Grund', async () => {
    oeffne()
    fireEvent.click(await screen.findByRole('button', { name: /Drahtzange/ }))
    await screen.findByText(/1 Stk ×/)
    const konflikt = Object.assign(new Error('409'), { response: { status: 409, data: { detail: 'Der Bon wurde inzwischen an anderer Stelle geändert.' } } })
    put.mockRejectedValueOnce(konflikt)
    const lesen = get.getMockImplementation()
    get.mockImplementation((url: string) => (url === `${WEG}/b1`
      ? Promise.resolve({ data: bon([{ artikelnummer: 'A1', menge: '7', rabatt_prozent: null, charge: null }]) }) : lesen?.(url)))
    fireEvent.click(screen.getByRole('button', { name: /Drahtzange.*Bestand/ }))
    expect(await screen.findByText(/7 Stk ×/)).toBeInTheDocument()
    expect(meldung.error).toHaveBeenCalledWith('Der Bon wurde inzwischen an anderer Stelle geändert.')
  })

  it('bietet einem signierten Bon nur den Abschluss an', async () => {
    offene = [{ id: 'b1', doc_number: 'POS-1', total_gross: '9.98', created_at: '2026-12-21T10:00:00Z', kunde: null, notiz: 'Hof', positionen: 1, signiert: true }]
    const signiert = bon([{ artikelnummer: 'A1', menge: '1', rabatt_prozent: null, charge: null }], { zahlungen: [{ art: 'karte', betrag: '9.98' }] })
    signiert.tse = beleg.tse
    const lesen = get.getMockImplementation()
    get.mockImplementation((url: string) => (url === `${WEG}/b1` ? Promise.resolve({ data: signiert }) : lesen?.(url)))
    oeffne()
    await screen.findByText('1')
    fireEvent.click(screen.getByRole('button', { name: /Offene Bons/ }))
    fireEvent.click(await screen.findByRole('button', { name: /Hof/ }))
    fireEvent.click(await screen.findByRole('button', { name: 'Abschluss wiederholen' }))
    await waitFor(() => expect(post).toHaveBeenCalledWith(`${WEG}/b1/abschliessen`, { zahlungen: [{ art: 'karte', betrag: '9.98' }], gegeben: null }))
    expect(screen.queryByRole('button', { name: 'Parken' })).toBeNull()
  })

  it('sperrt den Verkauf ohne Schreibrecht und lehnt fremde Verträge ab', async () => {
    oeffne(ohneRecht)
    expect(await screen.findByRole('button', { name: /Drahtzange/ })).toBeDisabled()
    render(<PosWorkbench contract={{ type: 'pos_workbench', id: 'pos/x' }} plan={plan} />)
    expect(screen.getByRole('alert')).toHaveTextContent('Kasse ist nicht verfügbar')
  })
})

describe('Kasseneingabe und Bondruck', () => {
  it('liest deutsche Beträge und weist Unlesbares ab', () => {
    expect(['1.234,50', '12,5', '12.5', '7'].map((t) => eingabe(t, 2))).toEqual(['1234.50', '12.5', '12.5', '7'])
    expect(['', '-1', '1,234', 'abc', '1,2,3'].map((t) => eingabe(t, 2))).toEqual([null, null, null, null, null])
  })

  it('druckt die Pflichtangaben ungekürzt und maskiert HTML', async () => {
    const html = await bonHtml(beleg)
    for (const text of ['Probe &amp; Söhne &lt;Landhandel&gt;', 'Hofweg 1', '26000 Probedorf', 'POS-1', '30,04', 'TSE-SERIE', 'S'.repeat(120), 'Transaktion: 77', 'Signaturzähler: 42', 'Beginn: ', 'Ende: ', 'TESTBETRIEB', '<svg']) {
      expect(html).toContain(text)
    }
    const daten = bonBytes(beleg)
    const druck = Array.from(daten, (b) => String.fromCharCode(b)).join('')
    expect(druck.replace(/\n/g, '')).toContain('S'.repeat(120))
    expect(druck).toContain('Söhne')
    expect(druck).toContain('V0;Kasse;77')
    expect(druck.split('\n').filter((z) => /^[ -~]+$/.test(z)).every((z) => z.length <= 42)).toBe(true)
  })
})

describe('Rückgabe und Storno', () => {
  const oeffneBon = async (): Promise<HTMLElement> => {
    oeffne()
    fireEvent.click(screen.getByRole('button', { name: 'Rückgabe' }))
    const dialog = await screen.findByRole('dialog')
    fireEvent.click(await within(dialog).findByRole('button', { name: /POS-1/ }))
    await within(dialog).findByText('Was kommt zurück?')
    return dialog
  }

  it('erstattet die gewählte Menge und wiederholt nach einem Ausfall denselben Vorgang', async () => {
    const dialog = await oeffneBon()
    expect(within(dialog).getByRole('button', { name: /erstatten$/ })).toBeDisabled()
    fireEvent.click(within(dialog).getByRole('button', { name: 'Drahtzange: mehr' }))
    fireEvent.click(within(dialog).getByRole('button', { name: 'Drahtzange: mehr' }))
    fireEvent.click(within(dialog).getByRole('button', { name: 'Ware defekt' }))
    const buchen = within(dialog).getByRole('button', { name: /19,95.*erstatten$/ })

    post.mockRejectedValueOnce({ response: { status: 503, data: { detail: 'TSE: aus' } } })
    fireEvent.click(buchen)
    await waitFor(() => expect(meldung.error).toHaveBeenCalled())
    post.mockResolvedValueOnce({ data: rueckgabe })
    await waitFor(() => expect(buchen).toBeEnabled())
    fireEvent.click(buchen)
    expect(await screen.findByText('Rückgabe PRT-1 gebucht')).toBeInTheDocument()

    const [erster, zweiter] = post.mock.calls
    expect(erster[0]).toBe(`${WEG}/b1/ruecknahme`)
    expect(erster[1]).toMatchObject({ art: 'retoure', grund: 'Ware defekt', erstattung: 'bar', positionen: [{ position: 1, menge: '2', einlagern: true }] })
    expect(zweiter[1]).toEqual(erster[1]) // gleiche Vorgangskennung: der Server bucht nur einmal
    expect(screen.getByText('Bar auszahlen').nextSibling).toHaveTextContent('19,95')
  })

  it('nimmt nicht mehr zurück, als auf dem Bon steht', async () => {
    const dialog = await oeffneBon()
    fireEvent.change(within(dialog).getByLabelText('Rückgabemenge Drahtzange'), { target: { value: '4' } })
    fireEvent.click(within(dialog).getByRole('button', { name: 'Ware defekt' }))
    expect(within(dialog).getByText('Menge zwischen 0 und 3.')).toBeInTheDocument()
    expect(within(dialog).getByRole('button', { name: /erstatten$/ })).toBeDisabled()
  })

  it('storniert den ganzen Bon nur mit Grund', async () => {
    const dialog = await oeffneBon()
    const storno = within(dialog).getByRole('button', { name: /Ganzen Bon stornieren/ })
    expect(storno).toBeDisabled()
    fireEvent.click(within(dialog).getByRole('button', { name: 'Falsch kassiert' }))
    post.mockResolvedValueOnce({ data: { ...rueckgabe, art: 'storno' } })
    fireEvent.click(storno)
    await waitFor(() => expect(post.mock.lastCall?.[1]).toMatchObject({ art: 'storno', grund: 'Falsch kassiert', positionen: [] }))
    expect(await screen.findByText('Storno PRT-1 gebucht')).toBeInTheDocument()
  })

  it('kennzeichnet Rückgabe und Nachdruck auf dem Bon', async () => {
    const html = await bonHtml({ ...beleg, ...rueckgabe }, { nachdruck: true })
    for (const text of ['NACHDRUCK', 'RÜCKGABE', 'POS-1', 'Ware defekt', '-19,95']) expect(html).toContain(text)
    expect(await bonHtml(beleg)).not.toContain('NACHDRUCK')
  })
})

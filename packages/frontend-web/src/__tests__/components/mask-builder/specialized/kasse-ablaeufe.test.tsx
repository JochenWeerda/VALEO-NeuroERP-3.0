import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { fireEvent, render, screen, waitFor, within } from '@testing-library/react'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import KasseSurface from '@/components/mask-builder/specialized/pos/kasse-surface'
import type { Bon, BonBeleg, PositionEingabe } from '@/components/mask-builder/specialized/pos/pos-api'
import { BonDrucker, bonDrucker } from '@/lib/services/bon-druck'
import type { RenderPlan } from '@/components/mask-builder/render-plan/types'

const { get, post, put, meldung } = vi.hoisted(() => ({
  get: vi.fn(), post: vi.fn(), put: vi.fn(),
  meldung: { error: vi.fn(), warning: vi.fn(), success: vi.fn(), info: vi.fn() },
}))
vi.mock('@/lib/api-client', () => ({ apiClient: { get, post, put } }))
vi.mock('sonner', () => ({ toast: meldung }))
vi.mock('@/components/crm/CustomerCombobox', () => ({
  CustomerCombobox: ({ value, onChange }: { value: { company_name: string } | null; onChange: (_w: unknown) => void }) => (
    <div>
      <span>Kunde: {value?.company_name ?? 'keiner'}</span>
      <button type="button" onClick={() => onChange({ id: 'k1', customer_number: '1', company_name: 'Hof Probe' })}>Hof Probe wählen</button>
      <button type="button" onClick={() => onChange(null)}>Kunde entfernen</button>
    </div>
  ),
}))

const WEG = '/api/v1/pos/verkauf'
const plan = { screenId: 'pos/terminal', actions: [{ key: 'positionen_setzen' }] } as unknown as RenderPlan
const kachel = (artikelnummer: string, bezeichnung: string, sachkunde = false) => ({
  artikelnummer, bezeichnung, einheit: 'Stk', warengruppe: null, bild: null, bestand: '10', preis_brutto: '9.98', sachkunde_noetig: sachkunde, hinderung: null })
const TSE = {
  zustand: 'FINISHED', transaktion: 'b1', transaktionsnummer: '77', kasse: 'CLIENT-1', seriennummer: 'TSE-SERIE', signatur: 'SIG',
  signaturzaehler: 42, qr_code: null, beginn: '2026-12-21T10:00:00Z', ende: '2026-12-21T10:02:00Z', simuliert: false,
}

/** Stand des Servers: Er rechnet, die Oberfläche zeigt. */
let stand: Bon
function bon(zeilen: PositionEingabe[], mehr: Partial<Bon> = {}): Bon {
  const gesamt = zeilen.reduce((s, z) => s + Number(z.menge) * 9.98, 0).toFixed(2)
  return {
    id: 'b1', nummer: 'POS-1', art: 'verkauf', grund: null, original_nummer: null, status: 'draft', version: 1, kunde_id: null, kunde: null, notiz: null,
    positionen: zeilen.map((z, i) => ({
      position: i + 1, artikelnummer: z.artikelnummer, bezeichnung: `Ware ${z.artikelnummer}`, menge: z.menge, einheit: 'Stk', preis_brutto: '9.98',
      rabatt_prozent: z.rabatt_prozent ?? '0', rabatt_gewaehlt: z.rabatt_prozent, steuersatz: '19', gesamt_brutto: '9.98', charge: z.charge,
      charge_fehlt: z.artikelnummer === 'A2' && !z.charge,
    })),
    steuern: [{ steuersatz: '19', netto: '8.39', steuer: '1.59', brutto: gesamt }], netto: '8.39', steuer: '1.59', gesamt, zahlungen: [],
    gegeben: null, rueckgeld: null, sachkunde: { erforderlich: false, erfuellt: true, positionen: [] }, tse: { ...TSE, zustand: 'ACTIVE' }, ...mehr,
  }
}
const verkaeufer = { name: 'Probehandel', strasse: null, plz: '26000', ort: 'Probedorf', ust_id: 'DE-SYN', steuernummer: null }
const beleg = (): BonBeleg => ({ ...stand, verkaeufer, fehlende_angaben: [] })

beforeEach(() => {
  vi.clearAllMocks()
  stand = bon([])
  get.mockImplementation(async (url: string) => {
    if (url === `${WEG}/kacheln`) return { data: [kachel('A1', 'Drahtzange'), kachel('A2', 'Profimittel', true)] }
    if (url === `${WEG}/warengruppen`) return { data: [{ warengruppe: 'Futter', artikel: 2 }, { warengruppe: 'Werkzeug', artikel: 1 }] }
    if (url === `${WEG}/offene`) return { data: [] }
    if (url === `${WEG}/artikel`) return { data: { artikelnummer: 'A1', bezeichnung: 'Drahtzange', einheit: 'Stk', code_einheit: 'Karton' } }
    if (url === `${WEG}/b1/beleg`) return { data: beleg() }
    throw new Error(`unerwartet: ${url}`)
  })
  post.mockImplementation(async (url: string, rumpf: { positionen: PositionEingabe[]; kunde_id: string | null; zahlungen: Bon['zahlungen'] }) => {
    if (url === WEG) stand = bon(rumpf.positionen, rumpf.kunde_id ? { kunde_id: rumpf.kunde_id, kunde: 'Hof Probe' } : {})
    else if (url === `${WEG}/b1/sachkunde-vorlage`) stand = { ...stand, sachkunde: { ...stand.sachkunde, erfuellt: true } }
    else if (url === `${WEG}/b1/abschliessen`) stand = { ...stand, status: 'completed', zahlungen: rumpf.zahlungen, tse: TSE }
    return { data: stand }
  })
  put.mockImplementation(async (url: string, rumpf: { positionen: PositionEingabe[]; kunde_id: string | null }) => {
    stand = url.endsWith('/kunde') ? { ...stand, kunde_id: rumpf.kunde_id, kunde: rumpf.kunde_id ? 'Hof Probe' : null } : bon(rumpf.positionen)
    return { data: stand }
  })
})

function oeffne(): void {
  render(<QueryClientProvider client={new QueryClient({ defaultOptions: { queries: { retry: false } } })}><KasseSurface plan={plan} /></QueryClientProvider>)
}
async function tippe(name: string): Promise<void> {
  fireEvent.click(await screen.findByRole('button', { name: new RegExp(`^${name}`) }))
  await waitFor(() => expect(screen.getByRole('region', { name: 'Bon' })).toHaveAttribute('aria-busy', 'false'))
}
const dialog = async (): Promise<ReturnType<typeof within>> => within(await screen.findByRole('dialog'))
const geschlossen = async (): Promise<void> => { await waitFor(() => expect(screen.queryByRole('dialog')).toBeNull()) }

describe('Bon bearbeiten', () => {
  it('ändert Menge, Rabatt und Charge einer Position und prüft die Eingabe vorher', async () => {
    oeffne()
    await tippe('Drahtzange')
    fireEvent.click(await screen.findByRole('button', { name: 'Ware A1 bearbeiten' }))
    const d = await dialog()
    expect(d.getByRole('button', { name: 'Entfernen' })).toBeDisabled() // letzte Position: Bon abbrechen
    fireEvent.change(d.getByLabelText('Menge (Stk)'), { target: { value: '0' } })
    fireEvent.change(d.getByLabelText(/Rabatt in %/), { target: { value: '101' } })
    expect(d.getByText(/Menge größer 0/)).toBeInTheDocument()
    expect(d.getByText('Rabatt zwischen 0 und 100.')).toBeInTheDocument()
    fireEvent.submit(d.getByLabelText('Menge (Stk)'))
    expect(put).not.toHaveBeenCalled()
    fireEvent.change(d.getByLabelText('Menge (Stk)'), { target: { value: '2,5' } })
    fireEvent.change(d.getByLabelText(/Rabatt in %/), { target: { value: '5' } })
    fireEvent.change(d.getByLabelText('Charge'), { target: { value: ' CH-1 ' } })
    fireEvent.click(d.getByRole('button', { name: 'Übernehmen' }))
    await geschlossen()
    expect(put).toHaveBeenCalledWith(`${WEG}/b1/positionen`, {
      version: 1, positionen: [{ artikelnummer: 'A1', menge: '2.5', rabatt_prozent: '5', charge: 'CH-1' }] })
    expect(screen.getByText(/2,5 Stk × .*− 5 % · Charge CH-1/)).toBeInTheDocument()
  })

  it('entfernt eine von zwei Positionen und meldet eine fehlende Charge', async () => {
    oeffne()
    await tippe('Drahtzange')
    await tippe('Profimittel')
    expect(await screen.findByText('Charge fehlt')).toBeInTheDocument()
    fireEvent.click(screen.getByRole('button', { name: 'Ware A2 bearbeiten' }))
    fireEvent.click((await dialog()).getByRole('button', { name: 'Entfernen' }))
    await geschlossen()
    expect(screen.queryByText('Charge fehlt')).toBeNull()
    expect(stand.positionen).toHaveLength(1)
  })

  it('lässt die Eingabe stehen, wenn der Server ablehnt', async () => {
    oeffne()
    await tippe('Drahtzange')
    fireEvent.click(await screen.findByRole('button', { name: 'Ware A1 bearbeiten' }))
    put.mockRejectedValueOnce(Object.assign(new Error('422'), { response: { status: 422, data: { detail: 'Rabatt nur bis 5 %.' } } }))
    const d = await dialog()
    fireEvent.change(d.getByLabelText(/Rabatt in %/), { target: { value: '20' } })
    fireEvent.click(d.getByRole('button', { name: 'Übernehmen' }))
    await waitFor(() => expect(meldung.error).toHaveBeenCalledWith('Rabatt nur bis 5 %.'))
    expect(d.getByLabelText(/Rabatt in %/)).toHaveValue('20')
    expect(get).not.toHaveBeenCalledWith(`${WEG}/b1`) // fachliche Ablehnung: der Stand ist unverändert
  })

  it('merkt den Kunden vor dem ersten Artikel vor und ändert ihn danach am Bon', async () => {
    oeffne()
    fireEvent.click(screen.getByRole('button', { name: 'Hof Probe wählen' }))
    expect(await screen.findByText('Kunde: Hof Probe')).toBeInTheDocument()
    expect(put).not.toHaveBeenCalled()
    await tippe('Drahtzange')
    expect(post).toHaveBeenCalledWith(WEG, expect.objectContaining({ kunde_id: 'k1' }))
    fireEvent.click(screen.getByRole('button', { name: 'Kunde entfernen' }))
    await waitFor(() => expect(put).toHaveBeenCalledWith(`${WEG}/b1/kunde`, { kunde_id: null, version: 1 }))
    expect(await screen.findByText('Kunde: keiner')).toBeInTheDocument()
  })

  it('filtert nach Warengruppe und warnt bei einem Strichcode der Verpackung', async () => {
    oeffne()
    fireEvent.click(await screen.findByRole('button', { name: 'Werkzeug' }))
    await waitFor(() => expect(get).toHaveBeenCalledWith(`${WEG}/kacheln`,
      expect.objectContaining({ params: expect.objectContaining({ warengruppe: 'Werkzeug' }) })))
    const feld = screen.getByRole('searchbox')
    fireEvent.keyDown(document.body, { key: '4' }) // Handscanner ohne Fokus
    expect(feld).toHaveFocus()
    fireEvent.change(feld, { target: { value: '400' } })
    fireEvent.submit(feld)
    await waitFor(() => expect(meldung.warning).toHaveBeenCalledWith(expect.stringContaining('Verpackung „Karton“')))
  })

  it('gibt einen unbekannten Code zurück ins Suchfeld', async () => {
    oeffne()
    get.mockRejectedValue(Object.assign(new Error('404'), { response: { status: 404, data: { detail: 'Kein Artikel zu 999.' } } }))
    const feld = screen.getByRole('searchbox')
    fireEvent.change(feld, { target: { value: '999' } })
    fireEvent.submit(feld)
    await waitFor(() => expect(meldung.error).toHaveBeenCalledWith('Kein Artikel zu 999.'))
    expect(feld).toHaveValue('999')
    expect(post).not.toHaveBeenCalled()
  })

  it('meldet, wenn Artikel und offene Bons nicht geladen werden', async () => {
    get.mockRejectedValue(new Error('Netz weg'))
    oeffne()
    expect(await screen.findByText(/Artikel konnten nicht geladen werden/)).toBeInTheDocument()
    expect(await screen.findByText(/Offene Bons nicht geladen/)).toBeInTheDocument()
    fireEvent.click(screen.getByRole('button', { name: 'Erneut laden' }))
    fireEvent.click(screen.getByRole('button', { name: /Offene Bons/ }))
    expect((await dialog()).getByText('Es sind keine weiteren Bons offen.')).toBeInTheDocument()
  })
})

describe('Sachkunde, Parken und Abbruch', () => {
  it('erfasst den Nachweis des Beauftragten nur mit geprüfter Vollmacht', async () => {
    oeffne()
    const anlegen = post.getMockImplementation()
    post.mockImplementationOnce(async (url: string, rumpf: unknown) => {
      await anlegen?.(url, rumpf)
      stand = { ...stand, sachkunde: { erforderlich: true, erfuellt: false, positionen: [{ position: 1, artikelnummer: 'A2' }] } }
      return { data: stand }
    })
    await tippe('Profimittel')
    fireEvent.click(await screen.findByRole('button', { name: 'Sachkundenachweis erfassen' }))
    const d = await dialog()
    fireEvent.change(d.getByLabelText('Name im Nachweis'), { target: { value: 'Max Probe' } })
    fireEvent.change(d.getByLabelText('Nachweis-Nr.'), { target: { value: 'SYN-1' } })
    fireEvent.change(d.getByLabelText('Ausstellende Stelle'), { target: { value: 'LWK Probe' } })
    fireEvent.change(d.getByLabelText('Abholer'), { target: { value: 'beauftragter' } })
    fireEvent.click(d.getByRole('checkbox', { name: /Ausweis geprüft/ }))
    expect(d.getByRole('button', { name: 'Nachweis übernehmen' })).toBeDisabled()
    fireEvent.click(d.getByRole('checkbox', { name: 'Vollmacht geprüft' }))
    fireEvent.click(d.getByRole('button', { name: 'Nachweis übernehmen' }))
    await geschlossen()
    expect(post).toHaveBeenCalledWith(`${WEG}/b1/sachkunde-vorlage`, {
      inhaber_name: 'Max Probe', nachweis_nr: 'SYN-1', ausstellende_stelle: 'LWK Probe', ausweis_geprueft: true,
      abholer: 'beauftragter', vollmacht_geprueft: true })
    expect(screen.getByRole('button', { name: 'Bezahlen' })).toBeEnabled()
  })

  it('parkt mit Notiz und bricht nur mit Grund ab', async () => {
    oeffne()
    await tippe('Drahtzange')
    fireEvent.click(screen.getByRole('button', { name: 'Parken' }))
    const parken = await dialog()
    fireEvent.change(parken.getByLabelText('Notiz zum Wiederfinden'), { target: { value: 'Hof' } })
    fireEvent.click(parken.getByRole('button', { name: 'Parken' }))
    await geschlossen()
    expect(post).toHaveBeenCalledWith(`${WEG}/b1/parken`, { notiz: 'Hof' })
    expect(screen.getByRole('heading', { name: 'Neuer Bon' })).toBeInTheDocument()

    await tippe('Drahtzange')
    fireEvent.click(screen.getByRole('button', { name: 'Abbrechen' }))
    const abbruch = await dialog()
    expect(abbruch.getByRole('button', { name: 'Bon abbrechen' })).toBeDisabled()
    fireEvent.click(abbruch.getByRole('button', { name: 'Falsch erfasst' }))
    fireEvent.click(abbruch.getByRole('button', { name: 'Bon abbrechen' }))
    await geschlossen()
    expect(post).toHaveBeenCalledWith(`${WEG}/b1/abbrechen`, { grund: 'Falsch erfasst' })
  })
})

describe('Bondrucker', () => {
  const geraet = (name: 'usb' | 'serial', wert: unknown): void => {
    Object.defineProperty(navigator, name, { configurable: true, value: wert })
  }
  afterEach(() => {
    Reflect.deleteProperty(navigator, 'usb')
    Reflect.deleteProperty(navigator, 'serial')
    vi.restoreAllMocks()
  })
  const usbDrucker = (richtung: string) => ({
    configuration: { interfaces: [{ interfaceNumber: 3, alternate: { endpoints: [{ direction: richtung, endpointNumber: 2 }] } }] },
    open: vi.fn(async () => undefined), selectConfiguration: vi.fn(async () => undefined), claimInterface: vi.fn(async () => undefined),
    transferOut: vi.fn(async () => undefined), close: vi.fn(async () => undefined),
  })

  it('druckt am USB-Drucker und fällt nach einem Gerätefehler auf den Browser zurück', async () => {
    stand = bon([{ artikelnummer: 'A1', menge: '1', rabatt_prozent: '5', charge: null }], { kunde: 'Hof Probe', tse: TSE })
    const usb = usbDrucker('out')
    geraet('usb', { requestDevice: async () => usb })
    const drucker = new BonDrucker()
    expect(await drucker.verbinden()).toBe(true)
    expect(usb.claimInterface).toHaveBeenCalledWith(3)
    await drucker.drucken(beleg())
    expect(usb.transferOut).toHaveBeenCalledWith(2, expect.any(Uint8Array))
    usb.transferOut.mockRejectedValueOnce(new Error('Kabel ab'))
    await expect(drucker.drucken(beleg())).rejects.toThrow('Kabel ab')
    expect(drucker.verbunden).toBe(false)
  })

  it('weist ein Gerät ohne Druckausgang ab und gibt es wieder frei', async () => {
    const usb = usbDrucker('in')
    geraet('usb', { requestDevice: async () => usb })
    await expect(new BonDrucker().verbinden()).rejects.toThrow('kein Bondrucker')
    expect(usb.close).toHaveBeenCalled()
  })

  it('nimmt nach abgebrochener USB-Wahl den seriellen Drucker', async () => {
    geraet('usb', { requestDevice: async () => { throw new DOMException('nichts gewählt', 'NotFoundError') } })
    const write = vi.fn(async () => undefined)
    geraet('serial', { requestPort: async () => ({ open: async () => undefined, writable: { getWriter: () => ({ write }) } }) })
    const drucker = new BonDrucker()
    expect(await drucker.verbinden()).toBe(true)
    stand = bon([{ artikelnummer: 'A1', menge: '1', rabatt_prozent: null, charge: null }], { tse: TSE })
    await drucker.drucken(beleg())
    expect(write).toHaveBeenCalledWith(expect.any(Uint8Array))
    geraet('serial', { requestPort: async () => ({ open: async () => undefined, writable: null }) })
    await expect(new BonDrucker().verbinden()).rejects.toThrow('nimmt keine Daten an')
    geraet('serial', { requestPort: async () => { throw new DOMException('nichts gewählt', 'NotFoundError') } })
    expect(await new BonDrucker().verbinden()).toBe(false)
  })

  it('druckt ohne Bondrucker in einem eigenen Rahmen, der danach verschwindet', async () => {
    stand = bon([{ artikelnummer: 'A1', menge: '1', rabatt_prozent: null, charge: null }], { tse: TSE })
    const print = vi.fn()
    let nachDruck: (() => void) | undefined
    vi.spyOn(HTMLIFrameElement.prototype, 'contentWindow', 'get').mockReturnValue({
      print, focus: vi.fn(), addEventListener: (_art: string, f: () => void) => { nachDruck = f } } as unknown as Window)
    const einhaengen = document.body.appendChild.bind(document.body)
    vi.spyOn(document.body, 'appendChild').mockImplementation((knoten) => {
      const eingehaengt = einhaengen(knoten)
      if (eingehaengt instanceof HTMLIFrameElement) eingehaengt.onload?.(new Event('load'))
      return eingehaengt
    })
    await new BonDrucker().drucken(beleg())
    expect(print).toHaveBeenCalledTimes(1)
    expect(document.querySelector('iframe[title="Bon POS-1"]')).not.toBeNull()
    nachDruck?.()
    expect(document.querySelector('iframe[title="Bon POS-1"]')).toBeNull()
  })

  it('meldet an der Kasse, ob verbunden und gedruckt wurde', async () => {
    oeffne()
    await tippe('Drahtzange')
    fireEvent.click(screen.getByRole('button', { name: 'Bezahlen' }))
    const d = await dialog()
    fireEvent.click(d.getByRole('button', { name: 'Karte' }))
    fireEvent.click(d.getByRole('checkbox'))
    fireEvent.click(d.getByRole('button', { name: /Bon abschließen/ }))
    const drucken = await screen.findByRole('button', { name: 'Bon drucken' })
    await waitFor(() => expect(drucken).toBeEnabled())

    const druck = vi.spyOn(bonDrucker, 'drucken').mockRejectedValueOnce(new Error('Papier leer')).mockResolvedValueOnce()
    fireEvent.click(drucken)
    await waitFor(() => expect(meldung.error).toHaveBeenCalledWith('Der Bon wurde nicht gedruckt: Papier leer'))
    fireEvent.click(await screen.findByRole('button', { name: 'Bon drucken' }))
    await waitFor(() => expect(druck).toHaveBeenCalledTimes(2))

    vi.spyOn(bonDrucker, 'verbinden').mockResolvedValueOnce(true).mockResolvedValueOnce(false).mockRejectedValueOnce(new Error('belegt'))
    const verbinden = screen.getByRole('button', { name: 'Bondrucker verbinden' })
    fireEvent.click(verbinden)
    await waitFor(() => expect(meldung.success).toHaveBeenCalledWith('Bondrucker verbunden.'))
    fireEvent.click(verbinden)
    await waitFor(() => expect(meldung.info).toHaveBeenCalled())
    fireEvent.click(verbinden)
    await waitFor(() => expect(meldung.error).toHaveBeenCalledWith('Bondrucker nicht verbunden: belegt'))
  })
})

describe('Rückgabe: Karte und Nachdruck', () => {
  const rest = {
    id: 'b1', nummer: 'POS-1', gesamt: '19.96', karte_offen: '9.98', storno_moeglich: true, hinderung: null, ruecknahmen: [],
    positionen: [{ position: 1, artikelnummer: 'A1', bezeichnung: 'Drahtzange', einheit: 'Stk', menge: '2', rest_menge: '2', gesamt_brutto: '19.96', rest_brutto: '19.96', charge: 'CH-1' }],
  }
  const zeile = { id: 'b1', nummer: 'POS-1', art: 'verkauf', status: 'completed', datum: '2026-12-21T10:02:00Z', gesamt: '19.96', kunde: 'Hof Probe', original_nummer: null }
  const mitBons = (bons: unknown[], stand_: unknown): void => {
    const lesen = get.getMockImplementation()
    get.mockImplementation(async (url: string) => {
      if (url === `${WEG}/bons`) return { data: bons }
      if (url === `${WEG}/b1/ruecknahme`) return { data: stand_ }
      return lesen?.(url)
    })
  }
  const waehle = async (): Promise<ReturnType<typeof within>> => {
    oeffne()
    fireEvent.click(screen.getByRole('button', { name: 'Rückgabe' }))
    const d = await dialog()
    fireEvent.click(await d.findByRole('button', { name: /POS-1/ }))
    return d
  }

  it('erstattet auf die Karte höchstens den Kartenteil und erst nach der Gutschrift', async () => {
    mitBons([zeile], rest)
    const d = await waehle()
    fireEvent.click(await d.findByRole('button', { name: 'Alles' }))
    fireEvent.click(d.getByRole('button', { name: 'Ware defekt' }))
    fireEvent.click(d.getByRole('button', { name: 'Auf die Karte' }))
    expect(d.getByText(/Auf die Karte gehen höchstens/)).toBeInTheDocument()
    fireEvent.click(d.getByRole('button', { name: 'Drahtzange: weniger' }))
    const erstatten = d.getByRole('button', { name: /€ erstatten$/ })
    expect(erstatten).toBeDisabled()
    fireEvent.click(d.getByRole('checkbox', { name: /Wieder verkäuflich/ }))
    fireEvent.click(d.getByRole('checkbox', { name: /Kartenterminal/ }))
    fireEvent.click(erstatten)
    await waitFor(() => expect(post).toHaveBeenCalledWith(`${WEG}/b1/ruecknahme`, expect.objectContaining({
      art: 'retoure', erstattung: 'karte', positionen: [{ position: 1, menge: '1', einlagern: false }] })))
  })

  it('druckt nach und nennt die Hinderung eines vollständig zurückgegebenen Bons', async () => {
    mitBons([zeile], { ...rest, hinderung: 'Der Bon ist vollständig zurückgegeben.', ruecknahmen: [
      { id: 'r1', nummer: 'PRT-1', art: 'retoure', status: 'draft', gesamt: '-19.96' }] })
    const d = await waehle()
    expect(await d.findByText('Der Bon ist vollständig zurückgegeben.')).toBeInTheDocument()
    expect(d.getByText(/PRT-1 \(nicht abgeschlossen\)/)).toBeInTheDocument()
    const druck = vi.spyOn(bonDrucker, 'drucken').mockResolvedValueOnce().mockRejectedValueOnce(new Error('Papier leer'))
    fireEvent.click(d.getByRole('button', { name: 'Nachdrucken' }))
    await waitFor(() => expect(druck).toHaveBeenCalledWith(expect.anything(), { nachdruck: true }))
    fireEvent.click(await d.findByRole('button', { name: 'Nachdrucken' }))
    await waitFor(() => expect(meldung.error).toHaveBeenCalledWith('Der Bon wurde nicht gedruckt: Papier leer'))
    druck.mockRestore()
    fireEvent.click(d.getByRole('button', { name: 'Anderer Bon' }))
    expect(d.getByRole('searchbox', { name: 'Bon suchen' })).toBeInTheDocument()
  })

  it('meldet eine leere und eine gescheiterte Bonsuche', async () => {
    mitBons([], rest)
    oeffne()
    fireEvent.click(screen.getByRole('button', { name: 'Rückgabe' }))
    const d = await dialog()
    expect(await d.findByText('Kein Bon gefunden.')).toBeInTheDocument()
    get.mockRejectedValue(new Error('Netz weg'))
    fireEvent.change(d.getByRole('searchbox', { name: 'Bon suchen' }), { target: { value: 'POS-9' } })
    expect(await d.findByText(/Bons nicht geladen/)).toBeInTheDocument()
  })
})

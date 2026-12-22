import { act, fireEvent, render, renderHook, screen, waitFor } from '@testing-library/react'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { BezahlDialog } from '@/components/mask-builder/specialized/pos/dialoge'
import { PosWorkbench } from '@/components/mask-builder/specialized/pos/pos-workbench'
import type { RenderPlan } from '@/components/mask-builder/render-plan/types'
import { anzeigeFuer, Kundenanzeige, kundenanzeigeOeffnen, useKundenanzeigeSender } from '@/components/mask-builder/specialized/pos/kundenanzeige'
import type { Bon, BonBeleg } from '@/components/mask-builder/specialized/pos/pos-api'
import { schubladeAuf } from '@/components/mask-builder/specialized/pos/schublade'
import type { Kasse } from '@/components/mask-builder/specialized/pos/use-kasse'
import { BonDrucker, bonDrucker, bonZeilen } from '@/lib/services/bon-druck'

const { meldung } = vi.hoisted(() => ({ meldung: { error: vi.fn(), warning: vi.fn(), success: vi.fn(), info: vi.fn() } }))
vi.mock('sonner', () => ({ toast: meldung }))
vi.mock('@/components/mask-builder/specialized/pos/notbon-warteschlange', () => ({ kassenMandant: () => 'SYN-MANDANT' }))

/** Kanal des Browsers als Nachbildung: Alle offenen Kanäle eines Namens hören einander, nur nicht sich selbst. */
class Kanal {
  static offen: Kanal[] = []
  onmessage: ((_e: MessageEvent) => void) | null = null
  constructor(public name: string) { Kanal.offen.push(this) }
  postMessage(daten: unknown): void {
    for (const k of Kanal.offen) if (k !== this && k.name === this.name) k.onmessage?.({ data: daten } as MessageEvent)
  }
  close(): void { Kanal.offen = Kanal.offen.filter((k) => k !== this) }
}

const bon = (mehr: Partial<Bon> = {}): Bon => ({
  id: 'b1', nummer: 'POS-7', art: 'verkauf', status: 'draft', gesamt: '20.67', rueckgeld: null, gegeben: null,
  positionen: [
    { position: 1, artikelnummer: 'SYN-ZANGE', bezeichnung: 'Zange', menge: '1', einheit: 'St', gesamt_brutto: '9.98' },
    { position: 2, artikelnummer: 'SYN-FUTTER', bezeichnung: null, menge: '1', einheit: null, gesamt_brutto: '10.69' },
  ],
  zahlungen: [], ...mehr,
}) as unknown as Bon

beforeEach(() => {
  vi.clearAllMocks()
  Kanal.offen = []
  vi.stubGlobal('BroadcastChannel', Kanal)
})
afterEach(() => { vi.unstubAllGlobals() })

describe('Kundenanzeige', () => {
  it('zeigt dem Kunden nur den laufenden Verkauf', () => {
    expect(anzeigeFuer(null)).toEqual({ art: 'leer' })
    expect(anzeigeFuer(bon({ art: 'retoure' }))).toEqual({ art: 'leer' })
    expect(anzeigeFuer(bon({ status: 'cancelled' }))).toEqual({ art: 'leer' })
    expect(anzeigeFuer(bon({ status: 'completed', rueckgeld: '4.33' }))).toEqual({ art: 'bezahlt', gesamt: '20.67', rueckgeld: '4.33' })
    const laufend = anzeigeFuer(bon())
    expect(laufend).toMatchObject({ art: 'bon', nummer: 'POS-7', gesamt: '20.67' })
    expect(laufend.art === 'bon' && laufend.positionen.map((p) => p.text)).toEqual(['Zange', 'SYN-FUTTER'])
  })

  it('folgt der Kasse: Positionen und Summe, nach dem Bezahlen Rückgeld', async () => {
    const kasse = renderHook(({ b }) => useKundenanzeigeSender(b), { initialProps: { b: bon() as Bon | null } })
    render(<Kundenanzeige />)
    // Die gerade geöffnete Anzeige fragt nach und bekommt den Stand, der schon vor ihr da war.
    expect(await screen.findByText('Zange', { exact: false })).toBeInTheDocument()
    expect(screen.getByText('Summe').nextSibling).toHaveTextContent('20,67')
    act(() => kasse.rerender({ b: bon({ status: 'completed', rueckgeld: '4.33' }) }))
    expect(await screen.findByText('Vielen Dank!')).toBeInTheDocument()
    expect(screen.getByText(/Rückgeld/)).toHaveTextContent('4,33')
    act(() => kasse.rerender({ b: null }))
    expect(await screen.findByText('Guten Tag')).toBeInTheDocument()
    expect(Kanal.offen.every((k) => k.name === 'valeo-kundenanzeige:SYN-MANDANT')).toBe(true)
    kasse.unmount()
    expect(Kanal.offen).toHaveLength(1)
  })

  it('kürzt lange Bons auf die letzten Positionen, ohne Bargeld kein Rückgeld', async () => {
    const viele = Array.from({ length: 11 }, (_, i) => (
      { position: i + 1, artikelnummer: `SYN-${i}`, bezeichnung: `Artikel ${i}`, menge: '1', einheit: 'St', gesamt_brutto: '1' }))
    const kasse = renderHook(({ b }) => useKundenanzeigeSender(b), { initialProps: { b: bon({ positionen: viele } as Partial<Bon>) } })
    render(<Kundenanzeige />)
    expect(await screen.findByText('… und 3 weitere')).toBeInTheDocument()
    expect(screen.queryByText(/Artikel 2$/)).not.toBeInTheDocument()
    expect(screen.getByText(/Artikel 10/)).toBeInTheDocument()
    act(() => kasse.rerender({ b: bon({ status: 'completed', rueckgeld: null }) }))
    expect(await screen.findByText('Vielen Dank!')).toBeInTheDocument()
    expect(screen.queryByText(/Rückgeld/)).not.toBeInTheDocument()
  })

  it('hängt an der ScreenDefinition pos/customer-display, nicht an der Kasse', async () => {
    const plan = { screenId: 'pos/customer-display', specialized: { type: 'pos_workbench', id: 'pos/customer-display' } } as unknown as RenderPlan
    render(<PosWorkbench contract={{ type: 'pos_workbench', id: 'pos/customer-display' }} plan={plan} />)
    expect(await screen.findByText('Guten Tag')).toBeInTheDocument()
    expect(screen.getByRole('region', { name: 'Kundenanzeige' })).toBeInTheDocument()
  })

  it('sagt es, wenn der Browser keinen Kanal kennt, und öffnet sich als eigenes Fenster', () => {
    vi.stubGlobal('BroadcastChannel', undefined)
    render(<Kundenanzeige />)
    expect(screen.getByRole('alert')).toHaveTextContent('nicht mit der Kasse verbinden')
    renderHook(() => useKundenanzeigeSender(bon())) // ohne Kanal schickt die Kasse nichts und bricht nicht ab
    const oeffne = vi.spyOn(window, 'open').mockReturnValue(null)
    kundenanzeigeOeffnen()
    expect(oeffne).toHaveBeenCalledWith('/pos/customer-display', 'valeo-kundenanzeige', expect.stringContaining('popup'))
  })
})

describe('Kassenschublade', () => {
  it('öffnet mit dem ESC/POS-Impuls am verbundenen Bondrucker', async () => {
    const drucker = new BonDrucker()
    expect(await drucker.schubladeOeffnen()).toBe(false)
    const sende = vi.fn().mockResolvedValue(undefined)
    ;(drucker as unknown as { sende: typeof sende }).sende = sende
    expect(await drucker.schubladeOeffnen()).toBe(true)
    expect(Array.from(sende.mock.calls[0][0] as Uint8Array)).toEqual([0x1b, 0x70, 0, 25, 125])
    sende.mockRejectedValueOnce(new Error('USB weg'))
    await expect(drucker.schubladeOeffnen()).rejects.toThrow('USB weg')
    expect(drucker.verbunden).toBe(false)
  })

  it('meldet ehrlich, wenn sie nicht von selbst aufgeht', async () => {
    const auf = vi.spyOn(bonDrucker, 'schubladeOeffnen')
    auf.mockResolvedValueOnce(true)
    await schubladeAuf()
    expect(meldung.info).not.toHaveBeenCalled()
    auf.mockResolvedValueOnce(false)
    await schubladeAuf()
    expect(meldung.info).toHaveBeenCalledWith(expect.stringContaining('mit dem Schlüssel'))
    auf.mockRejectedValueOnce(new Error('Drucker antwortet nicht'))
    await schubladeAuf()
    expect(meldung.error).toHaveBeenCalledWith(expect.stringContaining('Drucker antwortet nicht'))
  })
})

describe('Kartenterminal', () => {
  const kasse = (gesamt: string): Kasse & { bezahlen: ReturnType<typeof vi.fn> } =>
    ({ bon: { gesamt, nummer: 'POS-1' }, laeuft: false, bezahlen: vi.fn().mockResolvedValue(true) }) as unknown as
      Kasse & { bezahlen: ReturnType<typeof vi.fn> }

  it('nimmt die Belegnummer des Terminals mit, wenn sie eingetragen ist', async () => {
    const k = kasse('20.67')
    render(<BezahlDialog kasse={k} zu={vi.fn()} />)
    fireEvent.click(screen.getByRole('button', { name: 'Karte' }))
    expect(screen.getByText(/Betrag am Kartenterminal eingeben/)).toHaveTextContent('20,67')
    fireEvent.click(screen.getByRole('checkbox'))
    fireEvent.change(screen.getByLabelText(/Belegnummer des Terminals/), { target: { value: ' 004711 ' } })
    fireEvent.click(screen.getByRole('button', { name: /Bon abschließen/ }))
    await waitFor(() => expect(k.bezahlen).toHaveBeenCalledWith([{ art: 'karte', betrag: '20.67', terminal_beleg: '004711' }], null))
  })

  it('ohne Belegnummer bleibt die Zahlung wie bisher', async () => {
    const k = kasse('20.67')
    render(<BezahlDialog kasse={k} zu={vi.fn()} />)
    fireEvent.click(screen.getByRole('button', { name: 'Karte' }))
    fireEvent.click(screen.getByRole('checkbox'))
    fireEvent.click(screen.getByRole('button', { name: /Bon abschließen/ }))
    await waitFor(() => expect(k.bezahlen).toHaveBeenCalledWith([{ art: 'karte', betrag: '20.67' }], null))
  })

  it('der Bon nennt die Belegnummer unter der Kartenzahlung', () => {
    const beleg = {
      verkaeufer: { name: 'Synthetik Landhandel', strasse: null, plz: null, ort: null, ust_id: null, steuernummer: null },
      art: 'verkauf', nummer: 'POS-1', kunde: null, original_nummer: null, grund: null, positionen: [], gesamt: '20.67',
      zahlungen: [{ art: 'karte', betrag: '20.67', terminal_beleg: '004711' }], gegeben: null, rueckgeld: null, steuern: [], tse: null,
    } as unknown as BonBeleg
    const zeilen = bonZeilen(beleg).map((z) => z.links)
    expect(zeilen).toContain('  Terminal-Beleg 004711')
  })
})

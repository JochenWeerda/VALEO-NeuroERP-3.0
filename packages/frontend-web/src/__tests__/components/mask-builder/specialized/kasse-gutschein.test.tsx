import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { fireEvent, render, screen, waitFor } from '@testing-library/react'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import { BezahlDialog } from '@/components/mask-builder/specialized/pos/dialoge'
import { GutscheinVerkaufDialog } from '@/components/mask-builder/specialized/pos/gutschein'
import type { BonBeleg, Gutschein, GutscheinDruck, Tagesabschluss } from '@/components/mask-builder/specialized/pos/pos-api'
import type { Kasse } from '@/components/mask-builder/specialized/pos/use-kasse'
import { bonDrucker, bonZeilen, gutscheinZeilen, zBonZeilen } from '@/lib/services/bon-druck'

const { get, post, meldung } = vi.hoisted(() => ({
  get: vi.fn(), post: vi.fn(), meldung: { error: vi.fn(), warning: vi.fn(), success: vi.fn(), info: vi.fn() },
}))
vi.mock('@/lib/api-client', () => ({ apiClient: { get, post, put: vi.fn() } }))
vi.mock('sonner', () => ({ toast: meldung }))

const gutschein = (mehr: Partial<Gutschein> = {}): Gutschein => ({
  id: 'g1', code: 'AB2C-D3EF-4GH5', wert: '20', restwert: '20', gueltig_bis: '2029-12-31', kasse: 'K1',
  ausgegeben_am: '2026-12-22T09:00:00Z', ausgegeben_von: 'anna', signiert: true, einloesbar: true, status: 'offen',
  hinweis: null, ...mehr,
})
const verkaeufer = { name: 'Synthetik Landhandel', strasse: 'Teststr. 1', plz: '00000', ort: 'Prüfdorf', ust_id: null, steuernummer: '000/000/00000' }
const tse = {
  zustand: 'FINISHED', transaktion: 'g1', transaktionsnummer: '17', kasse: 'K1', seriennummer: 'SYN-TSE', signatur: 'abc',
  signaturzaehler: 4, qr_code: null, beginn: '2026-12-22T09:00:00Z', ende: '2026-12-22T09:00:01Z', simuliert: false,
}
const druck = (mehr: Partial<GutscheinDruck> = {}): GutscheinDruck => ({
  ...gutschein(), tse, zahlungen: [{ art: 'bar', betrag: '20' }], verkaeufer, ...mehr,
})
const http = (status: number, detail: string): Error =>
  Object.assign(new Error(`HTTP ${status}`), { response: { status, data: { detail } } })

const kasse = (gesamt: string): Kasse & { bezahlen: ReturnType<typeof vi.fn> } =>
  ({ bon: { gesamt, nummer: 'POS-1' }, laeuft: false, bezahlen: vi.fn().mockResolvedValue(true) }) as unknown as
    Kasse & { bezahlen: ReturnType<typeof vi.fn> }

const mitQuery = (inhalt: JSX.Element): JSX.Element =>
  <QueryClientProvider client={new QueryClient({ defaultOptions: { queries: { retry: false } } })}>{inhalt}</QueryClientProvider>

beforeEach(() => {
  vi.clearAllMocks()
  vi.spyOn(bonDrucker, 'druckeGutschein').mockResolvedValue()
})

describe('Gutschein beim Bezahlen', () => {
  it('rechnet den Restwert an und lässt den Rest bar zahlen', async () => {
    get.mockResolvedValue({ data: gutschein({ restwert: '5' }) })
    const k = kasse('9.98')
    render(<BezahlDialog kasse={k} zu={vi.fn()} />)
    fireEvent.change(screen.getByLabelText('Gutschein (Code)'), { target: { value: 'ab2c d3ef 4gh5' } })
    fireEvent.click(screen.getByRole('button', { name: 'Anrechnen' }))
    expect(await screen.findByText(/noch 5,00/)).toBeInTheDocument()
    expect(get).toHaveBeenCalledWith('/api/v1/pos/gutscheine/ab2c%20d3ef%204gh5')
    expect(screen.getByText('Noch zu zahlen').nextSibling).toHaveTextContent('4,98')
    fireEvent.click(screen.getByRole('button', { name: /Bon abschließen/ }))
    await waitFor(() => expect(k.bezahlen).toHaveBeenCalledWith(
      [{ art: 'gutschein', betrag: '5.00', code: 'AB2C-D3EF-4GH5' }, { art: 'bar', betrag: '4.98' }], null))
  })

  it('deckt der Gutschein den Bon, braucht es keine weitere Zahlart', async () => {
    get.mockResolvedValue({ data: gutschein({ restwert: '50' }) })
    const k = kasse('9.98')
    render(<BezahlDialog kasse={k} zu={vi.fn()} />)
    fireEvent.change(screen.getByLabelText('Gutschein (Code)'), { target: { value: 'AB2C-D3EF-4GH5' } })
    fireEvent.keyDown(screen.getByLabelText('Gutschein (Code)'), { key: 'Enter' })
    await screen.findByText(/noch 50,00/)
    expect(screen.queryByRole('group', { name: 'Zahlart' })).not.toBeInTheDocument()
    fireEvent.click(screen.getByRole('button', { name: /Bon abschließen/ }))
    await waitFor(() => expect(k.bezahlen).toHaveBeenCalledWith([{ art: 'gutschein', betrag: '9.98', code: 'AB2C-D3EF-4GH5' }], null))
  })

  it('nennt, warum ein Gutschein nicht geht, und lässt ihn wieder entfernen', async () => {
    get.mockResolvedValueOnce({ data: gutschein({ einloesbar: false, hinweis: 'vollständig eingelöst.' }) })
      .mockRejectedValueOnce(http(404, 'Gutschein nicht gefunden'))
      .mockResolvedValueOnce({ data: gutschein() })
    render(<BezahlDialog kasse={kasse('9.98')} zu={vi.fn()} />)
    const feld = screen.getByLabelText('Gutschein (Code)')
    fireEvent.change(feld, { target: { value: 'AB2C-D3EF-4GH5' } })
    fireEvent.click(screen.getByRole('button', { name: 'Anrechnen' }))
    expect(await screen.findByRole('alert')).toHaveTextContent('Gutschein AB2C-D3EF-4GH5: vollständig eingelöst.')
    fireEvent.click(screen.getByRole('button', { name: 'Anrechnen' }))
    expect(await screen.findByRole('alert')).toHaveTextContent('Gutschein nicht gefunden')
    fireEvent.change(feld, { target: { value: 'AB2C-D3EF-4GH' } })
    expect(screen.queryByRole('alert')).not.toBeInTheDocument()
    fireEvent.click(screen.getByRole('button', { name: 'Anrechnen' }))
    await screen.findByText(/noch 20,00/)
    fireEvent.click(screen.getByRole('button', { name: 'Entfernen' }))
    expect(screen.getByLabelText('Gutschein (Code)')).toBeInTheDocument()
    expect(screen.getByRole('group', { name: 'Zahlart' })).toBeInTheDocument()
  })
})

describe('Gutschein verkaufen', () => {
  it('verkauft mit gleichbleibender Kennung, druckt und druckt nach', async () => {
    post.mockRejectedValueOnce(http(503, 'TSE: nicht erreichbar')).mockResolvedValueOnce({ data: druck({ wert: '25' }) })
    const zu = vi.fn()
    render(mitQuery(<GutscheinVerkaufDialog zu={zu} />))
    expect(screen.getByRole('button', { name: /verkaufen/ })).toBeDisabled()
    fireEvent.click(screen.getByRole('button', { name: /^25,00\s€$/ }))
    fireEvent.click(screen.getByRole('button', { name: /Gutschein über 25,00\s€ verkaufen/ }))
    await waitFor(() => expect(meldung.error).toHaveBeenCalledWith('TSE: nicht erreichbar'))
    fireEvent.click(screen.getByRole('button', { name: /Gutschein über 25,00\s€ verkaufen/ }))
    expect(await screen.findByText('AB2C-D3EF-4GH5')).toBeInTheDocument()
    const [erst, zweit] = post.mock.calls.map(([, body]) => body as { vorgang: string; wert: string; zahlart: string })
    expect(erst).toEqual({ wert: '25.00', zahlart: 'bar', vorgang: expect.any(String) })
    expect(zweit.vorgang).toBe(erst.vorgang) // derselbe Verkauf, kein zweiter Gutschein
    expect(meldung.success).toHaveBeenCalledWith(expect.stringContaining('AB2C-D3EF-4GH5'))
    expect(bonDrucker.druckeGutschein).toHaveBeenCalledWith(expect.objectContaining({ code: 'AB2C-D3EF-4GH5' }), { nachdruck: false })
    fireEvent.click(screen.getByRole('button', { name: /Nachdrucken/ }))
    await waitFor(() => expect(bonDrucker.druckeGutschein).toHaveBeenLastCalledWith(expect.anything(), { nachdruck: true }))
    fireEvent.click(screen.getByRole('button', { name: 'Fertig' }))
    expect(zu).toHaveBeenCalled()
  })

  it('mit Karte erst nach Bestätigung des Terminals; Druckfehler wird gemeldet', async () => {
    post.mockResolvedValue({ data: druck({ tse: { ...tse, ausfall: true } }) })
    vi.mocked(bonDrucker.druckeGutschein).mockRejectedValueOnce(new Error('Papier leer'))
    render(mitQuery(<GutscheinVerkaufDialog zu={vi.fn()} />))
    fireEvent.change(screen.getByLabelText('Wert in Euro'), { target: { value: '20000' } })
    expect(screen.getByRole('alert')).toHaveTextContent('höchstens 10.000 €')
    fireEvent.change(screen.getByLabelText('Wert in Euro'), { target: { value: '20' } })
    fireEvent.click(screen.getByRole('button', { name: 'Karte' }))
    const knopf = screen.getByRole('button', { name: /Gutschein über 20,00\s€ verkaufen/ })
    expect(knopf).toBeDisabled()
    fireEvent.click(screen.getByRole('checkbox'))
    fireEvent.click(knopf)
    expect(await screen.findByText(/TSE ausgefallen/)).toBeInTheDocument()
    expect(post).toHaveBeenCalledWith('/api/v1/pos/gutscheine', expect.objectContaining({ zahlart: 'karte', wert: '20.00' }))
    expect(meldung.error).toHaveBeenCalledWith('Der Gutschein wurde nicht gedruckt: Papier leer')
  })
})

describe('Druck', () => {
  it('Gutschein trägt Code, Wert, Frist und TSE-Angaben', () => {
    const zeilen = gutscheinZeilen(druck(), { nachdruck: true }).map((z) => `${z.links}${z.rechts ? ` ${z.rechts}` : ''}`)
    expect(zeilen).toEqual(expect.arrayContaining([
      '*** NACHDRUCK ***', 'GUTSCHEIN', 'AB2C-D3EF-4GH5', 'Gültig bis 31.12.2029', 'Bar 20,00',
      'Seriennummer TSE: SYN-TSE', 'Signaturzähler: 4']))
    expect(zeilen.some((z) => z.startsWith('Wert EUR'))).toBe(true)
  })

  it('Bon nennt den Gutschein mit Code, Z-Bon die Gutscheinsummen', () => {
    const bon = {
      verkaeufer, art: 'verkauf', nummer: 'POS-1', kunde: null, original_nummer: null, grund: null, positionen: [], gesamt: '9.98',
      zahlungen: [{ art: 'gutschein', code: 'AB2C-D3EF-4GH5', betrag: '5' }, { art: 'bar', betrag: '4.98' }],
      gegeben: null, rueckgeld: null, steuern: [], tse: { ...tse, ausfall: true },
    } as unknown as BonBeleg
    const zeilen = bonZeilen(bon).map((z) => `${z.links}${z.rechts ? ` ${z.rechts}` : ''}`)
    expect(zeilen).toEqual(expect.arrayContaining(['Gutschein AB2C-D3EF-4GH5 5,00', 'Bar 4,98', 'TSE AUSGEFALLEN - Beleg ohne Signatur']))
    expect(zeilen).not.toContain('Signaturzähler: 4')
    const z = { verkaeufer, datum: '2026-12-22', steuern: {}, gutscheine_ausgegeben: '50', gutscheine_eingeloest: '20' } as unknown as Tagesabschluss
    const zbon = zBonZeilen(z).map((zeile) => `${zeile.links} ${zeile.rechts ?? ''}`)
    expect(zbon).toEqual(expect.arrayContaining(['davon Gutscheine verkauft 50,00', 'mit Gutschein bezahlt 20,00']))
    expect(zBonZeilen({ ...z, gutscheine_ausgegeben: '0', gutscheine_eingeloest: '0' }).some((zeile) => zeile.links.includes('Gutschein'))).toBe(false)
  })
})

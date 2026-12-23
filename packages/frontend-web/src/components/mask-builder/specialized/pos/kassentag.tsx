import { useRef, useState, type FormEvent } from 'react'
import { useQuery, useQueryClient } from '@tanstack/react-query'
import { Printer } from 'lucide-react'
import { toast } from 'sonner'
import { Button } from '@/components/ui/button'
import { Callout } from '@/components/ui/callout'
import { Dialog, DialogContent, DialogDescription, DialogHeader, DialogTitle } from '@/components/ui/dialog'
import { Input } from '@/components/ui/input'
import { errorMessage } from '@/lib/record-utils'
import { bonDrucker } from '@/lib/services/bon-druck'
import { Feld } from './dialoge'
import { ausCent, cent, eingabe, euro, posApi, type Kassenbewegung, type KassentagStand, type Tagesabschluss } from './pos-api'
import { schubladeAuf } from './schublade'

const tagText = (datum: string): string => new Date(`${datum}T12:00:00`).toLocaleDateString('de-DE')
const STUECKELUNG = ['200', '100', '50', '20', '10', '5', '2', '1', '0.50', '0.20', '0.10', '0.05', '0.02', '0.01']
const BEWEGUNG: Record<Kassenbewegung['art'], string> = { anfangsbestand: 'Anfangsbestand', einlage: 'Einlage', entnahme: 'Entnahme' }
const WEGE = [
  { art: 'einlage', zweck: 'bank', titel: 'Einlage', grund: 'Wechselgeld geholt' },
  { art: 'entnahme', zweck: 'bank', titel: 'Zur Bank', grund: 'Bankeinzahlung' },
  { art: 'entnahme', zweck: 'privat', titel: 'Privatentnahme', grund: '' },
] as const

export function useKassentag() {
  const queryClient = useQueryClient()
  const stand = useQuery({ queryKey: ['pos', 'kassentag'], queryFn: posApi.kassentag, staleTime: 15_000 })
  const [laeuft, setLaeuft] = useState(false)
  const sperre = useRef(false)

  /** Ein Vorgang nach dem anderen; bei Ablehnung bleibt die Eingabe stehen und der Stand wird neu gelesen. */
  const ausfuehren = async <T,>(arbeit: () => Promise<T>): Promise<T | null> => {
    if (sperre.current) return null
    sperre.current = true
    setLaeuft(true)
    try {
      return await arbeit()
    } catch (fehler) {
      toast.error(errorMessage(fehler, 'Die Kasse antwortet nicht.'))
      return null
    } finally {
      await queryClient.invalidateQueries({ queryKey: ['pos', 'kassentag'] })
      sperre.current = false
      setLaeuft(false)
    }
  }
  // Ohne geladenen Stand entscheidet der Server beim ersten Artikel.
  const gesperrt = stand.data !== undefined && (stand.data.tag === null || stand.data.hinderung !== null)
  return { stand, laeuft, ausfuehren, gesperrt }
}
export type Kassentag = ReturnType<typeof useKassentag>

async function druckeZBon(laden: () => Promise<Tagesabschluss>): Promise<void> {
  try {
    await bonDrucker.druckeZBon(await laden())
  } catch (fehler) {
    toast.error(`Der Z-Bon wurde nicht gedruckt: ${errorMessage(fehler)}`)
  }
}

function Oeffnen({ stand, kassentag, darf }: { stand: KassentagStand; kassentag: Kassentag; darf: boolean }): JSX.Element {
  const [bestand, setBestand] = useState('')
  const erster = stand.vortag_bestand === null
  const wert = eingabe(bestand, 2)
  const gueltig = !erster || wert !== null
  const oeffnen = (ereignis: FormEvent): void => {
    ereignis.preventDefault()
    if (gueltig && darf) void kassentag.ausfuehren(() => posApi.kasseOeffnen(erster ? wert : null))
  }
  return (
    <form onSubmit={oeffnen} className="flex flex-wrap items-end gap-4">
      {erster ? (
        <Feld id="kasse-bestand" titel="Bargeld in der Kasse (Anfangsbestand)">
          <Input id="kasse-bestand" inputMode="decimal" autoFocus placeholder="0,00" value={bestand} onChange={(e) => setBestand(e.target.value)} />
        </Feld>
      ) : <p>Anfangsbestand laut letzter Zählung: <strong className="tabular-nums">{euro(stand.vortag_bestand)}</strong></p>}
      <Button type="submit" size="touch-xl" disabled={!gueltig || !darf || kassentag.laeuft}>Kasse öffnen</Button>
    </form>
  )
}

/** Steht über der Kasse, solange nicht verkauft werden kann, und nennt den nächsten Schritt. */
export function KassentagHinweis({ kassentag, darf, abschliessen }: { kassentag: Kassentag; darf: boolean; abschliessen: () => void }): JSX.Element | null {
  const { data: stand, isError, error } = kassentag.stand
  if (isError) return <Callout variant="destructive">Kassentag nicht geladen: {errorMessage(error)}</Callout>
  if (!stand || !kassentag.gesperrt) return null
  if (stand.tag) {
    return (
      <Callout variant="warning">{stand.hinderung}{' '}
        <Button type="button" size="sm" className="ml-2" onClick={abschliessen}>Zum Tagesabschluss</Button></Callout>
    )
  }
  return (
    <section aria-label="Kasse öffnen" className="space-y-3 rounded-md border bg-card p-4">
      <h2 className="text-lg font-semibold">Die Kasse ist geschlossen</h2>
      {stand.heute_abgeschlossen ? (
        <div className="flex flex-wrap items-center gap-4">
          <p>Der heutige Kassentag ist abgeschlossen. Morgen kann wieder geöffnet werden.</p>
          <Button type="button" variant="outline" size="touch" onClick={() => void druckeZBon(async () => {
            const [letzter] = await posApi.abschluesse(1)
            return posApi.abschluss(letzter.id)
          })}><Printer className="mr-2 h-5 w-5" aria-hidden />Z-Bon drucken</Button>
        </div>
      ) : <Oeffnen stand={stand} kassentag={kassentag} darf={darf} />}
    </section>
  )
}

function Bewegungen({ kassentag, bewegungen, darf }: { kassentag: Kassentag; bewegungen: Kassenbewegung[]; darf: boolean }): JSX.Element {
  const [weg, setWeg] = useState<(typeof WEGE)[number] | null>(null)
  const [betrag, setBetrag] = useState('')
  const [grund, setGrund] = useState('')
  // Dieselbe Kennung bis zum Erfolg: Ein zweiter Versuch nach einem Ausfall bucht nicht doppelt.
  const vorgang = useRef('')
  const wert = eingabe(betrag, 2)
  const gueltig = wert !== null && Number(wert) > 0 && grund.trim().length >= 3 && darf
  const waehle = (neu: (typeof WEGE)[number]): void => {
    vorgang.current = crypto.randomUUID()
    setWeg(neu)
    setGrund(neu.grund)
  }
  const buchen = async (ereignis: FormEvent): Promise<void> => {
    ereignis.preventDefault()
    if (!weg || !gueltig || wert === null) return
    const stand = await kassentag.ausfuehren(() => posApi.kassenbewegung({
      art: weg.art, zweck: weg.zweck, betrag: wert, grund: grund.trim(), vorgang: vorgang.current }))
    if (!stand) return
    toast.success(`${weg.titel} gebucht.`)
    void schubladeAuf() // Einlage und Entnahme sind Bargeld: das Geld kommt in die Schublade oder aus ihr
    setWeg(null)
    setBetrag('')
  }
  const aendere = (setze: (_w: string) => void) => (e: { target: { value: string } }): void => {
    vorgang.current = crypto.randomUUID()
    setze(e.target.value)
  }
  return (
    <section aria-label="Einlagen und Entnahmen" className="space-y-3">
      <ul className="divide-y">
        {bewegungen.map((b) => (
          <li key={b.id} className="flex items-center justify-between gap-3 py-2">
            <span>{BEWEGUNG[b.art]}{b.zweck === 'privat' ? ' (privat)' : ''}
              {b.art === 'anfangsbestand' ? null : <span className="block text-sm text-muted-foreground">{b.grund}</span>}</span>
            {b.signiert ? null : (
              <Button type="button" variant="outline" size="sm" disabled={kassentag.laeuft || !darf}
                onClick={() => void kassentag.ausfuehren(() => posApi.bewegungSignieren(b.id))}>Signatur nachholen</Button>
            )}
            <span className="tabular-nums">{euro(b.art === 'entnahme' ? -Number(b.betrag) : b.betrag)}</span>
          </li>
        ))}
      </ul>
      <div className="flex flex-wrap gap-2">
        {WEGE.map((w) => (
          <Button key={w.titel} type="button" size="touch" variant={weg === w ? 'default' : 'outline'} aria-pressed={weg === w}
            disabled={!darf} onClick={() => waehle(w)}>{w.titel}</Button>
        ))}
      </div>
      {weg ? (
        <form className="space-y-3" onSubmit={(e) => void buchen(e)}>
          <Feld id="kasse-betrag" titel="Betrag">
            <Input id="kasse-betrag" inputMode="decimal" autoFocus value={betrag} onChange={aendere(setBetrag)} /></Feld>
          <Feld id="kasse-grund" titel="Grund">
            <Input id="kasse-grund" maxLength={300} value={grund} onChange={aendere(setGrund)} /></Feld>
          <Button type="submit" size="touch" className="w-full" disabled={!gueltig || kassentag.laeuft}>{weg.titel} buchen</Button>
        </form>
      ) : null}
    </section>
  )
}

function Abschluss({ kassentag, inArbeit, darf, fertig }: {
  kassentag: Kassentag; inArbeit: boolean; darf: boolean; fertig: (_z: Tagesabschluss) => void
}): JSX.Element {
  const [anzahl, setAnzahl] = useState<Record<string, string>>({})
  const [summe, setSumme] = useState('')
  const [karte, setKarte] = useState('')
  const [begruendung, setBegruendung] = useState('')
  const stuecke = Object.entries(anzahl).filter(([, n]) => n.trim() !== '')
  const stueckeGueltig = stuecke.every(([, n]) => /^\d{1,5}$/.test(n.trim()))
  const gezaehltCent = stuecke.reduce((s, [wert, n]) => s + cent(wert) * Number(n), 0)
  const bestand = stuecke.length > 0 ? ausCent(stueckeGueltig ? gezaehltCent : 0) : eingabe(summe, 2)
  const karteWert = karte.trim() === '' ? null : eingabe(karte, 2)
  const gueltig = darf && (inArbeit || (bestand !== null && stueckeGueltig && (karte.trim() === '' || karteWert !== null)))

  const abschliessen = async (ereignis: FormEvent): Promise<void> => {
    ereignis.preventDefault()
    if (!gueltig) return
    const z = await kassentag.ausfuehren(() => posApi.kassentagAbschliessen({
      gezaehlt: bestand ?? '0', karte_abgerechnet: karteWert, begruendung: begruendung.trim() || null,
      zaehlung: stuecke.length > 0 ? Object.fromEntries(stuecke.map(([wert, n]) => [wert, Number(n)])) : null }))
    if (z) fertig(z)
  }
  return (
    <form className="space-y-4" onSubmit={(e) => void abschliessen(e)}>
      {inArbeit ? <Callout variant="info">Die Zählung steht fest, der Abschluss wurde unterbrochen. Er wird jetzt fortgesetzt.</Callout> : (
        <>
          <fieldset className="grid grid-cols-2 gap-x-4 gap-y-2 sm:grid-cols-3">
            <legend className="mb-2 font-medium">Bargeld zählen (Anzahl)</legend>
            {STUECKELUNG.map((wert) => (
              <label key={wert} className="flex items-center justify-between gap-2 text-sm">
                <span className="tabular-nums">{euro(wert)}</span>
                <Input className="w-20 text-right" inputMode="numeric" aria-label={`Anzahl ${euro(wert)}`} value={anzahl[wert] ?? ''}
                  onChange={(e) => setAnzahl((alt) => ({ ...alt, [wert]: e.target.value }))} />
              </label>
            ))}
          </fieldset>
          {stuecke.length > 0 ? (
            <p className="flex justify-between text-lg font-semibold" aria-live="polite"><span>Gezählt</span>
              <span className="tabular-nums">{stueckeGueltig ? euro(bestand) : 'Anzahl prüfen'}</span></p>
          ) : (
            <Feld id="kasse-gezaehlt" titel="oder gezählte Summe">
              <Input id="kasse-gezaehlt" inputMode="decimal" value={summe} onChange={(e) => setSumme(e.target.value)} /></Feld>
          )}
          <Feld id="kasse-karte" titel="Kassenschnitt Kartenterminal (falls vorhanden)">
            <Input id="kasse-karte" inputMode="decimal" value={karte} onChange={(e) => setKarte(e.target.value)} /></Feld>
          <Feld id="kasse-differenz" titel="Begründung bei einer Differenz">
            <Input id="kasse-differenz" maxLength={500} value={begruendung} onChange={(e) => setBegruendung(e.target.value)} /></Feld>
        </>
      )}
      <p className="text-sm text-muted-foreground">Nach dem Abschluss ist der Kassentag unveränderlich und wird gebucht.</p>
      <Button type="submit" size="touch-xl" className="w-full" disabled={!gueltig || kassentag.laeuft}>
        {kassentag.laeuft ? 'Wird abgeschlossen…' : 'Kassentag abschließen'}</Button>
    </form>
  )
}

function Ergebnis({ z, zu }: { z: Tagesabschluss; zu: () => void }): JSX.Element {
  return (
    <div className="space-y-4">
      {z.simuliert ? <Callout variant="warning">Testbetrieb: Die TSE ist simuliert oder eine Sandbox-TSE. Dieser Tag wird nicht in die Finanzbuchhaltung gebucht.</Callout> : null}
      <dl className="grid grid-cols-[1fr_auto] gap-x-4 gap-y-1">
        {([['Umsatz', z.umsatz_brutto_eur], ['davon bar', z.umsatz_bar], ['davon Karte', z.umsatz_karte], ['Bestand laut Kasse', z.soll_bestand],
          ['Gezählt', z.gezaehlt], ['Differenz', z.differenz]] as const).map(([titel, wert]) => (
          <div key={titel} className="contents"><dt>{titel}</dt><dd className="text-right tabular-nums">{euro(wert)}</dd></div>
        ))}
      </dl>
      <div className="grid gap-2">
        <Button type="button" size="touch" onClick={() => void druckeZBon(async () => z)}>
          <Printer className="mr-2 h-5 w-5" aria-hidden />Z-Bon drucken</Button>
        <Button type="button" size="touch" variant="outline" onClick={zu}>Fertig</Button>
      </div>
    </div>
  )
}

export function KassentagDialog({ kassentag, darf, abschluss, notbons = 0, zu }: {
  kassentag: Kassentag; darf: boolean; abschluss: boolean; notbons?: number; zu: () => void
}): JSX.Element {
  const [zaehlen, setZaehlen] = useState(abschluss)
  const [ergebnis, setErgebnis] = useState<Tagesabschluss | null>(null)
  const tag = kassentag.stand.data?.tag ?? null
  const datum = ergebnis?.datum ?? tag?.datum
  return (
    <Dialog open onOpenChange={(offen) => { if (!offen) zu() }}>
      <DialogContent className="max-h-[90dvh] overflow-y-auto">
        <DialogHeader>
          <DialogTitle>{ergebnis ? 'Kassentag abgeschlossen' : zaehlen ? 'Tagesabschluss' : 'Kassentag'}{datum ? ` ${tagText(datum)}` : ''}</DialogTitle>
          <DialogDescription>
            {ergebnis ? `Z-Nr. ${ergebnis.z_nr ?? '–'} · ${ergebnis.z_bon_nr ?? ''}` : zaehlen
              ? 'Erst zählen, dann vergleicht die Kasse mit dem Sollbestand.' : 'Einlagen, Entnahmen und Tagesabschluss.'}</DialogDescription>
        </DialogHeader>
        {ergebnis ? <Ergebnis z={ergebnis} zu={zu} /> : null}
        {!ergebnis && !tag ? <p className="text-sm text-muted-foreground">Es ist kein Kassentag offen.</p> : null}
        {!ergebnis && tag && zaehlen && notbons > 0 ? (
          <Callout variant="warning">{`Erst ${notbons === 1 ? 'den Notbon' : `die ${notbons} Notbons`} aus dem Notbetrieb nachbuchen: `
            + `${notbons === 1 ? 'Er gehört' : 'Sie gehören'} in diesen Kassentag.`}</Callout>
        ) : null}
        {!ergebnis && tag && zaehlen && notbons === 0 ? (
          <Abschluss kassentag={kassentag} inArbeit={tag.status === 'IN_ABSCHLUSS'} darf={darf} fertig={setErgebnis} />
        ) : null}
        {!ergebnis && tag && !zaehlen ? (
          <div className="space-y-4">
            <Bewegungen kassentag={kassentag} bewegungen={tag.bewegungen} darf={darf && !kassentag.gesperrt} />
            <Button type="button" size="touch-xl" className="w-full" disabled={!darf} onClick={() => setZaehlen(true)}>Zum Tagesabschluss</Button>
          </div>
        ) : null}
      </DialogContent>
    </Dialog>
  )
}

/**
 * Kundenanzeige am zweiten Bildschirm (K6b). Die Kasse schickt ihren Stand ueber einen Kanal des Browsers
 * (BroadcastChannel, je Mandant); die Anzeige liest nichts vom Server und schreibt nichts. Sie oeffnet sich als
 * eigenes Fenster im selben Browser, das auf den zweiten Bildschirm gezogen wird.
 */
import { useEffect, useRef, useState } from 'react'
import { kassenMandant } from './notbon-warteschlange'
import { euro, zahl, type Bon, type Dezimal } from './pos-api'

export type Anzeige =
  | { art: 'leer' }
  | { art: 'bon'; nummer: string; positionen: { text: string; menge: Dezimal; einheit: string | null; gesamt: Dezimal }[]; gesamt: Dezimal }
  | { art: 'bezahlt'; gesamt: Dezimal; rueckgeld: Dezimal | null }
type Nachricht = Anzeige | { art: 'hallo' }

const kanal = (): BroadcastChannel | null =>
  typeof BroadcastChannel === 'undefined' ? null : new BroadcastChannel(`valeo-kundenanzeige:${kassenMandant() ?? 'ohne'}`)

/** Was der Kunde sehen soll: Rücknahmen und abgebrochene Bons gehören nicht auf seinen Bildschirm. */
export function anzeigeFuer(bon: Bon | null): Anzeige {
  if (!bon || bon.art !== 'verkauf' || bon.status === 'cancelled') return { art: 'leer' }
  if (bon.status === 'completed') return { art: 'bezahlt', gesamt: bon.gesamt, rueckgeld: bon.rueckgeld }
  return {
    art: 'bon', nummer: bon.nummer, gesamt: bon.gesamt,
    positionen: bon.positionen.map((p) => ({ text: p.bezeichnung ?? p.artikelnummer, menge: p.menge, einheit: p.einheit, gesamt: p.gesamt_brutto })),
  }
}

/** In der Kasse: schickt jeden neuen Stand und antwortet einer gerade geöffneten Anzeige. */
export function useKundenanzeigeSender(bon: Bon | null): void {
  const stand = useRef<Anzeige>({ art: 'leer' })
  const verbindung = useRef<BroadcastChannel | null>(null)
  useEffect(() => {
    const k = kanal()
    verbindung.current = k
    if (!k) return undefined
    k.onmessage = (e: MessageEvent<Nachricht>) => { if (e.data?.art === 'hallo') k.postMessage(stand.current) }
    return () => { k.close(); verbindung.current = null }
  }, [])
  useEffect(() => {
    stand.current = anzeigeFuer(bon)
    verbindung.current?.postMessage(stand.current)
  }, [bon])
}

export const kundenanzeigeOeffnen = (): void => {
  window.open('/pos/customer-display', 'valeo-kundenanzeige', 'popup,width=1024,height=768')
}

const LETZTE = 8 // eine Ansicht ohne Rollen: die letzten Positionen, darüber nur ihre Zahl

/** Die Anzeige selbst: groß, kontrastreich, ohne Bedienelemente. */
export function Kundenanzeige(): JSX.Element {
  const [anzeige, setAnzeige] = useState<Anzeige>({ art: 'leer' })
  const [verbunden, setVerbunden] = useState(true)
  useEffect(() => {
    const k = kanal()
    if (!k) { setVerbunden(false); return undefined }
    k.onmessage = (e: MessageEvent<Nachricht>) => { if (e.data && e.data.art !== 'hallo') setAnzeige(e.data) }
    k.postMessage({ art: 'hallo' } satisfies Nachricht)
    return () => k.close()
  }, [])
  if (!verbunden) return <p role="alert" className="p-8 text-2xl">Dieser Browser kann die Kundenanzeige nicht mit der Kasse verbinden.</p>
  return (
    // Deckt das ganze Fenster ab, auch schwebende Knöpfe (Assistent, Telefon; z-50/z-60): Der Kunde sieht nur den Bon.
    <section aria-label="Kundenanzeige" aria-live="polite"
      className="fixed inset-0 z-100 flex flex-col justify-between gap-6 overflow-hidden bg-background p-8 text-3xl text-foreground">
      {anzeige.art === 'leer' ? <p className="m-auto text-5xl font-semibold">Guten Tag</p> : null}
      {anzeige.art === 'bon' ? (
        <>
          <ul className="space-y-2">
            {anzeige.positionen.length > LETZTE ? (
              <li className="text-muted-foreground">… und {anzeige.positionen.length - LETZTE} weitere</li>) : null}
            {anzeige.positionen.slice(-LETZTE).map((p, i) => (
              <li key={`${i}-${p.text}`} className="flex justify-between gap-4">
                <span className="truncate">{zahl(p.menge)} {p.einheit ?? ''} {p.text}</span>
                <span className="tabular-nums">{euro(p.gesamt)}</span></li>
            ))}
          </ul>
          <p className="flex justify-between border-t pt-4 text-6xl font-bold">
            <span>Summe</span><span className="tabular-nums">{euro(anzeige.gesamt)}</span></p>
        </>
      ) : null}
      {anzeige.art === 'bezahlt' ? (
        <div className="m-auto space-y-4 text-center">
          <p className="text-5xl font-semibold">Vielen Dank!</p>
          <p className="tabular-nums">Bezahlt {euro(anzeige.gesamt)}</p>
          {Number(anzeige.rueckgeld ?? 0) > 0 ? <p className="text-5xl font-bold tabular-nums">Rückgeld {euro(anzeige.rueckgeld)}</p> : null}
        </div>
      ) : null}
    </section>
  )
}

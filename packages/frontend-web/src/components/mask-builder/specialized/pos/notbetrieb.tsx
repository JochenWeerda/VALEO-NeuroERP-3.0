/**
 * Notbetrieb ohne Netz (ADR Kasse, Entscheidung 20): verkauft wird mit den zuletzt geladenen Preisen, ohne Rabatt,
 * ohne Kunde und ohne Pflanzenschutz. Der Notbon wird gedruckt und später nachgebucht.
 */
import { useMemo, useRef, useState, type FormEvent } from 'react'
import { useQueryClient } from '@tanstack/react-query'
import { Minus, Plus } from 'lucide-react'
import { toast } from 'sonner'
import { Button } from '@/components/ui/button'
import { Callout } from '@/components/ui/callout'
import { Input } from '@/components/ui/input'
import { errorMessage } from '@/lib/record-utils'
import { bonDrucker } from '@/lib/services/bon-druck'
import { Feld } from './dialoge'
import { ablegen } from './notbon-warteschlange'
import { ausCent, cent, eingabe, euro, zahl, type Kachel, type Notbon, type Zahlung } from './pos-api'

type Zeile = Notbon['positionen'][number]

/** Warum ein Artikel im Notbetrieb nicht verkauft werden kann; null = verkaufbar. */
export function notbetriebHinderung(k: Kachel): string | null {
  if (k.sachkunde_noetig) return 'Pflanzenschutz nur mit Verbindung'
  if (k.hinderung) return k.hinderung
  if (k.preis_brutto === null) return 'Ohne Preis'
  return null
}

/** Die zuletzt ohne Kunde geladenen Kacheln; Kundenpreise gelten im Notbetrieb nicht. */
export function useLetzteKacheln(): Kachel[] {
  const queryClient = useQueryClient()
  return useMemo(() => {
    const alle = new Map<string, Kachel>()
    for (const [schluessel, daten] of queryClient.getQueriesData<Kachel[]>({ queryKey: ['pos', 'kacheln'] })) {
      if (schluessel[4] !== null || !daten) continue
      for (const k of daten) alle.set(k.artikelnummer, k)
    }
    return [...alle.values()].sort((a, b) => a.bezeichnung.localeCompare(b.bezeichnung, 'de'))
  }, [queryClient])
}

export function NotbetriebKasse({ mandant, wartend, beenden }: { mandant: string | null; wartend: number; beenden: () => void }): JSX.Element {
  const kacheln = useLetzteKacheln()
  const [suche, setSuche] = useState('')
  const [zeilen, setZeilen] = useState<Zeile[]>([])
  const [art, setArt] = useState<Zahlung['art']>('bar')
  const [gegeben, setGegeben] = useState('')
  const [laeuft, setLaeuft] = useState(false)
  const sperre = useRef(false)
  const summe = zeilen.reduce((s, z) => s + Math.round(Number(z.menge) * cent(z.preis_brutto)), 0)
  const bar = eingabe(gegeben, 2)
  const reicht = art === 'karte' || (bar !== null && cent(bar) >= summe)
  const begriff = suche.trim().toLowerCase()
  const sichtbar = begriff ? kacheln.filter((k) => `${k.artikelnummer} ${k.bezeichnung}`.toLowerCase().includes(begriff)) : kacheln

  const menge = (nr: string, um: number, k?: Kachel): void => {
    setZeilen((jetzt) => {
      const da = jetzt.find((z) => z.artikelnummer === nr)
      if (!da) {
        return k ? [...jetzt, { artikelnummer: nr, bezeichnung: k.bezeichnung, einheit: k.einheit, menge: '1', preis_brutto: String(k.preis_brutto) }] : jetzt
      }
      const neu = Number(da.menge) + um
      return neu <= 0 ? jetzt.filter((z) => z !== da) : jetzt.map((z) => (z === da ? { ...z, menge: String(neu) } : z))
    })
  }
  const scannen = (ereignis: FormEvent): void => {
    ereignis.preventDefault()
    const treffer = kacheln.find((k) => k.artikelnummer.toLowerCase() === begriff)
    if (!treffer) return
    const grund = notbetriebHinderung(treffer)
    if (grund) toast.error(`${treffer.bezeichnung}: ${grund}`)
    else menge(treffer.artikelnummer, 1, treffer)
    setSuche('')
  }

  const kassieren = async (): Promise<void> => {
    if (sperre.current || zeilen.length === 0 || !reicht) return
    if (!mandant) {
      toast.error('Ohne Anmeldung kann kein Notbon abgelegt werden.')
      return
    }
    sperre.current = true
    setLaeuft(true)
    const bon: Notbon = {
      kennung: crypto.randomUUID(), zeit: new Date().toISOString(), positionen: zeilen,
      zahlungen: [{ art, betrag: ausCent(summe) }], gegeben: art === 'bar' ? bar : null,
    }
    try {
      ablegen(mandant, bon) // erst ablegen, dann drucken: ein gedruckter Bon ohne Ablage ginge verloren
    } catch (fehler) {
      toast.error(`Der Notbon wurde nicht gespeichert, bitte nicht kassieren: ${errorMessage(fehler)}`)
      sperre.current = false
      setLaeuft(false)
      return
    }
    setZeilen([])
    setGegeben('')
    toast.success(art === 'bar' ? `Notbon gespeichert. Rückgeld ${euro(ausCent(cent(bar) - summe))}` : 'Notbon gespeichert.')
    try {
      await bonDrucker.druckeNotbon(bon)
    } catch (fehler) {
      toast.error(`Der Notbon wurde nicht gedruckt: ${errorMessage(fehler)}`)
    } finally {
      sperre.current = false
      setLaeuft(false)
    }
  }

  return (
    <div className="grid items-start gap-6 md:col-span-2 md:grid-cols-[minmax(0,1fr)_21rem] xl:grid-cols-[minmax(0,1fr)_26rem]">
      <Callout variant="warning" className="md:col-span-2">
        <strong>Notbetrieb ohne Verbindung.</strong> Verkauft wird mit den zuletzt geladenen Preisen, ohne Kunde, Rabatt und
        Pflanzenschutz. Jeder Notbon wird nachgebucht, sobald die Verbindung zurück ist{wartend > 0 ? ` (${wartend} wartend)` : ''}.
        Die Seite bitte nicht neu laden.{' '}
        <Button type="button" size="sm" variant="outline" className="ml-2" disabled={laeuft} onClick={beenden}>Notbetrieb beenden</Button>
      </Callout>
      <section aria-label="Artikel im Notbetrieb" className="min-w-0 space-y-3">
        <form onSubmit={scannen}>
          <Input type="search" autoFocus className="h-14 text-base" value={suche} onChange={(e) => setSuche(e.target.value)}
            aria-label="Artikelnummer scannen oder suchen" placeholder="Artikelnummer oder Bezeichnung" autoComplete="off" />
        </form>
        {kacheln.length === 0 ? <p className="text-sm text-muted-foreground">Es wurden vor dem Ausfall keine Artikel geladen.</p> : null}
        <div className="grid grid-cols-[repeat(auto-fill,minmax(8.5rem,1fr))] gap-3">
          {sichtbar.map((k) => {
            const grund = notbetriebHinderung(k)
            return (
              <button key={k.artikelnummer} type="button" disabled={grund !== null || laeuft} onClick={() => menge(k.artikelnummer, 1, k)}
                className="flex min-h-28 flex-col justify-between rounded-md border bg-card p-3 text-left hover:border-primary focus-visible:outline-2 focus-visible:outline-ring disabled:cursor-not-allowed disabled:bg-muted">
                <span className="line-clamp-2 font-medium">{k.bezeichnung}</span>
                <span className="text-sm text-muted-foreground">{k.artikelnummer}</span>
                {grund ? <span className="text-sm text-status-warning">{grund}</span>
                  : <span className="font-semibold tabular-nums">{euro(k.preis_brutto)}{k.einheit ? ` / ${k.einheit}` : ''}</span>}
              </button>
            )
          })}
        </div>
      </section>
      <section aria-label="Notbon" className="min-w-0 space-y-3 rounded-md border bg-card p-4 md:sticky md:top-2">
        <h2 className="text-lg font-semibold">Notbon</h2>
        {zeilen.length === 0 ? <p className="py-6 text-center text-sm text-muted-foreground">Artikel antippen.</p> : (
          <ul className="divide-y">
            {zeilen.map((z) => (
              <li key={z.artikelnummer} className="flex items-center justify-between gap-2 py-2">
                <span className="min-w-0">
                  <span className="block truncate font-medium">{z.bezeichnung}</span>
                  <span className="block text-sm text-muted-foreground">{zahl(z.menge)} {z.einheit} × {euro(z.preis_brutto)}</span>
                </span>
                <span className="flex shrink-0 items-center gap-1">
                  <Button type="button" size="icon" variant="outline" aria-label={`${z.bezeichnung} weniger`} onClick={() => menge(z.artikelnummer, -1)}>
                    <Minus className="h-4 w-4" aria-hidden /></Button>
                  <Button type="button" size="icon" variant="outline" aria-label={`${z.bezeichnung} mehr`} onClick={() => menge(z.artikelnummer, 1)}>
                    <Plus className="h-4 w-4" aria-hidden /></Button>
                </span>
              </li>
            ))}
          </ul>
        )}
        <p className="flex items-baseline justify-between"><span className="font-medium">Summe</span>
          <span className="text-3xl font-semibold tabular-nums" aria-live="polite">{euro(ausCent(summe))}</span></p>
        <div role="radiogroup" aria-label="Zahlart" className="grid grid-cols-2 gap-2">
          {(['bar', 'karte'] as const).map((wert) => (
            <Button key={wert} type="button" role="radio" aria-checked={art === wert} variant={art === wert ? 'default' : 'outline'}
              onClick={() => setArt(wert)}>{wert === 'bar' ? 'Bar' : 'Karte'}</Button>
          ))}
        </div>
        {art === 'bar' ? (
          <Feld id="notbon-gegeben" titel="Bar erhalten">
            <Input id="notbon-gegeben" inputMode="decimal" placeholder="0,00" value={gegeben} onChange={(e) => setGegeben(e.target.value)} />
          </Feld>
        ) : <p className="text-sm text-muted-foreground">Nur wenn das Kartenterminal selbst zahlt; seinen Beleg zum Notbon legen.</p>}
        <Button type="button" size="touch-xl" className="w-full" disabled={zeilen.length === 0 || !reicht || laeuft}
          onClick={() => void kassieren()}>{laeuft ? 'Wird gespeichert…' : 'Kassieren und Notbon drucken'}</Button>
      </section>
    </div>
  )
}

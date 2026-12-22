import { useRef, useState } from 'react'
import { useQuery } from '@tanstack/react-query'
import { Minus, Plus, Printer } from 'lucide-react'
import { toast } from 'sonner'
import { Button } from '@/components/ui/button'
import { Callout } from '@/components/ui/callout'
import { Checkbox } from '@/components/ui/checkbox'
import { Dialog, DialogContent, DialogDescription, DialogHeader, DialogTitle } from '@/components/ui/dialog'
import { Input } from '@/components/ui/input'
import { Label } from '@/components/ui/label'
import { errorMessage } from '@/lib/record-utils'
import { bonDrucker } from '@/lib/services/bon-druck'
import { danach, Feld } from './dialoge'
import { ausCent, cent, eingabe, euro, posApi, zahl, type BonZeile, type RestPosition, type RuecknahmeEingabe, type RuecknahmeStand } from './pos-api'
import type { Kasse } from './use-kasse'

const zeitpunkt = (wert: string): string => new Date(wert).toLocaleString('de-DE', { dateStyle: 'short', timeStyle: 'short' })
const ART: Record<BonZeile['art'], string> = { verkauf: '', storno: 'Storno', retoure: 'Rückgabe' }
const GRUENDE = ['Falscher Artikel', 'Ware defekt', 'Zu viel gekauft', 'Falsch kassiert']

type Wahl = { menge: string; einlagern: boolean }

/** Erstattung in Cent wie auf dem Server: anteilig vom Bonbetrag, der letzte Teil nimmt den Rest. */
function anteil(p: RestPosition, menge: number): number {
  if (menge === Number(p.rest_menge)) return cent(p.rest_brutto)
  return Math.round((cent(p.gesamt_brutto) * menge) / Number(p.menge))
}

function Position({ position: p, wahl, setze }: { position: RestPosition; wahl: Wahl; setze: (_w: Partial<Wahl>) => void }): JSX.Element {
  const rest = Number(p.rest_menge)
  const menge = Number(eingabe(wahl.menge, 3) ?? NaN)
  const gueltig = menge >= 0 && menge <= rest
  const name = p.bezeichnung ?? p.artikelnummer
  const stufe = (um: number): void => setze({ menge: zahl(Math.min(Math.max((Number.isNaN(menge) ? 0 : menge) + um, 0), rest)).replace(/\./g, '') })
  return (
    <li className="space-y-2 py-3">
      <div className="flex items-start justify-between gap-3">
        <span>
          <span className="block font-medium">{name}</span>
          <span className="block text-sm text-muted-foreground">
            {rest > 0 ? `noch ${zahl(rest)} von ${zahl(p.menge)} ${p.einheit ?? ''}` : 'vollständig zurückgegeben'}{p.charge ? ` · Charge ${p.charge}` : ''}</span>
        </span>
        <span className="shrink-0 tabular-nums">{euro(gueltig ? ausCent(anteil(p, menge)) : 0)}</span>
      </div>
      {rest > 0 ? (
        <div className="flex flex-wrap items-center gap-x-4 gap-y-2">
          <div className="flex items-center gap-2">
            <Button type="button" variant="outline" size="icon" className="min-h-touch min-w-touch" aria-label={`${name}: weniger`}
              disabled={!(menge > 0)} onClick={() => stufe(-1)}><Minus className="h-4 w-4" aria-hidden /></Button>
            <Input className="w-20 text-center" inputMode="decimal" aria-label={`Rückgabemenge ${name}`} aria-invalid={!gueltig}
              value={wahl.menge} onChange={(e) => setze({ menge: e.target.value })} />
            <Button type="button" variant="outline" size="icon" className="min-h-touch min-w-touch" aria-label={`${name}: mehr`}
              disabled={menge >= rest} onClick={() => stufe(1)}><Plus className="h-4 w-4" aria-hidden /></Button>
          </div>
          {menge > 0 ? (
            <Label className="flex min-h-touch items-center gap-2 font-normal">
              <Checkbox checked={wahl.einlagern} onCheckedChange={(wert) => setze({ einlagern: wert === true })} />
              Wieder verkäuflich, zurück ins Lager
            </Label>
          ) : null}
          {gueltig ? null : <p role="alert" className="w-full text-sm text-status-error">Menge zwischen 0 und {zahl(rest)}.</p>}
        </div>
      ) : null}
    </li>
  )
}

function Ruecknahme({ stand, kasse, darf, zu }: { stand: RuecknahmeStand; kasse: Kasse; darf: boolean; zu: () => void }): JSX.Element {
  const [wahl, setWahl] = useState<Record<number, Wahl>>({})
  const [grund, setGrund] = useState('')
  const [erstattung, setErstattung] = useState<'bar' | 'karte'>('bar')
  const [bestaetigt, setBestaetigt] = useState(false)
  // Gleicher Inhalt = gleicher Vorgang: Ein zweiter Versuch nach einem Ausfall bucht nicht doppelt.
  const vorgang = useRef<{ inhalt: string; id: string } | null>(null)

  const von = (nr: number): Wahl => wahl[nr] ?? { menge: '0', einlagern: true }
  const setze = (nr: number, werte: Partial<Wahl>): void => {
    setBestaetigt(false)
    setWahl((alt) => ({ ...alt, [nr]: { ...von(nr), ...werte } }))
  }
  const mengen = stand.positionen.map((p) => ({ p, menge: eingabe(von(p.position).menge, 3), einlagern: von(p.position).einlagern }))
  const mengenGueltig = mengen.every(({ p, menge }) => menge !== null && Number(menge) <= Number(p.rest_menge))
  const gewaehlt = mengen.filter(({ menge }) => Number(menge ?? 0) > 0)
  const summe = mengenGueltig ? gewaehlt.reduce((s, { p, menge }) => s + anteil(p, Number(menge)), 0) : 0
  const karteOffen = cent(stand.karte_offen)
  const karteReicht = erstattung === 'bar' || summe <= karteOffen
  const grundGueltig = grund.trim().length >= 3
  const bereit = darf && !kasse.laeuft && grundGueltig
  const rueckgabeBereit = bereit && mengenGueltig && gewaehlt.length > 0 && karteReicht && (erstattung === 'bar' || bestaetigt)

  const buchen = (angaben: Omit<RuecknahmeEingabe, 'vorgang' | 'grund'>): void => {
    const inhalt = JSON.stringify([stand.id, grund.trim(), angaben])
    if (vorgang.current?.inhalt !== inhalt) vorgang.current = { inhalt, id: crypto.randomUUID() }
    void danach(kasse.zuruecknehmen(stand.id, { ...angaben, grund: grund.trim(), vorgang: vorgang.current.id }), zu)
  }
  const rueckgabe = (): void => {
    if (!rueckgabeBereit) return
    buchen({ art: 'retoure', erstattung,
      positionen: gewaehlt.map(({ p, menge, einlagern }) => ({ position: p.position, menge: menge ?? '0', einlagern })) })
  }

  return (
    <form className="space-y-4" onSubmit={(e) => { e.preventDefault(); rueckgabe() }}>
      <div className="flex items-center justify-between gap-2">
        <h3 className="font-medium">Was kommt zurück?</h3>
        <Button type="button" variant="outline" size="sm" onClick={() => {
          setBestaetigt(false)
          setWahl(Object.fromEntries(stand.positionen.map((p) => [p.position, { ...von(p.position), menge: zahl(p.rest_menge).replace(/\./g, '') }])))
        }}>Alles</Button>
      </div>
      <ul className="divide-y border-y">
        {stand.positionen.map((p) => <Position key={p.position} position={p} wahl={von(p.position)} setze={(w) => setze(p.position, w)} />)}
      </ul>
      <Feld id="rueck-grund" titel="Grund">
        <Input id="rueck-grund" maxLength={300} value={grund} onChange={(e) => setGrund(e.target.value)} />
      </Feld>
      <div className="flex flex-wrap gap-2">
        {GRUENDE.map((g) => <Button key={g} type="button" variant="outline" onClick={() => setGrund(g)}>{g}</Button>)}
      </div>
      {karteOffen > 0 ? (
        <div role="group" aria-label="Erstattung" className="grid grid-cols-2 gap-2">
          {(['bar', 'karte'] as const).map((art) => (
            <Button key={art} type="button" size="touch" variant={erstattung === art ? 'default' : 'outline'} aria-pressed={erstattung === art}
              onClick={() => { setErstattung(art); setBestaetigt(false) }}>{art === 'bar' ? 'Bar erstatten' : 'Auf die Karte'}</Button>
          ))}
        </div>
      ) : null}
      {karteReicht ? null : <p role="alert" className="text-sm text-status-error">Auf die Karte gehen höchstens {euro(stand.karte_offen)} zurück.</p>}
      {erstattung === 'karte' && summe > 0 && karteReicht ? (
        <Label className="flex min-h-touch items-center gap-3">
          <Checkbox checked={bestaetigt} onCheckedChange={(wert) => setBestaetigt(wert === true)} />
          Das Kartenterminal hat {euro(ausCent(summe))} gutgeschrieben
        </Label>
      ) : null}
      <Button type="submit" size="touch-xl" className="w-full" disabled={!rueckgabeBereit}>
        {kasse.laeuft ? 'Wird gebucht…' : `${euro(ausCent(summe))} erstatten`}</Button>
      {stand.storno_moeglich ? (
        <div className="space-y-2 border-t pt-4">
          <p className="text-sm text-muted-foreground">
            Falsch kassiert? Der Storno nimmt den ganzen Bon zurück{karteOffen > 0 ? `; ${euro(stand.karte_offen)} davon am Kartenterminal gutschreiben` : ''}.</p>
          <Button type="button" size="touch" variant="destructive" className="w-full" disabled={!bereit}
            onClick={() => buchen({ art: 'storno', erstattung: 'bar', positionen: [] })}>Ganzen Bon stornieren ({euro(stand.gesamt)})</Button>
        </div>
      ) : null}
      {grundGueltig ? null : <p className="text-sm text-muted-foreground">Rückgabe und Storno brauchen einen Grund.</p>}
    </form>
  )
}

function Bonauswahl({ waehlen }: { waehlen: (_b: BonZeile) => void }): JSX.Element {
  const [suche, setSuche] = useState('')
  const begriff = suche.trim()
  const bons = useQuery({ queryKey: ['pos', 'bons', begriff], queryFn: ({ signal }) => posApi.bons(begriff, signal), staleTime: 0 })
  return (
    <div className="space-y-3">
      <Input type="search" autoFocus aria-label="Bon suchen" placeholder="Bonnummer oder Kunde" value={suche} onChange={(e) => setSuche(e.target.value)} />
      {bons.isError ? <Callout variant="destructive">Bons nicht geladen: {errorMessage(bons.error)}</Callout> : null}
      {bons.isLoading ? <p role="status" className="text-sm text-muted-foreground">Bons werden geladen…</p> : null}
      {bons.data?.length === 0 ? <p className="text-sm text-muted-foreground">Kein Bon gefunden.</p> : null}
      <ul className="divide-y">
        {bons.data?.map((b) => (
          <li key={b.id}>
            <Button type="button" variant="ghost" className="h-auto min-h-14 w-full justify-between gap-4 text-left" onClick={() => waehlen(b)}>
              <span>
                <span className="block font-semibold">{b.nummer}</span>
                <span className="block text-sm text-muted-foreground">
                  {[zeitpunkt(b.datum), b.kunde, ART[b.art] && `${ART[b.art]} zu ${b.original_nummer ?? '–'}`, b.status === 'reversed' && 'storniert']
                    .filter(Boolean).join(' · ')}</span>
              </span>
              <span className="tabular-nums">{euro(b.gesamt)}</span>
            </Button>
          </li>
        ))}
      </ul>
    </div>
  )
}

/** Abgeschlossene Bons: nachdrucken, Ware zurücknehmen, stornieren. */
export function BonsDialog({ kasse, darf, zu }: { kasse: Kasse; darf: boolean; zu: () => void }): JSX.Element {
  const [wahl, setWahl] = useState<BonZeile | null>(null)
  const [druckt, setDruckt] = useState(false)
  const verkauf = wahl?.art === 'verkauf'
  const stand = useQuery({
    queryKey: ['pos', 'ruecknahme', wahl?.id], enabled: verkauf, queryFn: () => posApi.ruecknahmeStand(wahl?.id ?? ''), staleTime: 0,
  })

  const nachdrucken = async (): Promise<void> => {
    if (!wahl || druckt) return
    setDruckt(true)
    try {
      await bonDrucker.drucken(await posApi.beleg(wahl.id), { nachdruck: true })
    } catch (fehler) {
      toast.error(`Der Bon wurde nicht gedruckt: ${errorMessage(fehler)}`)
    } finally {
      setDruckt(false)
    }
  }

  return (
    <Dialog open onOpenChange={(offen) => { if (!offen) zu() }}>
      <DialogContent className="max-h-[90dvh] overflow-y-auto">
        <DialogHeader>
          <DialogTitle>{wahl ? `Bon ${wahl.nummer}` : 'Rückgabe und Nachdruck'}</DialogTitle>
          <DialogDescription>
            {wahl ? `${zeitpunkt(wahl.datum)} · ${euro(wahl.gesamt)}${wahl.kunde ? ` · ${wahl.kunde}` : ''}` : 'Den Bon des Kunden auswählen.'}</DialogDescription>
        </DialogHeader>
        {wahl ? (
          <div className="space-y-4">
            <div className="grid grid-cols-2 gap-2">
              <Button type="button" variant="outline" size="touch" onClick={() => setWahl(null)}>Anderer Bon</Button>
              <Button type="button" variant="outline" size="touch" disabled={druckt} onClick={() => void nachdrucken()}>
                <Printer className="mr-2 h-5 w-5" aria-hidden />{druckt ? 'Druckt…' : 'Nachdrucken'}</Button>
            </div>
            {stand.isError ? <Callout variant="destructive">Bon nicht geladen: {errorMessage(stand.error)}</Callout> : null}
            {verkauf && stand.isFetching && !stand.data ? <p role="status" className="text-sm text-muted-foreground">Bon wird geladen…</p> : null}
            {stand.data?.ruecknahmen.map((r) => (
              <p key={r.id} className="flex justify-between text-sm text-muted-foreground">
                <span>{ART[r.art]} {r.nummer}{r.status === 'draft' ? ' (nicht abgeschlossen)' : ''}</span><span className="tabular-nums">{euro(r.gesamt)}</span></p>
            ))}
            {stand.data?.hinderung ? <Callout variant="info">{stand.data.hinderung}</Callout> : null}
            {stand.data && !stand.data.hinderung ? <Ruecknahme key={`${stand.data.id}-${stand.data.ruecknahmen.length}`} stand={stand.data} kasse={kasse} darf={darf} zu={zu} /> : null}
          </div>
        ) : <Bonauswahl waehlen={setWahl} />}
      </DialogContent>
    </Dialog>
  )
}

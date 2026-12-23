import { useEffect, useMemo, useRef, useState, type FormEvent } from 'react'
import { keepPreviousData, useQuery } from '@tanstack/react-query'
import { Printer, ScanBarcode, ShieldAlert } from 'lucide-react'
import { toast } from 'sonner'
import { CustomerCombobox } from '@/components/crm/CustomerCombobox'
import { Badge } from '@/components/ui/badge'
import { Button } from '@/components/ui/button'
import { Callout } from '@/components/ui/callout'
import { Input } from '@/components/ui/input'
import { errorMessage } from '@/lib/record-utils'
import { bonDrucker } from '@/lib/services/bon-druck'
import type { RenderPlan } from '../../render-plan/types'
import { canDomainAction } from '../intake/domain-runtime'
import { BezahlDialog, OffeneDialog, PositionDialog, SachkundeDialog, TextDialog } from './dialoge'
import { EbelegSenden } from './ebeleg'
import { GutscheinVerkaufDialog } from './gutschein'
import { KassentagDialog, KassentagHinweis, useKassentag } from './kassentag'
import { kundenanzeigeOeffnen, useKundenanzeigeSender } from './kundenanzeige'
import { NotbetriebKasse } from './notbetrieb'
import { kassenMandant, useNotbons } from './notbon-warteschlange'
import { ausCent, cent, euro, posApi, zahl, type BonPosition, type Kachel, type Zahlung } from './pos-api'
import { BonsDialog } from './ruecknahme'
import { schubladeAuf } from './schublade'
import { statusVon, useKasse, type Kasse } from './use-kasse'

type Fenster = { art: 'bezahlen' | 'sachkunde' | 'parken' | 'abbrechen' | 'offene' | 'bons' | 'kassentag' | 'tagesabschluss' | 'gutschein' } | { art: 'position'; position: BonPosition }

const DIALOG = '[role="dialog"], [role="alertdialog"]'

function useVerzoegert(wert: string, ms = 250): string {
  const [spaeter, setSpaeter] = useState(wert)
  useEffect(() => {
    const uhr = setTimeout(() => setSpaeter(wert), ms)
    return () => clearTimeout(uhr)
  }, [wert, ms])
  return spaeter
}

function useOnline(): boolean {
  const [online, setOnline] = useState(() => navigator.onLine)
  useEffect(() => {
    const an = (): void => setOnline(true)
    const aus = (): void => setOnline(false)
    window.addEventListener('online', an)
    window.addEventListener('offline', aus)
    return () => {
      window.removeEventListener('online', an)
      window.removeEventListener('offline', aus)
    }
  }, [])
  return online
}

function KachelKnopf({ kachel, gesperrt, waehlen }: { kachel: Kachel; gesperrt: boolean; waehlen: () => void }): JSX.Element {
  return (
    <button type="button" onClick={waehlen} disabled={gesperrt || kachel.hinderung !== null}
      className="flex min-h-28 flex-col justify-between rounded-md border bg-card p-3 text-left hover:border-primary focus-visible:outline-2 focus-visible:outline-ring active:bg-muted disabled:cursor-not-allowed disabled:bg-muted">
      <span className="line-clamp-2 font-medium">{kachel.bezeichnung}</span>
      <span className="text-sm text-muted-foreground">
        {kachel.artikelnummer}{kachel.bestand === null ? '' : ` · Bestand ${zahl(kachel.bestand)}`}
      </span>
      {kachel.hinderung ? <span className="text-sm text-status-warning">{kachel.hinderung}</span> : (
        <span className="flex items-center justify-between gap-2">
          <span className="font-semibold tabular-nums">{euro(kachel.preis_brutto)}{kachel.einheit ? ` / ${kachel.einheit}` : ''}</span>
          {kachel.sachkunde_noetig ? <ShieldAlert className="h-5 w-5 text-status-warning" aria-label="Sachkundenachweis nötig" /> : null}
        </span>
      )}
    </button>
  )
}

function Artikelbereich({ kasse, darf }: { kasse: Kasse; darf: boolean }): JSX.Element {
  const [suche, setSuche] = useState('')
  const [gruppe, setGruppe] = useState('')
  const feld = useRef<HTMLInputElement>(null)
  const begriff = useVerzoegert(suche.trim())
  const kunde = kasse.kunde?.id ?? null
  const kacheln = useQuery({
    queryKey: ['pos', 'kacheln', begriff, gruppe, kunde],
    queryFn: ({ signal }) => posApi.kacheln(begriff, gruppe, kunde, signal),
    placeholderData: keepPreviousData, staleTime: 15_000,
  })
  const gruppen = useQuery({ queryKey: ['pos', 'warengruppen'], queryFn: posApi.warengruppen, staleTime: 300_000 })

  // Handscanner tippen wie eine Tastatur: ohne Fokus in einem Feld landet der Code im Suchfeld.
  useEffect(() => {
    const taste = (ereignis: KeyboardEvent): void => {
      if (ereignis.key.length !== 1 || ereignis.key === ' ' || ereignis.ctrlKey || ereignis.altKey || ereignis.metaKey) return
      const ziel = ereignis.target instanceof HTMLElement ? ereignis.target : null
      if (ziel?.closest('input, textarea, select, [contenteditable="true"]') || document.querySelector(DIALOG)) return
      feld.current?.focus()
    }
    window.addEventListener('keydown', taste)
    return () => window.removeEventListener('keydown', taste)
  }, [])

  const absenden = (ereignis: FormEvent): void => {
    ereignis.preventDefault()
    const code = suche.trim()
    if (!code || !darf) return
    setSuche('') // sofort frei für den nächsten Scan
    void kasse.scannen(code).then((gefunden) => { if (!gefunden) setSuche((jetzt) => jetzt || code) })
  }

  return (
    <section aria-label="Artikel" className="min-w-0 space-y-3">
      <form onSubmit={absenden} className="relative">
        <ScanBarcode className="pointer-events-none absolute left-3 top-1/2 h-5 w-5 -translate-y-1/2 text-muted-foreground" aria-hidden />
        <Input ref={feld} autoFocus type="search" className="h-14 pl-11 text-base" value={suche} onChange={(e) => setSuche(e.target.value)}
          aria-label="Artikel scannen oder suchen" placeholder="Scannen oder suchen, Eingabetaste übernimmt" autoComplete="off" />
      </form>
      {gruppen.data && gruppen.data.length > 1 ? (
        <div role="group" aria-label="Warengruppe" className="flex flex-wrap gap-2">
          {['', ...gruppen.data.map((g) => g.warengruppe)].map((g) => (
            <Button key={g || 'alle'} type="button" size="sm" variant={gruppe === g ? 'default' : 'outline'}
              aria-pressed={gruppe === g} onClick={() => setGruppe(g)}>{g || 'Alle'}</Button>
          ))}
        </div>
      ) : null}
      {kacheln.isError ? (
        <Callout variant="destructive">Artikel konnten nicht geladen werden: {errorMessage(kacheln.error)}{' '}
          <Button type="button" variant="outline" size="sm" onClick={() => void kacheln.refetch()}>Erneut laden</Button></Callout>
      ) : null}
      {kacheln.isLoading ? <p role="status" className="text-sm text-muted-foreground">Artikel werden geladen…</p> : null}
      {kacheln.data?.length === 0 ? <p className="text-sm text-muted-foreground">Kein Artikel gefunden.</p> : null}
      <div className="grid grid-cols-[repeat(auto-fill,minmax(8.5rem,1fr))] gap-3">
        {kacheln.data?.map((k) => (
          <KachelKnopf key={k.artikelnummer} kachel={k} gesperrt={!darf} waehlen={() => void kasse.artikel(k.artikelnummer)} />
        ))}
      </div>
    </section>
  )
}

function Positionen({ kasse, bearbeiten }: { kasse: Kasse; bearbeiten?: (_p: BonPosition) => void }): JSX.Element {
  return (
    <ul className="divide-y">
      {kasse.bon?.positionen.map((p) => {
        const name = p.bezeichnung ?? p.artikelnummer
        const inhalt = (
          <>
            <span className="min-w-0">
              <span className="block truncate font-medium">{name}</span>
              <span className="block text-sm text-muted-foreground">
                {zahl(p.menge)} {p.einheit} × {euro(p.preis_brutto)}
                {Number(p.rabatt_prozent) > 0 ? ` − ${zahl(p.rabatt_prozent)} %` : ''}{p.charge ? ` · Charge ${p.charge}` : ''}
              </span>
              {p.charge_fehlt ? <span className="block text-sm text-status-warning">Charge fehlt</span> : null}
            </span>
            <span className="shrink-0 font-medium tabular-nums">{euro(p.gesamt_brutto)}</span>
          </>
        )
        return (
          <li key={p.position}>
            {bearbeiten ? (
              <button type="button" onClick={() => bearbeiten(p)} aria-label={`${name} bearbeiten`}
                className="flex min-h-14 w-full items-center justify-between gap-3 py-2 text-left hover:bg-muted focus-visible:outline-2 focus-visible:outline-ring">{inhalt}</button>
            ) : <div className="flex min-h-14 items-center justify-between gap-3 py-2">{inhalt}</div>}
          </li>
        )
      })}
    </ul>
  )
}

function Fertig({ kasse }: { kasse: Kasse }): JSX.Element {
  const { bon } = kasse
  const beleg = useQuery({ queryKey: ['pos', 'beleg', bon?.id], enabled: Boolean(bon), queryFn: () => posApi.beleg(bon?.id ?? '') })
  const [druckt, setDruckt] = useState(false)
  const ruecknahme = bon?.art !== 'verkauf'
  const zurueck = (art: string): number => -(bon?.zahlungen.filter((z) => z.art === art).reduce((s, z) => s + cent(z.betrag), 0) ?? 0)
  const [barZurueck, karteZurueck] = [zurueck('bar'), zurueck('karte')]
  const mitBargeld = Boolean(bon?.zahlungen.some((z) => z.art === 'bar' && Number(z.betrag) !== 0))
  // Die Schublade geht einmal je bezahltem Bon auf, und nur, wenn Bargeld geflossen ist (Barzahlung oder Barerstattung).
  const geoeffnet = useRef<string | null>(null)
  useEffect(() => {
    if (!bon || bon.status !== 'completed' || !mitBargeld || geoeffnet.current === bon.id) return
    geoeffnet.current = bon.id
    void schubladeAuf()
  }, [bon, mitBargeld])

  const drucken = async (): Promise<void> => {
    if (!beleg.data || druckt) return
    setDruckt(true)
    try {
      await bonDrucker.drucken(beleg.data)
    } catch (fehler) {
      toast.error(`Der Bon wurde nicht gedruckt: ${errorMessage(fehler)}`)
    } finally {
      setDruckt(false)
    }
  }
  const verbinden = async (): Promise<void> => {
    try {
      if (await bonDrucker.verbinden()) toast.success('Bondrucker verbunden.')
      else toast.info('Kein Bondrucker gewählt; gedruckt wird über den Browser.')
    } catch (fehler) {
      toast.error(`Bondrucker nicht verbunden: ${errorMessage(fehler)}`)
    }
  }

  return (
    <div className="space-y-4">
      <div role="status" className="space-y-1 text-center">
        {ruecknahme ? (
          <>
            <p className="font-medium text-status-success">{bon?.art === 'storno' ? 'Storno' : 'Rückgabe'} {bon?.nummer} gebucht</p>
            <p className="text-sm text-muted-foreground">Bar auszahlen</p>
            <p className="text-4xl font-semibold tabular-nums">{euro(ausCent(barZurueck))}</p>
            <p className="text-sm text-muted-foreground">
              Zu Bon {bon?.original_nummer}{karteZurueck > 0 ? `, auf die Karte ${euro(ausCent(karteZurueck))}` : ''}</p>
          </>
        ) : (
          <>
            <p className="font-medium text-status-success">Bon {bon?.nummer} bezahlt</p>
            <p className="text-sm text-muted-foreground">Rückgeld</p>
            <p className="text-4xl font-semibold tabular-nums">{euro(bon?.rueckgeld ?? 0)}</p>
            <p className="text-sm text-muted-foreground">
              Bonsumme {euro(bon?.gesamt ?? 0)}{bon?.gegeben ? `, bar erhalten ${euro(bon.gegeben)}` : ''}</p>
          </>
        )}
      </div>
      {bon?.tse?.simuliert ? (
        <Callout variant="warning">
          {bon.tse.umgebung === 'TEST'
            ? 'Testbeleg: Signiert von der Sandbox-TSE des Anbieters. Dieser Bon ist kein gültiger Kassenbeleg.'
            : 'Testbetrieb: Die TSE ist simuliert. Dieser Bon ist kein gültiger Kassenbeleg.'}
        </Callout>
      ) : null}
      {bon?.tse?.ausfall ? <Callout variant="warning">Die TSE war ausgefallen: Der Bon ist ohne Signatur festgehalten und trägt den Vermerk „TSE ausgefallen“.</Callout> : null}
      {beleg.data && beleg.data.fehlende_angaben.length > 0 ? (
        <Callout variant="warning">Auf dem Bon fehlen Pflichtangaben: {beleg.data.fehlende_angaben.join(', ')}.</Callout>
      ) : null}
      {beleg.isError ? (
        <Callout variant="destructive">Bondaten nicht geladen: {errorMessage(beleg.error)}{' '}
          <Button type="button" variant="outline" size="sm" onClick={() => void beleg.refetch()}>Erneut laden</Button></Callout>
      ) : null}
      <div className="grid gap-2">
        <Button type="button" size="touch-xl" onClick={kasse.neu} autoFocus>Neuer Verkauf</Button>
        <Button type="button" size="touch" variant="outline" disabled={!beleg.data || druckt} onClick={() => void drucken()}>
          <Printer className="mr-2 h-5 w-5" aria-hidden />{druckt ? 'Druckt…' : 'Bon drucken'}</Button>
        {bon ? <EbelegSenden bonId={bon.id} /> : null}
        <Button type="button" variant="ghost" onClick={() => void verbinden()}>Bondrucker verbinden</Button>
      </div>
      <Positionen kasse={kasse} />
    </div>
  )
}

export default function KasseSurface({ plan }: { plan: RenderPlan }): JSX.Element {
  const kasse = useKasse()
  const kassentag = useKassentag()
  useKundenanzeigeSender(kasse.bon)
  const [fenster, setFenster] = useState<Fenster | null>(null)
  const [notbetrieb, setNotbetrieb] = useState(false)
  const online = useOnline()
  // Der Mandant der Anmeldung beim Öffnen der Kasse: Ein abgelaufenes Token im Ausfall trennt die Notbons nicht.
  const mandant = useMemo(kassenMandant, [])
  const notbons = useNotbons(mandant)
  const ausfall = kassentag.stand.data?.tse_ausfall ?? null
  const ohneVerbindung = !online || (kassentag.stand.isError && statusVon(kassentag.stand.error) === undefined)
  const offene = useQuery({ queryKey: ['pos', 'offene'], queryFn: posApi.offene, staleTime: 5_000 })
  const zu = (): void => setFenster(null)
  const darf = canDomainAction(plan, 'positionen_setzen')
  const { bon } = kasse
  const signiert = bon?.status === 'draft' && bon.tse?.zustand === 'FINISHED'
  const ruecknahme = Boolean(bon && bon.art !== 'verkauf')
  const sachkundeFehlt = Boolean(bon?.sachkunde.erforderlich && !bon.sachkunde.erfuellt)
  const andereOffene = offene.data?.filter((o) => o.id !== bon?.id) ?? []
  const gesperrt = !bon || !darf || kasse.laeuft
  const abschlussWiederholen = (): void => {
    // Die Zahlung steht schon signiert im Bon; der Server holt nur Freigabe und Lagerabgang nach.
    const zahlungen = bon?.zahlungen.map((z): Zahlung => ({ art: z.art === 'karte' ? 'karte' : 'bar', betrag: String(z.betrag) })) ?? []
    void kasse.bezahlen(zahlungen, null)
  }

  if (notbetrieb) {
    return (
      <section aria-label="Kasse Arbeitsbereich" className="px-4 py-3 md:px-8">
        <NotbetriebKasse mandant={mandant} wartend={notbons.anzahl} beenden={() => {
          setNotbetrieb(false)
          void notbons.nachreichen()
          void kassentag.stand.refetch()
        }} />
      </section>
    )
  }

  return (
    <section aria-label="Kasse Arbeitsbereich" className="grid items-start gap-6 px-4 py-3 md:grid-cols-[minmax(0,1fr)_21rem] xl:grid-cols-[minmax(0,1fr)_26rem] md:px-8">
      {ohneVerbindung ? (
        <Callout variant="destructive" className="md:col-span-2">Keine Verbindung zum Server. Weiterverkaufen geht im Notbetrieb.{' '}
          <Button type="button" size="sm" className="ml-2" onClick={() => { setFenster(null); setNotbetrieb(true) }}>Notbetrieb starten</Button></Callout>
      ) : null}
      {notbons.anzahl > 0 && !ohneVerbindung ? (
        <Callout variant="warning" className="md:col-span-2">
          {`${notbons.anzahl} Notbon${notbons.anzahl === 1 ? '' : 's'} aus dem Notbetrieb noch nicht nachgebucht. `}
          <Button type="button" size="sm" className="ml-2" disabled={notbons.laeuft} onClick={() => void notbons.nachreichen()}>
            {notbons.laeuft ? 'Wird nachgebucht…' : 'Jetzt nachbuchen'}</Button></Callout>
      ) : null}
      {ausfall ? (
        <Callout variant="warning" className="md:col-span-2">
          <strong>TSE ausgefallen</strong>{` seit ${new Date(ausfall.beginn).toLocaleString('de-DE')} (${ausfall.grund}). Es wird weiter verkauft; `
            + `${ausfall.vorgaenge} ${ausfall.vorgaenge === 1 ? 'Vorgang' : 'Vorgänge'} ohne Signatur festgehalten. Bitte die Störung beheben lassen.`}</Callout>
      ) : null}
      {kassentag.gesperrt || kassentag.stand.isError ? (
        <div className="md:col-span-2">
          <KassentagHinweis kassentag={kassentag} darf={darf} abschliessen={() => setFenster({ art: 'tagesabschluss' })} /></div>
      ) : null}
      {/* Ein angefangener Bon laesst sich auch nach Mitternacht noch zu Ende bringen. */}
      <Artikelbereich kasse={kasse} darf={darf && !signiert && (!kassentag.gesperrt || bon?.status === 'draft')} />
      <section id="kasse-bon" aria-label="Bon" aria-busy={kasse.laeuft} className="min-w-0 rounded-md border bg-card md:sticky md:top-2">
        <header className="space-y-3 border-b p-4">
          <div className="flex items-center justify-between gap-2">
            <h2 className="text-lg font-semibold">{bon ? `${ruecknahme ? 'Rücknahme' : 'Bon'} ${bon.nummer}` : 'Neuer Bon'}</h2>
            <div className="flex gap-1">
              <Button type="button" variant="ghost" size="sm" onClick={kundenanzeigeOeffnen}>Kundenanzeige</Button>
              <Button type="button" variant="ghost" size="sm" disabled={!kassentag.stand.data?.tag}
                onClick={() => setFenster({ art: 'kassentag' })}>Kassentag</Button>
            </div>
          </div>
          <div className="grid grid-cols-3 gap-2">
            <Button type="button" variant="outline" size="sm" onClick={() => setFenster({ art: 'offene' })}>
              Offene Bons <Badge variant="secondary" className="ml-2">{andereOffene.length}</Badge></Button>
            <Button type="button" variant="outline" size="sm" onClick={() => setFenster({ art: 'bons' })}>Rückgabe</Button>
            <Button type="button" variant="outline" size="sm" disabled={!darf || !kassentag.stand.data?.tag || kassentag.gesperrt}
              onClick={() => setFenster({ art: 'gutschein' })}>Gutschein</Button>
          </div>
          {offene.isError ? <p role="alert" className="text-sm text-status-error">Offene Bons nicht geladen: {errorMessage(offene.error)}</p> : null}
          {bon?.status === 'completed' || ruecknahme ? null : (
            <CustomerCombobox id="pos-kunde" placeholder="Ohne Kunde (Barverkauf)" disabled={!darf || kasse.laeuft || signiert}
              value={kasse.kunde ? { id: kasse.kunde.id, customer_number: '', company_name: kasse.kunde.name } : null}
              onChange={(wahl) => void kasse.kundeWaehlen(wahl ? { id: wahl.id, name: wahl.company_name } : null)} />
          )}
        </header>
        {bon?.status === 'completed' ? <div className="p-4"><Fertig key={bon.id} kasse={kasse} /></div> : (
          <>
            <div className="px-4">
              {bon ? <Positionen kasse={kasse} bearbeiten={darf && !signiert && !ruecknahme ? (position) => setFenster({ art: 'position', position }) : undefined} />
                : <p className="py-8 text-center text-sm text-muted-foreground">Artikel scannen oder antippen.</p>}
            </div>
            {ruecknahme ? <div className="p-4"><Callout variant="warning">
              Diese Rücknahme zu Bon {bon?.original_nummer} ist noch nicht abgeschlossen. Erst danach auszahlen.</Callout></div> : null}
            {signiert && !ruecknahme ? <div className="p-4"><Callout variant="warning">Dieser Bon ist bezahlt und signiert, der Abschluss fehlt noch.</Callout></div> : null}
            {/* Summe und Bezahlen bleiben bei langen Bons am unteren Rand sichtbar; es scrollt nur die Seite. */}
            <footer className="sticky bottom-0 space-y-3 rounded-b-md border-t bg-card p-4">
              {bon?.steuern.map((s) => (
                <p key={String(s.steuersatz)} className="flex justify-between text-sm text-muted-foreground">
                  <span>enthält {zahl(s.steuersatz)} % USt</span><span className="tabular-nums">{euro(s.steuer)}</span></p>
              ))}
              <p className="flex items-baseline justify-between"><span className="font-medium">Summe</span>
                <span className="text-3xl font-semibold tabular-nums" aria-live="polite">{euro(bon?.gesamt ?? 0)}</span></p>
              {ruecknahme ? (
                <>
                  <Button type="button" size="touch-xl" className="w-full" disabled={gesperrt}
                    onClick={() => void kasse.ruecknahmeFortsetzen()}>Rücknahme abschließen</Button>
                  {signiert ? null : (
                    <Button type="button" size="touch" variant="outline" className="w-full" disabled={gesperrt}
                      onClick={() => setFenster({ art: 'abbrechen' })}>Abbrechen</Button>
                  )}
                </>
              ) : signiert ? (
                <Button type="button" size="touch-xl" className="w-full" disabled={gesperrt} onClick={abschlussWiederholen}>Abschluss wiederholen</Button>
              ) : (
                <>
                  {sachkundeFehlt ? (
                    <>
                      <p className="text-sm text-status-warning">
                        Position {bon?.sachkunde.positionen.map((p) => p.position).join(', ')}: Abgabe nur mit Sachkundenachweis.</p>
                      <Button type="button" size="touch-xl" className="w-full" disabled={gesperrt}
                        onClick={() => setFenster({ art: 'sachkunde' })}>Sachkundenachweis erfassen</Button>
                    </>
                  ) : (
                    <Button type="button" size="touch-xl" className="w-full" disabled={gesperrt}
                      onClick={() => setFenster({ art: 'bezahlen' })}>Bezahlen</Button>
                  )}
                  <div className="grid grid-cols-2 gap-2">
                    <Button type="button" size="touch" variant="outline" disabled={gesperrt} onClick={() => setFenster({ art: 'parken' })}>Parken</Button>
                    <Button type="button" size="touch" variant="outline" disabled={gesperrt} onClick={() => setFenster({ art: 'abbrechen' })}>Abbrechen</Button>
                  </div>
                </>
              )}
            </footer>
          </>
        )}
      </section>
      {/* Schmale Anzeige: Der Bon steht unter den Artikeln, seine Summe bleibt erreichbar. */}
      {bon?.status === 'draft' ? (
        <Button type="button" size="touch" className="sticky bottom-2 w-full justify-between md:hidden"
          onClick={() => document.getElementById('kasse-bon')?.scrollIntoView({ behavior: 'smooth' })}>
          <span>Zum Bon · {bon.positionen.length} Pos.</span><span className="tabular-nums">{euro(bon.gesamt)}</span></Button>
      ) : null}
      {fenster?.art === 'position' ? <PositionDialog kasse={kasse} position={fenster.position} zu={zu} /> : null}
      {fenster?.art === 'bezahlen' ? <BezahlDialog kasse={kasse} zu={zu} /> : null}
      {fenster?.art === 'sachkunde' ? <SachkundeDialog kasse={kasse} zu={zu} /> : null}
      {fenster?.art === 'parken' || fenster?.art === 'abbrechen' ? <TextDialog kasse={kasse} art={fenster.art} zu={zu} /> : null}
      {fenster?.art === 'bons' ? <BonsDialog kasse={kasse} darf={darf} zu={zu} /> : null}
      {fenster?.art === 'kassentag' || fenster?.art === 'tagesabschluss' ? (
        <KassentagDialog kassentag={kassentag} darf={darf} abschluss={fenster.art === 'tagesabschluss'} notbons={notbons.anzahl} zu={zu} />
      ) : null}
      {fenster?.art === 'offene' ? <OffeneDialog kasse={kasse} offene={andereOffene} zu={zu} /> : null}
      {fenster?.art === 'gutschein' ? <GutscheinVerkaufDialog zu={zu} /> : null}
    </section>
  )
}

import { useState, type FormEvent, type ReactNode } from 'react'
import { Button } from '@/components/ui/button'
import { Checkbox } from '@/components/ui/checkbox'
import { Dialog, DialogContent, DialogDescription, DialogFooter, DialogHeader, DialogTitle } from '@/components/ui/dialog'
import { Input } from '@/components/ui/input'
import { Label } from '@/components/ui/label'
import { NativeSelect } from '@/components/ui/native-select'
import type { Kasse } from './use-kasse'
import { errorMessage } from '@/lib/record-utils'
import {
  ausCent, cent, eingabe, euro, posApi, zahl, type BonPosition, type Gutschein, type GutscheinZahlung, type OffenerBon,
  type SachkundeVorlage, type Zahlung,
} from './pos-api'

export function Feld({ id, titel, hinweis, children }: { id: string; titel: string; hinweis?: string; children: ReactNode }): JSX.Element {
  return (
    <div className="space-y-1">
      <Label htmlFor={id}>{titel}</Label>
      {children}
      {hinweis ? <p className="text-sm text-status-error" role="alert">{hinweis}</p> : null}
    </div>
  )
}

function Rahmen({ titel, text, zu, senden, children, knoepfe }: {
  titel: string; text: string; zu: () => void; senden: () => void; children: ReactNode; knoepfe: ReactNode
}): JSX.Element {
  const absenden = (ereignis: FormEvent): void => { ereignis.preventDefault(); senden() }
  return (
    <Dialog open onOpenChange={(offen) => { if (!offen) zu() }}>
      <DialogContent>
        <DialogHeader>
          <DialogTitle>{titel}</DialogTitle>
          <DialogDescription>{text}</DialogDescription>
        </DialogHeader>
        <form onSubmit={absenden} className="space-y-4">
          {children}
          <DialogFooter className="gap-2">{knoepfe}</DialogFooter>
        </form>
      </DialogContent>
    </Dialog>
  )
}

/** Schließt nach Erfolg; bei Ablehnung bleibt die Eingabe stehen (die Meldung zeigt der Ablauf). */
export const danach = async (ergebnis: Promise<boolean>, zu: () => void): Promise<void> => { if (await ergebnis) zu() }

export function PositionDialog({ kasse, position, zu }: { kasse: Kasse; position: BonPosition; zu: () => void }): JSX.Element {
  const [menge, setMenge] = useState(zahl(position.menge).replace(/\./g, ''))
  const [rabatt, setRabatt] = useState(position.rabatt_gewaehlt === null ? '' : zahl(position.rabatt_gewaehlt))
  const [charge, setCharge] = useState(position.charge ?? '')
  const mengeWert = eingabe(menge, 3)
  const mengeGueltig = mengeWert !== null && Number(mengeWert) > 0
  const rabattWert = rabatt.trim() === '' ? null : eingabe(rabatt, 2)
  const rabattGueltig = rabatt.trim() === '' || (rabattWert !== null && Number(rabattWert) <= 100)
  const letzte = kasse.bon?.positionen.length === 1
  const senden = (): void => {
    if (!mengeGueltig || !rabattGueltig || kasse.laeuft) return
    const werte = { menge: mengeWert, rabatt_prozent: rabattWert, charge: charge.trim() || null }
    void danach(kasse.positionAendern(position.position, werte), zu)
  }
  return (
    <Rahmen titel={position.bezeichnung ?? position.artikelnummer} zu={zu} senden={senden}
      text={`${position.artikelnummer} · ${euro(position.preis_brutto)} je ${position.einheit ?? 'Einheit'}`}
      knoepfe={<>
        <Button type="button" variant="destructive" size="touch" disabled={kasse.laeuft || letzte}
          title={letzte ? 'Die letzte Position wird mit dem Bon abgebrochen.' : undefined}
          onClick={() => void danach(kasse.positionEntfernen(position.position), zu)}>Entfernen</Button>
        <Button type="submit" size="touch" disabled={!mengeGueltig || !rabattGueltig || kasse.laeuft}>Übernehmen</Button>
      </>}>
      <Feld id="pos-menge" titel={`Menge (${position.einheit ?? 'Einheit'})`}
        hinweis={mengeGueltig ? undefined : 'Menge größer 0, höchstens drei Nachkommastellen.'}>
        <Input id="pos-menge" inputMode="decimal" autoFocus value={menge} onChange={(e) => setMenge(e.target.value)} />
      </Feld>
      <Feld id="pos-rabatt" titel="Rabatt in % (leer: laut Preisfindung)" hinweis={rabattGueltig ? undefined : 'Rabatt zwischen 0 und 100.'}>
        <Input id="pos-rabatt" inputMode="decimal" value={rabatt} onChange={(e) => setRabatt(e.target.value)} />
      </Feld>
      <Feld id="pos-charge" titel="Charge">
        <Input id="pos-charge" value={charge} maxLength={64} onChange={(e) => setCharge(e.target.value)} />
      </Feld>
    </Rahmen>
  )
}

const SCHEINE = [500, 1000, 2000, 5000, 10000, 20000]
const ZAHLWEGE = [['bar', 'Bar'], ['karte', 'Karte'], ['geteilt', 'Geteilt']] as const

/** Gutschein am Bon: Code pruefen, Restwert anrechnen. Eingeloest wird erst beim Bezahlen auf dem Server. */
function GutscheinFeld({ gutschein, setGutschein }: {
  gutschein: Gutschein | null; setGutschein: (gutschein: Gutschein | null) => void
}): JSX.Element {
  const [code, setCode] = useState('')
  const [prueft, setPrueft] = useState(false)
  const [fehler, setFehler] = useState<string | null>(null)
  const pruefen = async (): Promise<void> => {
    if (prueft || code.trim() === '') return
    setPrueft(true)
    setFehler(null)
    try {
      const gefunden = await posApi.gutschein(code.trim())
      if (gefunden.einloesbar) setGutschein(gefunden)
      else setFehler(`Gutschein ${gefunden.code}: ${gefunden.hinweis ?? 'nicht einlösbar.'}`)
    } catch (grund) {
      setFehler(errorMessage(grund, 'Den Gutschein gibt es nicht.'))
    } finally {
      setPrueft(false)
    }
  }
  if (gutschein) {
    return (
      <div className="flex items-center justify-between gap-2 rounded-md border p-3">
        <p className="text-sm">Gutschein <span className="font-mono">{gutschein.code}</span>: noch {euro(gutschein.restwert)}
          , gültig bis {new Date(gutschein.gueltig_bis).toLocaleDateString('de-DE')}</p>
        <Button type="button" variant="outline" onClick={() => setGutschein(null)}>Entfernen</Button>
      </div>
    )
  }
  return (
    <Feld id="pos-gutschein" titel="Gutschein (Code)" hinweis={fehler ?? undefined}>
      <div className="flex gap-2">
        <Input id="pos-gutschein" value={code} autoComplete="off" placeholder="AB2C-D3EF-4GH5"
          onChange={(e) => { setCode(e.target.value); setFehler(null) }}
          onKeyDown={(e) => { if (e.key === 'Enter') { e.preventDefault(); void pruefen() } }} />
        <Button type="button" variant="outline" disabled={prueft || code.trim() === ''} onClick={() => void pruefen()}>
          {prueft ? 'Prüft…' : 'Anrechnen'}</Button>
      </div>
    </Feld>
  )
}

export function BezahlDialog({ kasse, zu }: { kasse: Kasse; zu: () => void }): JSX.Element {
  const bonsumme = cent(kasse.bon?.gesamt ?? 0)
  const [gutschein, setGutschein] = useState<Gutschein | null>(null)
  const angerechnet = gutschein ? Math.min(cent(gutschein.restwert), bonsumme) : 0
  const gesamt = bonsumme - angerechnet
  const [art, setArt] = useState<'bar' | 'karte' | 'geteilt'>('bar')
  const [gegeben, setGegeben] = useState('')
  const [karte, setKarte] = useState('')
  const [bestaetigt, setBestaetigt] = useState(false)
  const [terminalBeleg, setTerminalBeleg] = useState('')

  const karteWert = eingabe(karte, 2)
  const karteTeil = karteWert === null ? 0 : cent(karteWert)
  const karteCent = { bar: 0, karte: gesamt, geteilt: karteTeil }[art]
  const barCent = gesamt - karteCent
  const gegebenWert = eingabe(gegeben, 2)
  const gegebenCent = gegebenWert === null ? null : cent(gegebenWert)
  const teilungGueltig = art !== 'geteilt' || (karteCent > 0 && barCent > 0)
  const barGueltig = art === 'karte' || gegeben.trim() === '' || (gegebenCent !== null && gegebenCent >= barCent)
  const gueltig = gesamt === 0 || (teilungGueltig && barGueltig && (art === 'bar' || bestaetigt))
  const rueckgeld = gegebenCent !== null && gegebenCent >= barCent ? gegebenCent - barCent : 0

  const senden = (): void => {
    if (!gueltig || kasse.laeuft) return
    const zahlungen: (Zahlung | GutscheinZahlung)[] = []
    if (gutschein) zahlungen.push({ art: 'gutschein', betrag: ausCent(angerechnet), code: gutschein.code })
    if (gesamt > 0 && art !== 'karte') zahlungen.push({ art: 'bar', betrag: ausCent(barCent) })
    if (gesamt > 0 && art !== 'bar') {
      zahlungen.push({ art: 'karte', betrag: ausCent(karteCent), ...(terminalBeleg.trim() ? { terminal_beleg: terminalBeleg.trim() } : {}) })
    }
    const erhalten = gesamt === 0 || art === 'karte' || gegebenCent === null ? null : ausCent(gegebenCent)
    void danach(kasse.bezahlen(zahlungen, erhalten), zu)
  }

  return (
    <Rahmen titel={`${euro(ausCent(bonsumme))} bezahlen`} zu={zu} senden={senden}
      text={`Bon ${kasse.bon?.nummer ?? ''}. Nach dem Bezahlen ist der Bon signiert und nicht mehr änderbar.`}
      knoepfe={<Button type="submit" size="touch-xl" className="w-full" disabled={!gueltig || kasse.laeuft}>
        {kasse.laeuft ? 'Wird gebucht…' : 'Bezahlt – Bon abschließen'}</Button>}>
      <GutscheinFeld gutschein={gutschein} setGutschein={(neu) => { setGutschein(neu); setBestaetigt(false) }} />
      {gutschein ? (
        <p className="flex justify-between text-lg font-semibold" aria-live="polite">
          <span>Noch zu zahlen</span><span className="tabular-nums">{euro(ausCent(gesamt))}</span></p>
      ) : null}
      {gesamt === 0 ? null : (<>
      <div role="group" aria-label="Zahlart" className="grid grid-cols-3 gap-2">
        {ZAHLWEGE.map(([wert, titel]) => (
          <Button key={wert} type="button" size="touch" variant={art === wert ? 'default' : 'outline'} aria-pressed={art === wert}
            onClick={() => { setArt(wert); setBestaetigt(false) }}>{titel}</Button>
        ))}
      </div>
      {art === 'geteilt' ? (
        <Feld id="pos-karte" titel="Davon mit Karte" hinweis={karte !== '' && !teilungGueltig ? 'Betrag zwischen 0 und der Bonsumme.' : undefined}>
          <Input id="pos-karte" inputMode="decimal" value={karte} onChange={(e) => { setKarte(e.target.value); setBestaetigt(false) }} />
        </Feld>
      ) : null}
      {art === 'karte' ? null : (
        <div className="space-y-2">
          <Feld id="pos-gegeben" titel={`Bar erhalten (zu zahlen ${euro(ausCent(Math.max(barCent, 0)))})`}
            hinweis={barGueltig ? undefined : 'Der Betrag reicht nicht aus.'}>
            <Input id="pos-gegeben" inputMode="decimal" autoFocus value={gegeben} placeholder="passend" onChange={(e) => setGegeben(e.target.value)} />
          </Feld>
          <div role="group" aria-label="Schnellwahl Bargeld" className="flex flex-wrap gap-2">
            {SCHEINE.filter((s) => s >= barCent).slice(0, 4).map((s) => (
              <Button key={s} type="button" variant="outline" size="touch" onClick={() => setGegeben(ausCent(s).replace('.', ','))}>{euro(ausCent(s))}</Button>
            ))}
          </div>
          <p className="flex justify-between text-lg font-semibold" aria-live="polite">
            <span>Rückgeld</span><span className="tabular-nums">{euro(ausCent(rueckgeld))}</span>
          </p>
        </div>
      )}
      {art === 'bar' ? null : (
        <div className="space-y-2">
          <p className="text-sm text-muted-foreground">Betrag am Kartenterminal eingeben: {euro(ausCent(karteCent))}</p>
          <Label className="flex min-h-touch items-center gap-3">
            <Checkbox checked={bestaetigt} onCheckedChange={(wert) => setBestaetigt(wert === true)} />
            Das Kartenterminal hat {euro(ausCent(karteCent))} bestätigt
          </Label>
          <Feld id="pos-terminal-beleg" titel="Belegnummer des Terminals (freiwillig)">
            <Input id="pos-terminal-beleg" maxLength={40} value={terminalBeleg} onChange={(e) => setTerminalBeleg(e.target.value)} />
          </Feld>
        </div>
      )}
      </>)}
    </Rahmen>
  )
}

const ABHOLER = [
  { value: 'erwerber', label: 'Erwerber selbst' },
  { value: 'angehoerige_mitarbeiter', label: 'Angehörige oder Mitarbeiter' },
  { value: 'beauftragter', label: 'Beauftragter mit Vollmacht' },
]

export function SachkundeDialog({ kasse, zu }: { kasse: Kasse; zu: () => void }): JSX.Element {
  const [vorlage, setVorlage] = useState<SachkundeVorlage>({
    inhaber_name: '', nachweis_nr: '', ausstellende_stelle: '', ausweis_geprueft: false, abholer: 'erwerber', vollmacht_geprueft: false,
  })
  const setze = (werte: Partial<SachkundeVorlage>): void => setVorlage((alt) => ({ ...alt, ...werte }))
  const vollstaendig = Boolean(vorlage.inhaber_name.trim() && vorlage.nachweis_nr.trim() && vorlage.ausstellende_stelle.trim())
  const gueltig = vollstaendig && vorlage.ausweis_geprueft && (vorlage.abholer !== 'beauftragter' || vorlage.vollmacht_geprueft)
  return (
    <Rahmen titel="Sachkundenachweis erfassen" zu={zu}
      text="Mittel für berufliche Anwender: Nachweis und Ausweis vorlegen lassen. Es wird keine Ausweiskopie gespeichert."
      senden={() => { if (gueltig && !kasse.laeuft) void danach(kasse.sachkunde(vorlage), zu) }}
      knoepfe={<Button type="submit" size="touch" disabled={!gueltig || kasse.laeuft}>Nachweis übernehmen</Button>}>
      <Feld id="psm-name" titel="Name im Nachweis">
        <Input id="psm-name" autoFocus autoComplete="off" maxLength={200} value={vorlage.inhaber_name} onChange={(e) => setze({ inhaber_name: e.target.value })} />
      </Feld>
      <Feld id="psm-nr" titel="Nachweis-Nr.">
        <Input id="psm-nr" autoComplete="off" maxLength={60} value={vorlage.nachweis_nr} onChange={(e) => setze({ nachweis_nr: e.target.value })} />
      </Feld>
      <Feld id="psm-stelle" titel="Ausstellende Stelle">
        <Input id="psm-stelle" autoComplete="off" maxLength={200} value={vorlage.ausstellende_stelle} onChange={(e) => setze({ ausstellende_stelle: e.target.value })} />
      </Feld>
      <Feld id="psm-abholer" titel="Abholer">
        <NativeSelect id="psm-abholer" value={vorlage.abholer} options={ABHOLER}
          onValueChange={(wert) => setze({ abholer: wert as SachkundeVorlage['abholer'], vollmacht_geprueft: false })} />
      </Feld>
      <Label className="flex min-h-touch items-center gap-3">
        <Checkbox checked={vorlage.ausweis_geprueft} onCheckedChange={(wert) => setze({ ausweis_geprueft: wert === true })} />
        Ausweis geprüft, Name stimmt überein
      </Label>
      {vorlage.abholer === 'beauftragter' ? (
        <Label className="flex min-h-touch items-center gap-3">
          <Checkbox checked={vorlage.vollmacht_geprueft} onCheckedChange={(wert) => setze({ vollmacht_geprueft: wert === true })} />
          Vollmacht geprüft
        </Label>
      ) : null}
    </Rahmen>
  )
}

const GRUENDE = ['Kunde kauft nicht', 'Falsch erfasst', 'Zahlung nicht möglich']

export function TextDialog({ kasse, art, zu }: { kasse: Kasse; art: 'parken' | 'abbrechen'; zu: () => void }): JSX.Element {
  const [text, setText] = useState('')
  const parken = art === 'parken'
  const gueltig = parken || text.trim().length >= 3
  const senden = (): void => {
    if (gueltig && !kasse.laeuft) void danach(parken ? kasse.parken(text) : kasse.abbrechen(text), zu)
  }
  return (
    <Rahmen titel={parken ? 'Bon parken' : 'Bon abbrechen'} zu={zu} senden={senden}
      text={parken ? 'Der Bon bleibt offen und lässt sich über „Offene Bons“ fortsetzen.' : 'Der Abbruch wird signiert; Bon und Nummer bleiben erhalten.'}
      knoepfe={<Button type="submit" size="touch" variant={parken ? 'default' : 'destructive'} disabled={!gueltig || kasse.laeuft}>
        {parken ? 'Parken' : 'Bon abbrechen'}</Button>}>
      <Feld id="pos-text" titel={parken ? 'Notiz zum Wiederfinden' : 'Grund'}>
        <Input id="pos-text" autoFocus maxLength={200} value={text} onChange={(e) => setText(e.target.value)} />
      </Feld>
      {parken ? null : (
        <div className="flex flex-wrap gap-2">
          {GRUENDE.map((grund) => <Button key={grund} type="button" variant="outline" onClick={() => setText(grund)}>{grund}</Button>)}
        </div>
      )}
    </Rahmen>
  )
}

export function OffeneDialog({ kasse, offene, zu }: { kasse: Kasse; offene: OffenerBon[]; zu: () => void }): JSX.Element {
  return (
    <Dialog open onOpenChange={(offen) => { if (!offen) zu() }}>
      <DialogContent className="max-h-[90dvh] overflow-y-auto">
        <DialogHeader>
          <DialogTitle>Offene Bons</DialogTitle>
          <DialogDescription>Der gerade geöffnete Bon bleibt beim Wechsel offen.</DialogDescription>
        </DialogHeader>
        {offene.length === 0 ? <p className="text-sm text-muted-foreground">Es sind keine weiteren Bons offen.</p> : null}
        <ul className="divide-y">
          {offene.map((o) => (
            <li key={o.id}>
              <Button type="button" variant="ghost" className="h-auto min-h-14 w-full justify-between gap-4 text-left" disabled={kasse.laeuft}
                onClick={() => void danach(kasse.oeffnen(o.id), zu)}>
                <span>
                  <span className="block font-semibold">{o.notiz ?? o.kunde ?? o.doc_number}</span>
                  <span className="block text-sm text-muted-foreground">
                    {o.doc_number} · {new Date(o.created_at).toLocaleString('de-DE', { dateStyle: 'short', timeStyle: 'short' })} · {o.positionen} Pos.
                    {o.art === 'verkauf' ? '' : ' · Rücknahme nicht abgeschlossen'}
                    {o.signiert && o.art === 'verkauf' ? ' · bezahlt, Abschluss fehlt' : ''}
                  </span>
                </span>
                <span className="tabular-nums">{euro(o.total_gross)}</span>
              </Button>
            </li>
          ))}
        </ul>
      </DialogContent>
    </Dialog>
  )
}

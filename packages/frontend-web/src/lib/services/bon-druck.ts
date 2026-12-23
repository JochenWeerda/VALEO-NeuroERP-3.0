/**
 * Bondruck mit den Pflichtangaben nach § 6 KassenSichV: ESC/POS-Drucker per WebUSB oder WebSerial, sonst Browserdruck.
 *
 * Gedruckt wird nur, was der Server als bezahlten Bon liefert. Der Prüfwert steht ungekürzt auf dem Bon, zusätzlich der
 * QR-Code der TSE.
 */
import { createElement } from 'react'
import { escapeHtml } from '@/lib/export-utils'
import type { Bon, BonBeleg, Dezimal, GutscheinDruck, Notbon, Tagesabschluss } from '@/components/mask-builder/specialized/pos/pos-api'

type Endpunkt = { direction?: string; endpointNumber: number }
type UsbGeraet = {
  configuration?: { interfaces?: { interfaceNumber: number; alternate: { endpoints: Endpunkt[] } }[] }
  open(): Promise<void>
  selectConfiguration(_wert: number): Promise<void>
  claimInterface(_nummer: number): Promise<void>
  transferOut(_endpunkt: number, _daten: Uint8Array): Promise<unknown>
  close(): Promise<void>
}
type SeriellerPort = {
  writable?: { getWriter(): WritableStreamDefaultWriter<Uint8Array> } | null
  open(_optionen: { baudRate: number }): Promise<void>
}
type GeraeteNavigator = Navigator & {
  usb?: { requestDevice(_o: { filters: { vendorId: number }[] }): Promise<UsbGeraet> }
  serial?: { requestPort(_o: { filters: object[] }): Promise<SeriellerPort> }
}

const ESC = 0x1b
const GS = 0x1d
const BREITE = 42
/** Epson, Star Micronics, Bixolon, Citizen */
const DRUCKER = [0x04b8, 0x0519, 0x0dd4, 0x1fc9].map((vendorId) => ({ vendorId }))
const ZAHLART: Record<string, string> = { bar: 'Bar', karte: 'Karte', gutschein: 'Gutschein' }

const betrag = (wert: Dezimal | null): string =>
  Number(wert ?? 0).toLocaleString('de-DE', { minimumFractionDigits: 2, maximumFractionDigits: 2 })
const menge = (wert: Dezimal): string => Number(wert).toLocaleString('de-DE', { maximumFractionDigits: 3 })
const zeit = (wert: string | null): string => (wert ? new Date(wert).toLocaleString('de-DE') : '–')

export type BonZeile = { art: 'mitte' | 'zeile' | 'paar' | 'summe' | 'klein' | 'trenner'; links: string; rechts?: string }

export type Druckart = { nachdruck?: boolean }
type Druckstueck = { titel: string; zeilen: BonZeile[]; qr: string | null }

function kopfzeilen(v: BonBeleg['verkaeufer']): BonZeile[] {
  return [v.name, v.strasse, [v.plz, v.ort].filter(Boolean).join(' '), v.steuernummer ? `Steuernummer ${v.steuernummer}` : null,
    v.ust_id ? `USt-IdNr. ${v.ust_id}` : null].filter((text): text is string => Boolean(text)).map((links) => ({ art: 'mitte', links }))
}

/** Inhalt des Bons, unabhängig vom Drucker: Browser und Bondrucker zeigen dieselben Angaben. */
export function bonZeilen(b: BonBeleg, { nachdruck = false }: Druckart = {}): BonZeile[] {
  const zeilen = kopfzeilen(b.verkaeufer)
  const paar = (links: string, rechts: string): void => { zeilen.push({ art: 'paar', links, rechts }) }
  const trenner = (): void => { zeilen.push({ art: 'trenner', links: '' }) }
  trenner()
  if (nachdruck) zeilen.push({ art: 'mitte', links: '*** NACHDRUCK ***' })
  if (b.art !== 'verkauf') zeilen.push({ art: 'mitte', links: b.art === 'storno' ? 'STORNO' : 'RÜCKGABE' })
  paar('Bon', b.nummer)
  paar('Datum', zeit(b.tse?.ende ?? null))
  if (b.kunde) paar('Kunde', b.kunde)
  if (b.original_nummer) paar('Zu Bon', b.original_nummer)
  if (b.grund) paar('Grund', b.grund)
  trenner()
  for (const p of b.positionen) {
    zeilen.push({ art: 'zeile', links: p.bezeichnung ?? p.artikelnummer })
    const rabatt = Number(p.rabatt_prozent) > 0 ? ` -${menge(p.rabatt_prozent)} %` : ''
    paar(`  ${menge(p.menge)} ${p.einheit ?? ''} x ${betrag(p.preis_brutto)}${rabatt}`, `${betrag(p.gesamt_brutto)} (${menge(p.steuersatz)} %)`)
  }
  trenner()
  zeilen.push({ art: 'summe', links: 'Summe EUR', rechts: betrag(b.gesamt) })
  for (const z of b.zahlungen) {
    paar(z.code ? `${ZAHLART[z.art] ?? z.art} ${z.code}` : ZAHLART[z.art] ?? z.art, betrag(z.betrag))
    if (z.terminal_beleg) zeilen.push({ art: 'zeile', links: `  Terminal-Beleg ${z.terminal_beleg}` })
  }
  if (b.gegeben !== null) {
    paar('Bar erhalten', betrag(b.gegeben))
    paar('Rückgeld', betrag(b.rueckgeld))
  }
  trenner()
  for (const s of b.steuern) {
    paar(`${menge(s.steuersatz)} % USt`, `netto ${betrag(s.netto)}  USt ${betrag(s.steuer)}`)
  }
  return [...zeilen, ...tseZeilen(b.tse)]
}

/** TSE-Angaben nach § 6 KassenSichV; im Ausfall nur Zeit und Kasse. */
function tseZeilen(tse: Bon['tse']): BonZeile[] {
  if (!tse) return []
  const zeilen: BonZeile[] = [{ art: 'trenner', links: '' }]
  if (tse.simuliert) {
    zeilen.push({ art: 'mitte', links: 'TESTBELEG' })
    zeilen.push({ art: 'mitte', links: tse.umgebung === 'TEST'
      ? 'TESTBETRIEB - Sandbox-TSE, kein Kassenbeleg'
      : 'TESTBETRIEB - simulierte TSE, kein Kassenbeleg' })
  }
  const angaben: readonly (readonly [string, string | number | null])[] = tse.ausfall
    ? [['Beginn', zeit(tse.beginn)], ['Ende', zeit(tse.ende)], ['Kasse', tse.kasse]]
    : [['Beginn', zeit(tse.beginn)], ['Ende', zeit(tse.ende)], ['Transaktion', tse.transaktionsnummer], ['Kasse', tse.kasse],
        ['Seriennummer TSE', tse.seriennummer], ['Signaturzähler', tse.signaturzaehler], ['Prüfwert', tse.signatur]]
  if (tse.ausfall) zeilen.push({ art: 'mitte', links: 'TSE AUSGEFALLEN - Beleg ohne Signatur' })
  for (const [titel, wert] of angaben) zeilen.push({ art: 'klein', links: `${titel}: ${wert ?? '–'}` })
  return zeilen
}

/** Verkaufter Gutschein: Code und Wert für den Kunden, zugleich Beleg des Verkaufs mit TSE-Angaben. */
export function gutscheinZeilen(g: GutscheinDruck, { nachdruck = false }: Druckart = {}): BonZeile[] {
  const trenner: BonZeile = { art: 'trenner', links: '' }
  return [
    ...kopfzeilen(g.verkaeufer), trenner,
    ...(nachdruck ? [{ art: 'mitte', links: '*** NACHDRUCK ***' } as const] : []),
    { art: 'mitte', links: 'GUTSCHEIN' },
    { art: 'summe', links: 'Wert EUR', rechts: betrag(g.wert) },
    { art: 'mitte', links: g.code },
    { art: 'paar', links: 'Gültig bis', rechts: new Date(`${g.gueltig_bis}T12:00:00`).toLocaleDateString('de-DE') },
    { art: 'klein', links: 'Einlösbar für alle Waren; nicht steuerbar (Mehrzweckgutschein).' }, trenner,
    { art: 'paar', links: 'Verkauft', rechts: zeit(g.ausgegeben_am) },
    ...g.zahlungen.map((z): BonZeile => ({ art: 'paar', links: ZAHLART[z.art] ?? z.art, rechts: betrag(z.betrag) })),
    ...tseZeilen(g.tse),
  ]
}

/** Notbon ohne Netz: was der Kunde bezahlt hat; der Server bucht ihn später nach (ohne TSE). */
export function notbonZeilen(n: Notbon): BonZeile[] {
  const zeilen: BonZeile[] = [{ art: 'mitte', links: 'NOTBON - Netzausfall' }, { art: 'mitte', links: 'ohne TSE, wird nachgebucht' },
    { art: 'trenner', links: '' }, { art: 'paar', links: 'Datum', rechts: zeit(n.zeit) }, { art: 'paar', links: 'Kennung', rechts: n.kennung.slice(0, 13) },
    { art: 'trenner', links: '' }]
  let summe = 0
  for (const p of n.positionen) {
    const gesamt = Math.round(Number(p.menge) * Number(p.preis_brutto) * 100)
    summe += gesamt
    zeilen.push({ art: 'zeile', links: p.bezeichnung }, { art: 'paar', links: `  ${menge(p.menge)} ${p.einheit ?? ''} x ${betrag(p.preis_brutto)}`, rechts: betrag(gesamt / 100) })
  }
  zeilen.push({ art: 'trenner', links: '' }, { art: 'summe', links: 'Summe EUR', rechts: betrag(summe / 100) })
  for (const z of n.zahlungen) zeilen.push({ art: 'paar', links: ZAHLART[z.art] ?? z.art, rechts: betrag(z.betrag) })
  if (n.gegeben !== null) {
    zeilen.push({ art: 'paar', links: 'Bar erhalten', rechts: betrag(n.gegeben) },
      { art: 'paar', links: 'Rückgeld', rechts: betrag(Number(n.gegeben) - summe / 100) })
  }
  return zeilen
}

/** Tagesabschluss (Z-Bon): was der Server gerechnet und der Kassierer gezählt hat. */
export function zBonZeilen(z: Tagesabschluss): BonZeile[] {
  const trenner: BonZeile = { art: 'trenner', links: '' }
  const paare = (werte: readonly (readonly [string, string])[]): BonZeile[] => werte.map(([links, rechts]) => ({ art: 'paar', links, rechts }))
  const texte = (werte: [string, string | null][]): BonZeile[] =>
    werte.filter(([, wert]) => wert).map(([titel, wert]) => ({ art: 'klein', links: `${titel}: ${wert ?? ''}` }))
  return [
    ...kopfzeilen(z.verkaeufer), trenner,
    { art: 'mitte', links: `TAGESABSCHLUSS Z-NR. ${z.z_nr ?? '–'}` },
    ...(z.simuliert ? [{ art: 'mitte', links: 'TESTBELEG' } as const,
      { art: 'mitte', links: 'TESTBETRIEB - Test-TSE, nicht gebucht' } as const] : []),
    ...paare([['Kassentag', new Date(`${z.datum}T12:00:00`).toLocaleDateString('de-DE')], ['Kasse', z.kasse_id],
      ['Beleg', z.z_bon_nr ?? '–'], ['Vorgänge', String(z.vorgaenge ?? 0)]]),
    ...(z.ohne_tse ? paare([['davon ohne TSE', String(z.ohne_tse)]]) : []), trenner,
    { art: 'summe', links: 'Umsatz EUR', rechts: betrag(z.umsatz_brutto_eur) },
    ...paare([['davon bar', betrag(z.umsatz_bar)], ['davon Karte', betrag(z.umsatz_karte)]]),
    ...(Number(z.gutscheine_ausgegeben ?? 0) || Number(z.gutscheine_eingeloest ?? 0)
      ? paare([['davon Gutscheine verkauft', betrag(z.gutscheine_ausgegeben ?? 0)],
          ['mit Gutschein bezahlt', betrag(z.gutscheine_eingeloest ?? 0)]]) : []),
    ...paare(Object.entries(z.steuern ?? {}).map(([satz, brutto]) => [`brutto zu ${menge(satz)} % USt`, betrag(brutto)] as const)), trenner,
    ...paare([['Anfangsbestand', betrag(z.anfangsbestand)], ['+ Bareinnahmen', betrag(z.umsatz_bar)], ['+ Einlagen', betrag(z.einlagen)],
      ['- Entnahmen', betrag(z.entnahmen)]]),
    { art: 'summe', links: 'Bestand Soll', rechts: betrag(z.soll_bestand) },
    ...paare([['Gezählt', betrag(z.gezaehlt)], ['Differenz', betrag(z.differenz)]]),
    ...texte([['Kassenschnitt Karte', z.karte_abgerechnet === null ? null : betrag(z.karte_abgerechnet)], ['Begründung', z.begruendung]]), trenner,
    ...texte([['Abgeschlossen von', z.abgeschlossen_von], ['Abgeschlossen am', zeit(z.abgeschlossen_am)]]),
  ]
}

const bonStueck = (b: BonBeleg, art?: Druckart): Druckstueck =>
  ({ titel: `Bon ${b.nummer}`, zeilen: bonZeilen(b, art), qr: b.tse?.qr_code ?? null })
const zBonStueck = (z: Tagesabschluss): Druckstueck => ({ titel: `Z-Bon ${z.z_bon_nr ?? z.datum}`, zeilen: zBonZeilen(z), qr: null })
const notbonStueck = (n: Notbon): Druckstueck => ({ titel: 'Notbon', zeilen: notbonZeilen(n), qr: null })
const gutscheinStueck = (g: GutscheinDruck, art?: Druckart): Druckstueck =>
  ({ titel: `Gutschein ${g.code}`, zeilen: gutscheinZeilen(g, art), qr: g.tse?.qr_code ?? null })

// ── ESC/POS ───────────────────────────────────────────────────────────────────

/** WPC1252: Umlaute wie Latin-1, Euro auf 0x80; Unbekanntes wird als Fragezeichen gedruckt. */
function bytes(text: string): number[] {
  return Array.from(text, (z) => {
    const code = z.codePointAt(0) ?? 0x3f
    if (code === 0x20ac) return 0x80
    if (code === 0x2013) return 0x96
    return code < 0x80 || (code >= 0xa0 && code < 0x100) ? code : 0x3f
  })
}

function umbrechen(text: string): string[] {
  const teile = text.match(new RegExp(`.{1,${BREITE}}`, 'gu'))
  return teile ?? ['']
}

function qrBefehl(inhalt: string): number[] {
  const daten = bytes(inhalt)
  const laenge = daten.length + 3
  return [
    GS, 0x28, 0x6b, 4, 0, 0x31, 0x41, 0x32, 0, // Modell 2
    GS, 0x28, 0x6b, 3, 0, 0x31, 0x43, 4, // Punktgröße
    GS, 0x28, 0x6b, 3, 0, 0x31, 0x45, 0x30, // Fehlerkorrektur L
    GS, 0x28, 0x6b, laenge & 0xff, laenge >> 8, 0x31, 0x50, 0x30, ...daten,
    GS, 0x28, 0x6b, 3, 0, 0x31, 0x51, 0x30,
  ]
}

export const bonBytes = (b: BonBeleg, art?: Druckart): Uint8Array => alsBytes(bonStueck(b, art))

function alsBytes(stueck: Druckstueck): Uint8Array {
  const aus: number[] = [ESC, 0x40, ESC, 0x74, 16] // Grundstellung, Zeichensatz WPC1252
  const schreibe = (text: string): void => { aus.push(...bytes(text), 0x0a) }
  for (const z of stueck.zeilen) {
    if (z.art === 'trenner') schreibe('-'.repeat(BREITE))
    else if (z.art === 'paar' || z.art === 'summe') {
      const rechts = z.rechts ?? ''
      if (z.art === 'summe') aus.push(ESC, 0x45, 1)
      const zeilen = z.links.length + rechts.length + 1 > BREITE ? [z.links, ''] : [z.links]
      if (zeilen.length > 1) umbrechen(z.links).forEach(schreibe)
      const letzte = zeilen.length > 1 ? '' : z.links
      schreibe(letzte + rechts.padStart(BREITE - letzte.length))
      if (z.art === 'summe') aus.push(ESC, 0x45, 0)
    } else {
      aus.push(ESC, 0x61, z.art === 'mitte' ? 1 : 0)
      umbrechen(z.links).forEach(schreibe)
      aus.push(ESC, 0x61, 0)
    }
  }
  if (stueck.qr) aus.push(ESC, 0x61, 1, ...qrBefehl(stueck.qr), 0x0a, ESC, 0x61, 0)
  aus.push(0x0a, 0x0a, 0x0a, GS, 0x56, 1)
  return new Uint8Array(aus)
}

// ── Browserdruck ──────────────────────────────────────────────────────────────

async function qrSvg(inhalt: string): Promise<string> {
  const [{ renderToStaticMarkup }, { QRCodeSVG }] = await Promise.all([import('react-dom/server'), import('qrcode.react')])
  return renderToStaticMarkup(createElement(QRCodeSVG, { value: inhalt, size: 140, level: 'L' }))
}

export const bonHtml = (b: BonBeleg, art?: Druckart): Promise<string> => alsHtml(bonStueck(b, art))

async function alsHtml(stueck: Druckstueck): Promise<string> {
  const inhalt = stueck.zeilen.map((z) => {
    if (z.art === 'trenner') return '<hr>'
    const rechts = z.rechts === undefined ? '' : `<span>${escapeHtml(z.rechts)}</span>`
    return `<div class="${z.art}"><span>${escapeHtml(z.links)}</span>${rechts}</div>`
  }).join('')
  const qr = stueck.qr ? `<div class="mitte">${await qrSvg(stueck.qr)}</div>` : ''
  return `<!DOCTYPE html><html lang="de"><head><meta charset="utf-8"><title>${escapeHtml(stueck.titel)}</title><style>
    @page { size: 80mm auto; margin: 4mm; }
    body { font: 12px 'Courier New', monospace; width: 72mm; margin: 0; color: #000; }
    hr { border: 0; border-top: 1px dashed #000; }
    .paar, .summe { display: flex; justify-content: space-between; gap: 8px; }
    .paar span:first-child { white-space: pre-wrap; } .summe { font-weight: bold; font-size: 15px; }
    .mitte { text-align: center; } .klein { font-size: 10px; overflow-wrap: anywhere; }
  </style></head><body>${inhalt}${qr}</body></html>`
}

/** Eigener Rahmen statt neuem Fenster: kein Popup-Blocker, die Kasse bleibt im Vordergrund. */
async function browserDruck(stueck: Druckstueck): Promise<void> {
  const html = await alsHtml(stueck)
  const rahmen = document.createElement('iframe')
  rahmen.title = stueck.titel
  rahmen.setAttribute('aria-hidden', 'true')
  rahmen.style.cssText = 'position:fixed;width:0;height:0;border:0'
  rahmen.srcdoc = html
  await new Promise<void>((fertig, fehler) => {
    rahmen.onload = () => fertig()
    rahmen.onerror = () => fehler(new Error('Der Bon konnte nicht zum Druck aufbereitet werden.'))
    document.body.appendChild(rahmen)
  })
  const fenster = rahmen.contentWindow
  if (!fenster) {
    rahmen.remove()
    throw new Error('Der Browser erlaubt keinen Druck.')
  }
  fenster.addEventListener('afterprint', () => rahmen.remove())
  fenster.focus()
  fenster.print()
}

// ── Drucker ───────────────────────────────────────────────────────────────────

/** Kein Gerät gewählt ist eine Entscheidung am Gerätedialog, kein Fehler. */
const abgebrochen = (fehler: unknown): boolean => fehler instanceof DOMException && fehler.name === 'NotFoundError'

export class BonDrucker {
  private sende: ((_daten: Uint8Array) => Promise<unknown>) | null = null

  get verbunden(): boolean {
    return this.sende !== null
  }

  /** Bondrucker wählen; `false`, wenn keiner gewählt wurde oder der Browser keine Geräte anbietet. */
  async verbinden(): Promise<boolean> {
    const geraete = navigator as GeraeteNavigator
    try {
      if (geraete.usb) {
        const drucker = await geraete.usb.requestDevice({ filters: DRUCKER })
        await drucker.open()
        await drucker.selectConfiguration(1)
        const schnittstelle = drucker.configuration?.interfaces?.[0]
        const ausgang = schnittstelle?.alternate.endpoints.find((e) => e.direction === 'out')
        if (!schnittstelle || !ausgang) {
          await drucker.close()
          throw new Error('Das gewählte Gerät ist kein Bondrucker.')
        }
        await drucker.claimInterface(schnittstelle.interfaceNumber)
        this.sende = (daten) => drucker.transferOut(ausgang.endpointNumber, daten)
        return true
      }
    } catch (fehler) {
      if (!abgebrochen(fehler)) throw fehler
    }
    try {
      if (geraete.serial) {
        const port = await geraete.serial.requestPort({ filters: [] })
        await port.open({ baudRate: 9600 })
        const schreiber = port.writable?.getWriter()
        if (!schreiber) throw new Error('Der serielle Drucker nimmt keine Daten an.')
        this.sende = (daten) => schreiber.write(daten)
        return true
      }
    } catch (fehler) {
      if (!abgebrochen(fehler)) throw fehler
    }
    return false
  }

  /** Bon drucken: am verbundenen Bondrucker, sonst über den Druckdialog des Browsers. */
  drucken(b: BonBeleg, art?: Druckart): Promise<void> {
    return this.ausgeben(bonStueck(b, art))
  }

  druckeZBon(z: Tagesabschluss): Promise<void> {
    return this.ausgeben(zBonStueck(z))
  }

  druckeNotbon(n: Notbon): Promise<void> {
    return this.ausgeben(notbonStueck(n))
  }

  druckeGutschein(g: GutscheinDruck, art?: Druckart): Promise<void> {
    return this.ausgeben(gutscheinStueck(g, art))
  }

  /**
   * Schublade am Bondrucker öffnen (ESC p, Anschluss 2, 50 ms an, 250 ms aus). `false` ohne verbundenen Bondrucker:
   * Der Browserdruck kann keine Schublade öffnen, das sagt die Kasse statt eine Öffnung vorzutäuschen.
   */
  async schubladeOeffnen(): Promise<boolean> {
    if (!this.sende) return false
    try {
      await this.sende(new Uint8Array([ESC, 0x70, 0, 25, 125]))
      return true
    } catch (fehler) {
      this.sende = null
      throw fehler
    }
  }

  private async ausgeben(stueck: Druckstueck): Promise<void> {
    if (!this.sende) return browserDruck(stueck)
    try {
      await this.sende(alsBytes(stueck))
    } catch (fehler) {
      this.sende = null // Gerät weg: der nächste Versuch druckt über den Browser
      throw fehler
    }
  }
}

export const bonDrucker = new BonDrucker()

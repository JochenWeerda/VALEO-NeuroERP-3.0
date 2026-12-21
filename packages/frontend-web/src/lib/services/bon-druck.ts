/**
 * Bondruck mit den Pflichtangaben nach § 6 KassenSichV: ESC/POS-Drucker per WebUSB oder WebSerial, sonst Browserdruck.
 *
 * Gedruckt wird nur, was der Server als bezahlten Bon liefert. Der Prüfwert steht ungekürzt auf dem Bon, zusätzlich der
 * QR-Code der TSE.
 */
import { createElement } from 'react'
import { escapeHtml } from '@/lib/export-utils'
import type { BonBeleg, Dezimal } from '@/components/mask-builder/specialized/pos/pos-api'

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
const ZAHLART: Record<string, string> = { bar: 'Bar', karte: 'Karte' }

const betrag = (wert: Dezimal | null): string =>
  Number(wert ?? 0).toLocaleString('de-DE', { minimumFractionDigits: 2, maximumFractionDigits: 2 })
const menge = (wert: Dezimal): string => Number(wert).toLocaleString('de-DE', { maximumFractionDigits: 3 })
const zeit = (wert: string | null): string => (wert ? new Date(wert).toLocaleString('de-DE') : '–')

export type BonZeile = { art: 'mitte' | 'zeile' | 'paar' | 'summe' | 'klein' | 'trenner'; links: string; rechts?: string }

export type Druckart = { nachdruck?: boolean }

/** Inhalt des Bons, unabhängig vom Drucker: Browser und Bondrucker zeigen dieselben Angaben. */
export function bonZeilen(b: BonBeleg, { nachdruck = false }: Druckart = {}): BonZeile[] {
  const zeilen: BonZeile[] = []
  const paar = (links: string, rechts: string): void => { zeilen.push({ art: 'paar', links, rechts }) }
  const trenner = (): void => { zeilen.push({ art: 'trenner', links: '' }) }
  const v = b.verkaeufer
  for (const text of [v.name, v.strasse, [v.plz, v.ort].filter(Boolean).join(' '),
    v.steuernummer ? `Steuernummer ${v.steuernummer}` : null, v.ust_id ? `USt-IdNr. ${v.ust_id}` : null]) {
    if (text) zeilen.push({ art: 'mitte', links: text })
  }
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
  for (const z of b.zahlungen) paar(ZAHLART[z.art] ?? z.art, betrag(z.betrag))
  if (b.gegeben !== null) {
    paar('Bar erhalten', betrag(b.gegeben))
    paar('Rückgeld', betrag(b.rueckgeld))
  }
  trenner()
  for (const s of b.steuern) {
    paar(`${menge(s.steuersatz)} % USt`, `netto ${betrag(s.netto)}  USt ${betrag(s.steuer)}`)
  }
  if (b.tse) {
    trenner()
    if (b.tse.simuliert) zeilen.push({ art: 'mitte', links: 'TESTBETRIEB - simulierte TSE, kein Kassenbeleg' })
    for (const [titel, wert] of [
      ['Beginn', zeit(b.tse.beginn)], ['Ende', zeit(b.tse.ende)], ['Transaktion', b.tse.transaktionsnummer], ['Kasse', b.tse.kasse],
      ['Seriennummer TSE', b.tse.seriennummer], ['Signaturzähler', b.tse.signaturzaehler], ['Prüfwert', b.tse.signatur],
    ] as const) {
      zeilen.push({ art: 'klein', links: `${titel}: ${wert ?? '–'}` })
    }
  }
  return zeilen
}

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

export function bonBytes(b: BonBeleg, art?: Druckart): Uint8Array {
  const aus: number[] = [ESC, 0x40, ESC, 0x74, 16] // Grundstellung, Zeichensatz WPC1252
  const schreibe = (text: string): void => { aus.push(...bytes(text), 0x0a) }
  for (const z of bonZeilen(b, art)) {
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
  if (b.tse?.qr_code) aus.push(ESC, 0x61, 1, ...qrBefehl(b.tse.qr_code), 0x0a, ESC, 0x61, 0)
  aus.push(0x0a, 0x0a, 0x0a, GS, 0x56, 1)
  return new Uint8Array(aus)
}

// ── Browserdruck ──────────────────────────────────────────────────────────────

async function qrSvg(inhalt: string): Promise<string> {
  const [{ renderToStaticMarkup }, { QRCodeSVG }] = await Promise.all([import('react-dom/server'), import('qrcode.react')])
  return renderToStaticMarkup(createElement(QRCodeSVG, { value: inhalt, size: 140, level: 'L' }))
}

export async function bonHtml(b: BonBeleg, art?: Druckart): Promise<string> {
  const inhalt = bonZeilen(b, art).map((z) => {
    if (z.art === 'trenner') return '<hr>'
    const rechts = z.rechts === undefined ? '' : `<span>${escapeHtml(z.rechts)}</span>`
    return `<div class="${z.art}"><span>${escapeHtml(z.links)}</span>${rechts}</div>`
  }).join('')
  const qr = b.tse?.qr_code ? `<div class="mitte">${await qrSvg(b.tse.qr_code)}</div>` : ''
  return `<!DOCTYPE html><html lang="de"><head><meta charset="utf-8"><title>Bon ${escapeHtml(b.nummer)}</title><style>
    @page { size: 80mm auto; margin: 4mm; }
    body { font: 12px 'Courier New', monospace; width: 72mm; margin: 0; color: #000; }
    hr { border: 0; border-top: 1px dashed #000; }
    .paar, .summe { display: flex; justify-content: space-between; gap: 8px; }
    .paar span:first-child { white-space: pre-wrap; } .summe { font-weight: bold; font-size: 15px; }
    .mitte { text-align: center; } .klein { font-size: 10px; overflow-wrap: anywhere; }
  </style></head><body>${inhalt}${qr}</body></html>`
}

/** Eigener Rahmen statt neuem Fenster: kein Popup-Blocker, die Kasse bleibt im Vordergrund. */
async function browserDruck(b: BonBeleg, art?: Druckart): Promise<void> {
  const html = await bonHtml(b, art)
  const rahmen = document.createElement('iframe')
  rahmen.title = `Bon ${b.nummer}`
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
  async drucken(b: BonBeleg, art?: Druckart): Promise<void> {
    if (!this.sende) return browserDruck(b, art)
    try {
      await this.sende(bonBytes(b, art))
    } catch (fehler) {
      this.sende = null // Gerät weg: der nächste Versuch druckt über den Browser
      throw fehler
    }
  }
}

export const bonDrucker = new BonDrucker()

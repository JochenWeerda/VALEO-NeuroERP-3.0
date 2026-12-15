/**
 * Neuanlage mit Ruecksprung (Nutzervorgabe 02.12.2026): Aus einem Beleg heraus einen Partner oder Artikel anlegen und
 * nach dem Speichern mit dem neuen Datensatz in den Beleg zurueckkehren.
 *
 * Ablauf: Der Beleg merkt sich seinen Entwurf (sessionStorage, nur dieser Tab) und springt in die Stammanlage mit
 * ``zurueck`` (Pfad des Belegs) und ``zurueckFeld`` (Bezugsfeld). Die Stammanlage kehrt nach dem Speichern dorthin
 * zurueck und haengt ``uebernahme``, ``uebernahmeId`` und ``uebernahmeLabel`` an. Der Beleg stellt den Entwurf wieder
 * her und setzt den neuen Bezug. Der Server prueft den Bezug beim Speichern des Belegs wie jede andere Auswahl.
 */

const ENTWURF_PREFIX = 'valeo:beleg-entwurf:'
const UEBERNAHME_PARAMETER = ['uebernahme', 'uebernahmeId', 'uebernahmeLabel'] as const

/** Nur interne Pfade (kein Protokoll, kein ``//``, kein Backslash, keine Steuerzeichen). */
export function istInternerPfad(pfad: string | null | undefined): pfad is string {
  return Boolean(pfad && pfad.startsWith('/') && !pfad.startsWith('//') && !pfad.includes('\\')
    && !Array.from(pfad).some(zeichen => zeichen.charCodeAt(0) < 32 || zeichen.charCodeAt(0) === 127))
}

export function merkeEntwurf(screenId: string, werte: Record<string, unknown>): void {
  try {
    window.sessionStorage.setItem(ENTWURF_PREFIX + screenId, JSON.stringify(werte))
  } catch {
    // Speicher voll oder gesperrt: der Sprung geht trotzdem; der Beleg beginnt dann mit leerem Entwurf.
  }
}

/** Liest und entfernt den gemerkten Entwurf (einmalig). */
export function holeEntwurf(screenId: string): Record<string, unknown> {
  try {
    const roh = window.sessionStorage.getItem(ENTWURF_PREFIX + screenId)
    window.sessionStorage.removeItem(ENTWURF_PREFIX + screenId)
    const werte: unknown = roh ? JSON.parse(roh) : {}
    return werte && typeof werte === 'object' && !Array.isArray(werte) ? werte as Record<string, unknown> : {}
  } catch {
    // Unlesbarer Entwurf (alte Fassung, manipuliert): verwerfen statt die Maske zu blockieren.
    return {}
  }
}

/** Pfad der Stammanlage mit Ruecksprungangabe. ``aktuellerPfad`` ohne fruehere Uebernahme-Parameter. */
export function absprungZiel(createRoute: string, aktuellerPfad: string, feld: string): string {
  const [basis, suche = ''] = aktuellerPfad.split('?', 2)
  const parameter = new URLSearchParams(suche)
  UEBERNAHME_PARAMETER.forEach(name => parameter.delete(name))
  const zurueck = parameter.toString() ? `${basis}?${parameter.toString()}` : basis
  const trenner = createRoute.includes('?') ? '&' : '?'
  return `${createRoute}${trenner}${new URLSearchParams({ zurueck, zurueckFeld: feld }).toString()}`
}

/** Ziel nach dem Speichern der Stammanlage, oder ``null`` ohne gueltige Ruecksprungangabe. */
export function ruecksprungZiel(suche: URLSearchParams, id: string, label: string): string | null {
  const zurueck = suche.get('zurueck')
  const feld = suche.get('zurueckFeld')?.trim()
  if (!istInternerPfad(zurueck) || !feld || !/^[A-Za-z0-9_.-]{1,64}$/.test(feld)) return null
  const trenner = zurueck.includes('?') ? '&' : '?'
  return `${zurueck}${trenner}${new URLSearchParams({ uebernahme: feld, uebernahmeId: id, uebernahmeLabel: label }).toString()}`
}

export interface Uebernahme {
  feld: string
  id: string
  label: string
}

export function leseUebernahme(suche: URLSearchParams): Uebernahme | null {
  const feld = suche.get('uebernahme')?.trim()
  const id = suche.get('uebernahmeId')?.trim()
  if (!feld || !id) return null
  return { feld, id, label: suche.get('uebernahmeLabel')?.trim() || id }
}

/** Lesbare Bezeichnung des neu angelegten Datensatzes: Suchbegriff · Nummer · Name (wie die Belegsuche). */
export function anlageLabel(antwort: Record<string, unknown>, werte: Record<string, unknown>): string {
  const text = (wert: unknown): string => (typeof wert === 'string' || typeof wert === 'number' ? String(wert).trim() : '')
  const suchbegriff = text(antwort.suchbegriff) || text(werte.suchbegriff)
  const nummer = text(antwort.customer_number) || text(antwort.lieferantennummer) || text(antwort.article_number)
    || text(werte.customer_number) || text(werte.lieferantennummer) || text(werte.article_number)
  const name = text(antwort.company_name) || text(antwort.firmenname) || text(antwort.name)
    || text(werte.company_name) || text(werte.firmenname) || text(werte.name)
  return [suchbegriff, nummer, name].filter((teil, index, alle) => teil && alle.indexOf(teil) === index).join(' · ')
}

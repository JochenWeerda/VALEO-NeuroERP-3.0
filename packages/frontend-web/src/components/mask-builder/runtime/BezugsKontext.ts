import { createContext, useContext } from 'react'

/**
 * Bezug des offenen Datensatzes fuer Eingaben ausserhalb seines Formulars (z. B. Dialog "Beleg bearbeiten"):
 * der Partner des Belegs, damit die Positionsvorbelegung die letzten Preise *dieses* Kunden zeigt.
 */
export interface Bezug {
  partner?: string
}

export const BezugsKontext = createContext<Bezug>({})

export function useBezug(): Bezug {
  return useContext(BezugsKontext)
}

/**
 * Setzt ``{partner}`` in einen Suchweg ein: Partner aus dem Formular (neuer Beleg) oder dem offenen Beleg. Ohne Partner
 * ``undefined`` - das Feld sucht dann nicht (erst Partner waehlen).
 */
export function mitBezug(endpunkt: string | undefined, werte: Record<string, unknown> | undefined, bezug: Bezug): string | undefined {
  if (!endpunkt?.includes('{partner}')) return endpunkt
  const partner = String(werte?.customer_id ?? werte?.supplier_id ?? bezug.partner ?? '').trim()
  return partner ? endpunkt.split('{partner}').join(encodeURIComponent(partner)) : undefined
}

/** Was eine Zeile zuerst braucht, wenn ihr Suchweg einen Platzhalter enthaelt. */
const ZEILENBEZUG_FEHLT: Record<string, string> = { partner: 'Erst den Partner wählen', article_number: 'Erst den Artikel wählen' }

/**
 * Suchweg einer Tabellenzelle: ``{partner}`` wie ``mitBezug``, jeder andere Platzhalter aus der Zeile (z. B.
 * ``{article_number}`` fuer die Chargen des Artikels). Fehlt ein Wert, sucht die Zelle nicht und nennt, was fehlt.
 */
export function zeilenWeg(endpunkt: string, zeile: Record<string, unknown>, werte: Record<string, unknown> | undefined,
  bezug: Bezug): { weg?: string; fehlt?: string } {
  let fehlt: string | undefined
  const weg = endpunkt.replace(/\{(\w+)\}/g, (_, key: string) => {
    const wert = String((key === 'partner' ? werte?.customer_id ?? werte?.supplier_id ?? bezug.partner : zeile[key]) ?? '').trim()
    if (!wert) fehlt ??= ZEILENBEZUG_FEHLT[key] ?? `Erst ${key} angeben`
    return encodeURIComponent(wert)
  })
  return fehlt ? { fehlt } : { weg }
}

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

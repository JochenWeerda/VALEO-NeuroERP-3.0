/**
 * Vorbelegung einer Belegposition nach der Artikelwahl (Nutzervorgabe 02.12.2026).
 *
 * Der Server liefert, was der Stamm weiss (``GET /api/v1/belege/{art}/artikel-vorbelegung``). Uebernommen wird nur in
 * Spalten, die die Tabelle fuehrt; die Menge bleibt. Alles ist Vorschlag - der Bearbeiter darf ueberschreiben, der
 * Server prueft beim Speichern.
 */

export interface LetzterPreis {
  preis: number
  rabatt_prozent: number
  einheit?: string | null
  belegart: string
  beleg_nr: string
  datum?: string | null
}

export interface PositionsVorbelegung {
  article_number: string
  description?: string | null
  unit?: string | null
  tax_code?: string | null
  charge?: string | null
  chargenpflicht?: boolean
  chargen?: Array<{ charge: string; mhd?: string | null; menge: number; einheit?: string | null }>
  lagerplatz?: string | null
  letzter_preis_erhalten?: LetzterPreis | null
  letzter_preis_angeboten?: LetzterPreis | null
  preis?: { unit_price: number | null; discount_percent: number | null; quelle: string | null; fehler?: string
    /** Kursangabe, wenn der Vorschlag in die Belegwaehrung umgerechnet wurde. */
    umrechnung?: string } | null
}

const BELEGART_NAMEN: Record<string, string> = {
  sales_offer: 'Angebot', sales_order: 'Auftrag', sales_delivery: 'Lieferschein', sales_invoice: 'Rechnung',
  purchase_order: 'Bestellung', goods_receipt: 'Wareneingang', purchase_invoice: 'Eingangsrechnung',
}

/** Neue Zeile: Artikel und Vorschlaege in die vorhandenen Spalten, Menge und Unbekanntes unveraendert. */
export function vorbelegungAnwenden(zeile: Record<string, unknown>, daten: PositionsVorbelegung,
  spalten: ReadonlySet<string>): Record<string, unknown> {
  const vorschlag: Record<string, unknown> = {
    article_number: daten.article_number,
    description: daten.description,
    unit: daten.unit,
    tax_code: daten.tax_code,
    charge: daten.charge,
    lagerplatz: daten.lagerplatz,
  }
  if (daten.preis?.unit_price != null) {
    vorschlag.unit_price = daten.preis.unit_price
    vorschlag.discount_percent = daten.preis.discount_percent ?? 0
  }
  const neu = { ...zeile }
  for (const [key, wert] of Object.entries(vorschlag)) {
    if (spalten.has(key) && wert !== undefined && wert !== null && wert !== '') neu[key] = wert
  }
  return neu
}

function euro(wert: number): string {
  return wert.toLocaleString('de-DE', { style: 'currency', currency: 'EUR' })
}

function tag(iso?: string | null): string {
  if (!iso) return ''
  const [jahr, monat, tagImMonat] = iso.slice(0, 10).split('-')
  return jahr && monat && tagImMonat ? ` am ${tagImMonat}.${monat}.${jahr}` : ''
}

function preisText(titel: string, preis: LetzterPreis): string {
  const rabatt = preis.rabatt_prozent ? ` −${preis.rabatt_prozent.toLocaleString('de-DE')} %` : ''
  const einheit = preis.einheit ? `/${preis.einheit}` : ''
  return `${titel}: ${euro(preis.preis)}${einheit}${rabatt}${tag(preis.datum)} (${BELEGART_NAMEN[preis.belegart] ?? preis.belegart} ${preis.beleg_nr})`
}

/** Hinweise unter der Zeile; ``warnung`` markiert, was der Bearbeiter klaeren muss. */
export function vorbelegungHinweise(daten: PositionsVorbelegung): Array<{ text: string; warnung?: boolean }> {
  const hinweise: Array<{ text: string; warnung?: boolean }> = []
  if (daten.letzter_preis_erhalten) hinweise.push({ text: preisText('Zuletzt erhalten', daten.letzter_preis_erhalten) })
  if (daten.letzter_preis_angeboten) hinweise.push({ text: preisText('Zuletzt angeboten', daten.letzter_preis_angeboten) })
  if (daten.preis?.umrechnung) hinweise.push({ text: `Preis umgerechnet: ${daten.preis.umrechnung}` })
  if (daten.preis?.fehler) hinweise.push({ text: `Kein Preisvorschlag: ${daten.preis.fehler}`, warnung: true })
  if (daten.chargenpflicht) {
    const chargen = daten.chargen ?? []
    hinweise.push(chargen.length
      ? { text: `Chargenpflichtig – Vorschlag nach MHD: ${chargen.map(c => `${c.charge}${c.mhd ? ` (MHD ${tag(c.mhd).replace(' am ', '')})` : ''}, ${c.menge.toLocaleString('de-DE')}${c.einheit ? ` ${c.einheit}` : ''}`).join('; ')}` }
      : { text: 'Chargenpflichtig – keine Charge am Lager. Bitte Charge angeben.', warnung: true })
  }
  return hinweise
}

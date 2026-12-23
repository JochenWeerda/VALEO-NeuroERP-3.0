import { apiClient } from '@/lib/api-client'

/** Betraege und Mengen kommen als Dezimaltext; gerechnet wird nur auf dem Server. */
export type Dezimal = string | number

export type Kachel = {
  artikelnummer: string; bezeichnung: string; einheit: string | null; warengruppe: string | null; bild: string | null
  bestand: Dezimal | null; preis_brutto: Dezimal | null; sachkunde_noetig: boolean; hinderung: string | null
}
export type Warengruppe = { warengruppe: string; artikel: number }
/** `charge_aus_code`: Charge, die ein GS1- oder QR-Code mitbringt (Datenbezeichner 10). */
export type Kassenartikel = {
  artikelnummer: string; bezeichnung: string | null; einheit: string | null; code_einheit: string | null; charge_aus_code?: string | null
}
export type PositionEingabe = { artikelnummer: string; menge: string; rabatt_prozent: string | null; charge: string | null }
export type BonPosition = {
  position: number; artikelnummer: string; bezeichnung: string | null; menge: Dezimal; einheit: string | null
  preis_brutto: Dezimal; rabatt_prozent: Dezimal; rabatt_gewaehlt: Dezimal | null; steuersatz: Dezimal
  gesamt_brutto: Dezimal; charge: string | null; charge_fehlt: boolean
}
/** `terminal_beleg`: Belegnummer des Kartenterminals, von Hand (K6b); steht auf dem Bon. */
export type Zahlung = { art: 'bar' | 'karte'; betrag: string; terminal_beleg?: string }
/** Eingeloester Gutschein (K6a); nur mit Netz, der Server prueft den Restwert. */
export type GutscheinZahlung = { art: 'gutschein'; betrag: string; code: string }
export type BonArt = 'verkauf' | 'storno' | 'retoure'
export type Bon = {
  id: string; nummer: string; art: BonArt; grund: string | null; original_nummer: string | null; status: string; version: number; kunde_id: string | null; kunde: string | null
  notiz: string | null; positionen: BonPosition[]
  steuern: { steuersatz: Dezimal; netto: Dezimal; steuer: Dezimal; brutto: Dezimal }[]
  netto: Dezimal; steuer: Dezimal; gesamt: Dezimal; zahlungen: { art: string; betrag: Dezimal; code?: string | null; terminal_beleg?: string | null }[]
  gegeben: Dezimal | null; rueckgeld: Dezimal | null
  sachkunde: { erforderlich: boolean; erfuellt: boolean; positionen: { position: number; artikelnummer: string }[] }
  tse: {
    zustand: string; transaktion: string; transaktionsnummer: string; kasse: string; seriennummer: string | null; signatur: string | null
    signaturzaehler: number | null; qr_code: string | null; beginn: string; ende: string | null; simuliert: boolean
    /** MOCK = simulierte TSE, TEST = Sandbox des Anbieters, LIVE = zertifizierte TSE; MOCK und TEST sind Testbelege */
    umgebung?: 'MOCK' | 'TEST' | 'LIVE'
    /** Ohne Signatur: TSE ausgefallen oder Notbetrieb */
    ausfall?: boolean
  } | null
}
export interface EbelegErgebnis {
  bon_id: string; belegnummer: string; empfaenger: string; zustimmung_am: string
  versendet: { empfaenger: string; zustimmung_am: string; zustimmung_erfasst_von: string; versendet_am: string }[]
}

export type BonBeleg = Bon & {
  verkaeufer: { name: string; strasse: string | null; plz: string | null; ort: string | null; ust_id: string | null; steuernummer: string | null }
  fehlende_angaben: string[]
}
export type BonZeile = {
  id: string; nummer: string; art: BonArt; status: string; datum: string; gesamt: Dezimal; kunde: string | null
  original_nummer: string | null
}
export type RestPosition = {
  position: number; artikelnummer: string; bezeichnung: string | null; einheit: string | null; charge: string | null
  menge: Dezimal; gesamt_brutto: Dezimal; rest_menge: Dezimal; rest_brutto: Dezimal
}
export type RuecknahmeStand = {
  id: string; nummer: string; status: string; gesamt: Dezimal; positionen: RestPosition[]; hinderung: string | null
  storno_moeglich: boolean; karte_offen: Dezimal
  ruecknahmen: { id: string; nummer: string; art: 'storno' | 'retoure'; status: string; gesamt: Dezimal }[]
}
export type RuecknahmeEingabe = {
  art: 'storno' | 'retoure'; vorgang: string; grund: string; erstattung: 'bar' | 'karte'
  positionen: { position: number; menge: string; einlagern: boolean }[]
}
export type OffenerBon = {
  id: string; art: BonArt; doc_number: string; total_gross: Dezimal; created_at: string; kunde: string | null; notiz: string | null
  positionen: number; signiert: boolean
}
export type SachkundeVorlage = {
  inhaber_name: string; nachweis_nr: string; ausstellende_stelle: string; ausweis_geprueft: boolean
  abholer: 'erwerber' | 'angehoerige_mitarbeiter' | 'beauftragter' | 'zustellung'; vollmacht_geprueft: boolean
}

export type Kassenbewegung = {
  id: string; art: 'anfangsbestand' | 'einlage' | 'entnahme'; zweck: string; betrag: Dezimal; grund: string
  erstellt_von: string; erstellt_am: string; signiert: boolean
}
export type KassentagStand = {
  kasse: string; heute: string; simuliert: boolean; heute_abgeschlossen: boolean; vortag_bestand: Dezimal | null; hinderung: string | null
  tag: { id: string; datum: string; status: string; anfangsbestand: Dezimal; bestand: Dezimal; karte: Dezimal; bewegungen: Kassenbewegung[] } | null
  tse_ausfall?: { beginn: string; grund: string; vorgaenge: number } | null
}
export type AbschlussZeile = {
  id: string; datum: string; z_nr: number | null; z_bon_nr: string | null; kasse_id: string; simuliert: boolean; vorgaenge: number | null
  umsatz_brutto_eur: Dezimal | null; umsatz_bar: Dezimal | null; umsatz_karte: Dezimal | null; anfangsbestand: Dezimal
  einlagen: Dezimal | null; entnahmen: Dezimal | null; soll_bestand: Dezimal | null; gezaehlt: Dezimal | null; differenz: Dezimal | null
  begruendung: string | null; karte_abgerechnet: Dezimal | null; abgeschlossen_von: string | null; abgeschlossen_am: string | null
}
export type Tagesabschluss = AbschlussZeile & {
  steuern: Record<string, Dezimal> | null; bewegungen: Kassenbewegung[]; verkaeufer: BonBeleg['verkaeufer']
  /** Vorgaenge des Tages ohne Signatur (TSE-Ausfall, Notbetrieb) */
  ohne_tse?: number
  /** Verkaufte (in Bar und Karte enthalten) und eingeloeste Gutscheine (K6a) */
  gutscheine_ausgegeben?: Dezimal; gutscheine_eingeloest?: Dezimal
}

/** Bon aus dem Notbetrieb ohne Netz: bleibt im Browser, bis der Server ihn angenommen hat. */
export type Notbon = {
  kennung: string; zeit: string
  positionen: { artikelnummer: string; bezeichnung: string; einheit: string | null; menge: string; preis_brutto: string }[]
  zahlungen: Zahlung[]; gegeben: string | null
}
export type Klaerfall = {
  id: string; beleg_id: string | null; beleg: string | null; offline_id: string | null; anlass: string; anlass_text: string; text: string
  erstellt_am: string; erledigt: boolean; erledigt_am: string | null; erledigt_von: string | null; erledigung: string | null
}
export type Gutschein = {
  id: string; code: string; wert: Dezimal; restwert: Dezimal; gueltig_bis: string; kasse: string; ausgegeben_am: string
  ausgegeben_von: string; signiert: boolean; einloesbar: boolean; status: string; hinweis: string | null
}
export type GutscheinDruck = Gutschein & {
  tse: Bon['tse']; zahlungen: { art: string; betrag: Dezimal }[]; verkaeufer: BonBeleg['verkaeufer']
}
export type NotbonErgebnis = { kennung: string; bon: Bon | null; klaerfaelle: { id: string; anlass: string; text: string }[] }

const WEG = '/api/v1/pos/verkauf'
const TAG = '/api/v1/pos/kassentag'
const GUTSCHEINE = '/api/v1/pos/gutscheine'
const bonWeg = (id: string): string => `${WEG}/${encodeURIComponent(id)}`

export const posApi = {
  kacheln: async (suche: string, warengruppe: string, kunde: string | null, signal?: AbortSignal): Promise<Kachel[]> =>
    (await apiClient.get<Kachel[]>(`${WEG}/kacheln`, {
      params: { suche: suche || undefined, warengruppe: warengruppe || undefined, kunde_id: kunde ?? undefined }, signal,
    })).data,
  warengruppen: async (): Promise<Warengruppe[]> => (await apiClient.get<Warengruppe[]>(`${WEG}/warengruppen`)).data,
  artikel: async (code: string): Promise<Kassenartikel> =>
    (await apiClient.get<Kassenartikel>(`${WEG}/artikel`, { params: { code } })).data,
  offene: async (): Promise<OffenerBon[]> => (await apiClient.get<OffenerBon[]>(`${WEG}/offene`)).data,
  bon: async (id: string): Promise<Bon> => (await apiClient.get<Bon>(bonWeg(id))).data,
  beleg: async (id: string): Promise<BonBeleg> => (await apiClient.get<BonBeleg>(`${bonWeg(id)}/beleg`)).data,
  /** E-Beleg nur mit Zustimmung des Empfängers (§ 6 Satz 2 KassenSichV). */
  ebeleg: async (id: string, empfaenger: string, zustimmung: boolean): Promise<EbelegErgebnis> =>
    (await apiClient.post<EbelegErgebnis>(`${bonWeg(id)}/ebeleg`, { empfaenger, zustimmung })).data,
  bons: async (suche: string, signal?: AbortSignal): Promise<BonZeile[]> =>
    (await apiClient.get<BonZeile[]>(`${WEG}/bons`, { params: { suche: suche || undefined }, signal })).data,
  ruecknahmeStand: async (id: string): Promise<RuecknahmeStand> => (await apiClient.get<RuecknahmeStand>(`${bonWeg(id)}/ruecknahme`)).data,
  zuruecknehmen: async (id: string, angaben: RuecknahmeEingabe): Promise<Bon> =>
    (await apiClient.post<Bon>(`${bonWeg(id)}/ruecknahme`, angaben)).data,
  ruecknahmeFortsetzen: async (id: string): Promise<Bon> => (await apiClient.post<Bon>(`${bonWeg(id)}/ruecknahme-fortsetzen`)).data,
  beginnen: async (positionen: PositionEingabe[], kunde: string | null): Promise<Bon> =>
    (await apiClient.post<Bon>(WEG, { positionen, kunde_id: kunde })).data,
  positionen: async (bon: Bon, positionen: PositionEingabe[]): Promise<Bon> =>
    (await apiClient.put<Bon>(`${bonWeg(bon.id)}/positionen`, { positionen, version: bon.version })).data,
  kunde: async (bon: Bon, kunde: string | null): Promise<Bon> =>
    (await apiClient.put<Bon>(`${bonWeg(bon.id)}/kunde`, { kunde_id: kunde, version: bon.version })).data,
  sachkunde: async (id: string, vorlage: SachkundeVorlage): Promise<Bon> =>
    (await apiClient.post<Bon>(`${bonWeg(id)}/sachkunde-vorlage`, vorlage)).data,
  parken: async (id: string, notiz: string): Promise<Bon> => (await apiClient.post<Bon>(`${bonWeg(id)}/parken`, { notiz })).data,
  abbrechen: async (id: string, grund: string): Promise<Bon> =>
    (await apiClient.post<Bon>(`${bonWeg(id)}/abbrechen`, { grund })).data,
  abschliessen: async (id: string, zahlungen: (Zahlung | GutscheinZahlung)[], gegeben: string | null): Promise<Bon> =>
    (await apiClient.post<Bon>(`${bonWeg(id)}/abschliessen`, { zahlungen, gegeben })).data,
  kassentag: async (): Promise<KassentagStand> => (await apiClient.get<KassentagStand>(TAG)).data,
  kasseOeffnen: async (anfangsbestand: string | null): Promise<KassentagStand> =>
    (await apiClient.post<KassentagStand>(`${TAG}/oeffnen`, { anfangsbestand })).data,
  kassenbewegung: async (bewegung: { art: string; zweck: string; betrag: string; grund: string; vorgang: string }): Promise<KassentagStand> =>
    (await apiClient.post<KassentagStand>(`${TAG}/bewegungen`, bewegung)).data,
  bewegungSignieren: async (id: string): Promise<KassentagStand> =>
    (await apiClient.post<KassentagStand>(`${TAG}/bewegungen/${encodeURIComponent(id)}/signieren`, {})).data,
  kassentagAbschliessen: async (zaehlung: {
    gezaehlt: string; zaehlung: Record<string, number> | null; karte_abgerechnet: string | null; begruendung: string | null
  }): Promise<Tagesabschluss> => (await apiClient.post<Tagesabschluss>(`${TAG}/abschliessen`, zaehlung)).data,
  abschluesse: async (limit: number): Promise<AbschlussZeile[]> =>
    (await apiClient.get<AbschlussZeile[]>(`${TAG}/abschluesse`, { params: { limit } })).data,
  abschluss: async (id: string): Promise<Tagesabschluss> =>
    (await apiClient.get<Tagesabschluss>(`${TAG}/abschluesse/${encodeURIComponent(id)}`)).data,
  gutschein: async (code: string): Promise<Gutschein> =>
    (await apiClient.get<Gutschein>(`${GUTSCHEINE}/${encodeURIComponent(code)}`)).data,
  gutscheinVerkaufen: async (verkauf: { wert: string; zahlart: 'bar' | 'karte'; vorgang: string }): Promise<GutscheinDruck> =>
    (await apiClient.post<GutscheinDruck>(GUTSCHEINE, verkauf)).data,
  notbon: async (n: Notbon): Promise<NotbonErgebnis> => (await apiClient.post<NotbonErgebnis>('/api/v1/pos/notbons', {
    kennung: n.kennung, zeit: n.zeit, gegeben: n.gegeben, zahlungen: n.zahlungen,
    positionen: n.positionen.map(({ artikelnummer, menge, preis_brutto }) => ({ artikelnummer, menge, preis_brutto })),
  })).data,
}

// ── Anzeige und Eingabe ───────────────────────────────────────────────────────

const EURO = new Intl.NumberFormat('de-DE', { style: 'currency', currency: 'EUR' })
const ZAHL = new Intl.NumberFormat('de-DE', { maximumFractionDigits: 3 })

export const euro = (wert: Dezimal | null): string => EURO.format(Number(wert ?? 0))
export const zahl = (wert: Dezimal | null): string => ZAHL.format(Number(wert ?? 0))
export const cent = (wert: Dezimal | null): number => Math.round(Number(wert ?? 0) * 100)
export const ausCent = (wert: number): string => (wert / 100).toFixed(2)

/** Deutsche Eingabe ("1.234,50" oder "12,5") als Dezimaltext; unlesbar oder zu genau: null. */
export function eingabe(text: string, stellen: number): string | null {
  const roh = text.trim()
  const wert = roh.includes(',') ? roh.replace(/\./g, '').replace(',', '.') : roh
  return new RegExp(`^\\d{1,9}(\\.\\d{1,${stellen}})?$`).test(wert) ? wert : null
}

export function alsEingabe(position: BonPosition): PositionEingabe {
  return {
    artikelnummer: position.artikelnummer, menge: String(position.menge), charge: position.charge,
    rabatt_prozent: position.rabatt_gewaehlt === null ? null : String(position.rabatt_gewaehlt),
  }
}

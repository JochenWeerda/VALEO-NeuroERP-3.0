import { useCallback, useRef, useState } from 'react'
import { useQueryClient } from '@tanstack/react-query'
import { toast } from 'sonner'
import { errorMessage } from '@/lib/record-utils'
import { alsEingabe, posApi, type Bon, type PositionEingabe, type RuecknahmeEingabe, type SachkundeVorlage, type GutscheinZahlung, type Zahlung } from './pos-api'

export const statusVon = (fehler: unknown): number | undefined =>
  (fehler as { response?: { status?: number } } | null)?.response?.status

export type Kasse = ReturnType<typeof useKasse>

/**
 * Ablauf eines Bons. Alle Aenderungen laufen nacheinander durch eine Reihe: schnelles Scannen darf weder Positionen
 * verlieren noch zwei Bons beginnen. Den Stand liefert immer der Server.
 */
export function useKasse() {
  const queryClient = useQueryClient()
  const [bon, setBonAnzeige] = useState<Bon | null>(null)
  const [kunde, setKunde] = useState<{ id: string; name: string } | null>(null)
  const [laufend, setLaufend] = useState(0)
  const aktuell = useRef<Bon | null>(null)
  const vorgemerkt = useRef<string | null>(null)
  const reihe = useRef<Promise<unknown>>(Promise.resolve())

  const zeige = useCallback((neu: Bon | null) => {
    aktuell.current = neu
    vorgemerkt.current = neu?.kunde_id ?? null
    setBonAnzeige(neu)
    setKunde(neu?.kunde_id ? { id: neu.kunde_id, name: neu.kunde ?? neu.kunde_id } : null)
  }, [])

  /** Eine Aenderung in der Reihe; Fehler erscheinen als Meldung, bei fremdem Stand wird der Bon neu gelesen. */
  const einreihen = useCallback((arbeit: () => Promise<Bon | null>): Promise<boolean> => {
    const schritt = async (): Promise<boolean> => {
      try {
        zeige(await arbeit())
        return true
      } catch (fehler) {
        toast.error(errorMessage(fehler, 'Die Kasse antwortet nicht.'))
        void queryClient.invalidateQueries({ queryKey: ['pos', 'kassentag'] }) // vielleicht wurde die Kasse geschlossen
        const stand = aktuell.current
        // 409: an anderer Stelle geaendert. Ohne Antwort ist offen, ob gebucht wurde - der Server weiss es.
        if (stand && (statusVon(fehler) === 409 || statusVon(fehler) === undefined)) {
          try {
            zeige(await posApi.bon(stand.id))
          } catch (lesefehler) {
            toast.error(`Der Bon konnte nicht neu gelesen werden: ${errorMessage(lesefehler)}`)
          }
        }
        return false
      } finally {
        void queryClient.invalidateQueries({ queryKey: ['pos', 'offene'] })
      }
    }
    setLaufend((n) => n + 1)
    const ergebnis = reihe.current.then(schritt).finally(() => setLaufend((n) => n - 1))
    reihe.current = ergebnis
    return ergebnis
  }, [queryClient, zeige])

  const offenerBon = (): Bon => {
    if (!aktuell.current) throw new Error('Es ist kein Bon geöffnet.')
    return aktuell.current
  }

  const hinzu = async (artikelnummer: string, charge: string | null = null): Promise<Bon> => {
    const stand = aktuell.current
    const neu: PositionEingabe = { artikelnummer, menge: '1', rabatt_prozent: null, charge }
    if (!stand || stand.status !== 'draft' || stand.art !== 'verkauf') return posApi.beginnen([neu], stand ? null : vorgemerkt.current)
    const zeilen = stand.positionen.map(alsEingabe)
    const gleich = zeilen.find((z) => z.artikelnummer === artikelnummer && z.rabatt_prozent === null && z.charge === charge)
    if (gleich) gleich.menge = String(Math.round((Number(gleich.menge) + 1) * 1000) / 1000)
    else zeilen.push(neu)
    return posApi.positionen(stand, zeilen)
  }

  return {
    bon,
    kunde,
    laeuft: laufend > 0,
    artikel: (artikelnummer: string) => einreihen(() => hinzu(artikelnummer)),
    scannen: (code: string) => einreihen(async () => {
      const artikel = await posApi.artikel(code)
      // Ein GS1-/QR-Code nennt die Charge mit; dieselbe Charge zweimal gescannt zählt die Menge hoch.
      const stand = await hinzu(artikel.artikelnummer, artikel.charge_aus_code ?? null)
      if (artikel.code_einheit && artikel.code_einheit !== artikel.einheit) {
        toast.warning(`Der Strichcode gehört zur Verpackung „${artikel.code_einheit}“, verkauft wird je ${artikel.einheit ?? 'Einheit'}. Bitte Menge prüfen.`)
      }
      return stand
    }),
    positionAendern: (nummer: number, werte: Partial<PositionEingabe>) => einreihen(() => {
      const stand = offenerBon()
      return posApi.positionen(stand, stand.positionen.map((p) => (
        p.position === nummer ? { ...alsEingabe(p), ...werte } : alsEingabe(p))))
    }),
    positionEntfernen: (nummer: number) => einreihen(() => {
      const stand = offenerBon()
      return posApi.positionen(stand, stand.positionen.filter((p) => p.position !== nummer).map(alsEingabe))
    }),
    kundeWaehlen: (wahl: { id: string; name: string } | null) => {
      if (aktuell.current?.status === 'draft') {
        return einreihen(() => posApi.kunde(offenerBon(), wahl?.id ?? null))
      }
      vorgemerkt.current = wahl?.id ?? null
      setKunde(wahl)
      return Promise.resolve(true)
    },
    sachkunde: (vorlage: SachkundeVorlage) => einreihen(() => posApi.sachkunde(offenerBon().id, vorlage)),
    parken: (notiz: string) => einreihen(async () => { await posApi.parken(offenerBon().id, notiz); return null }),
    abbrechen: (grund: string) => einreihen(async () => { await posApi.abbrechen(offenerBon().id, grund); return null }),
    bezahlen: (zahlungen: (Zahlung | GutscheinZahlung)[], gegeben: string | null) =>
      einreihen(() => posApi.abschliessen(offenerBon().id, zahlungen, gegeben)),
    /** Rückgabe oder Storno zu einem bezahlten Bon; angezeigt wird danach der neue Beleg. */
    zuruecknehmen: (id: string, angaben: RuecknahmeEingabe) => einreihen(() => posApi.zuruecknehmen(id, angaben)),
    ruecknahmeFortsetzen: () => einreihen(() => posApi.ruecknahmeFortsetzen(offenerBon().id)),
    /** Nach Signatur ohne Abschluss: der Server holt nur den Rest nach, die Zahlung steht schon im Bon. */
    oeffnen: (id: string) => einreihen(() => posApi.bon(id)),
    neu: () => zeige(null),
  }
}

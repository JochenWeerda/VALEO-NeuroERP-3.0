/**
 * Notbons aus dem Notbetrieb ohne Netz (ADR Kasse, Entscheidung 20).
 *
 * Ein Notbon liegt im Browser-Speicher des Kassenplatzes, getrennt je Mandant, bis der Server ihn angenommen hat. Der
 * Server bucht ihn genau einmal (Kennung) und legt für alles, was nicht stimmt, einen Klärfall an; verloren geht nichts.
 */
import { useCallback, useEffect, useRef, useState, useSyncExternalStore } from 'react'
import { toast } from 'sonner'
import { getAccessToken } from '@/lib/auth'
import { errorMessage } from '@/lib/record-utils'
import { tenantFromToken } from '@/lib/tenant-from-token'
import { posApi, type Notbon, type NotbonErgebnis } from './pos-api'

export type WartenderNotbon = Notbon & { versuche: number; fehler: string | null }
export type Nachreichung = { angenommen: number; klaerfaelle: number; offen: number; unterbrochen: boolean }

const PRAEFIX = 'valeo-kasse-notbons:'
const ALLE_MS = 30_000
const zuhoerer = new Set<() => void>()
const melden = (): void => { zuhoerer.forEach((fn) => fn()) }

const statusVon = (fehler: unknown): number | undefined =>
  (fehler as { response?: { status?: number } } | null)?.response?.status

/** Der Mandant der Anmeldung; ohne ihn wird nichts abgelegt und nichts gesendet. */
export const kassenMandant = (): string | null => tenantFromToken(getAccessToken())

export function wartende(mandant: string): WartenderNotbon[] {
  try {
    const roh = localStorage.getItem(PRAEFIX + mandant)
    return roh ? (JSON.parse(roh) as WartenderNotbon[]) : []
  } catch {
    return [] // unlesbarer Speicher wird beim nächsten Ablegen nicht überschrieben, siehe ablegen()
  }
}

function speichern(mandant: string, eintraege: WartenderNotbon[]): void {
  if (eintraege.length === 0) localStorage.removeItem(PRAEFIX + mandant)
  else localStorage.setItem(PRAEFIX + mandant, JSON.stringify(eintraege))
  melden()
}

/** Legt den Notbon ab, bevor er gedruckt wird; scheitert der Speicher, wird nicht verkauft. */
export function ablegen(mandant: string, bon: Notbon): void {
  const roh = localStorage.getItem(PRAEFIX + mandant)
  if (roh !== null) JSON.parse(roh) // wirft bei beschädigtem Speicher, statt ihn mit dem neuen Bon zu ersetzen
  speichern(mandant, [...wartende(mandant), { ...bon, versuche: 0, fehler: null }])
}

/**
 * Reicht die Notbons der Reihe nach ein. Ohne Netz oder ohne offenen Kassentag (409) bricht die Runde ab und versucht
 * es später; ein abgelehnter Bon bleibt mit seinem Fehler liegen, die übrigen gehen weiter.
 */
export async function nachreichen(mandant: string, senden: (_n: Notbon) => Promise<NotbonErgebnis> = posApi.notbon): Promise<Nachreichung> {
  let [angenommen, klaerfaelle, unterbrochen] = [0, 0, false]
  for (const bon of wartende(mandant)) {
    try {
      const ergebnis = await senden(bon)
      angenommen += 1
      klaerfaelle += ergebnis.klaerfaelle.length
      speichern(mandant, wartende(mandant).filter((n) => n.kennung !== bon.kennung))
    } catch (fehler) {
      const status = statusVon(fehler)
      speichern(mandant, wartende(mandant).map((n) => (n.kennung === bon.kennung
        ? { ...n, versuche: n.versuche + 1, fehler: errorMessage(fehler, 'Keine Verbindung zum Server.') } : n)))
      if (status === undefined || status === 409 || status >= 500) {
        unterbrochen = true
        break
      }
    }
  }
  return { angenommen, klaerfaelle, offen: wartende(mandant).length, unterbrochen }
}

/** Wartende Notbons des Mandanten; reicht sie nach, sobald das Netz zurück ist, und dann alle 30 Sekunden. */
export function useNotbons(mandant: string | null) {
  const anzahl = useSyncExternalStore(
    (fn) => { zuhoerer.add(fn); return () => { zuhoerer.delete(fn) } },
    () => (mandant ? wartende(mandant).length : 0),
  )
  const [laeuft, setLaeuft] = useState(false)
  const sperre = useRef(false)

  const jetzt = useCallback(async (still = false): Promise<void> => {
    if (!mandant || sperre.current || wartende(mandant).length === 0) return
    sperre.current = true
    setLaeuft(true)
    try {
      const runde = await nachreichen(mandant)
      if (runde.angenommen > 0) {
        toast.success(`${runde.angenommen} Notbon${runde.angenommen === 1 ? '' : 's'} nachgebucht.`)
      }
      if (runde.klaerfaelle > 0) toast.warning(`${runde.klaerfaelle} Klärfall${runde.klaerfaelle === 1 ? '' : 'fälle'} angelegt, siehe Klärliste.`)
      if (runde.offen > 0 && !still) toast.error(`${runde.offen} Notbon${runde.offen === 1 ? '' : 's'} noch nicht nachgebucht: ${wartende(mandant)[0]?.fehler ?? ''}`)
    } finally {
      sperre.current = false
      setLaeuft(false)
    }
  }, [mandant])

  useEffect(() => {
    if (!mandant) return undefined
    const online = (): void => { void jetzt(true) }
    window.addEventListener('online', online)
    const uhr = setInterval(online, ALLE_MS)
    online()
    return () => {
      window.removeEventListener('online', online)
      clearInterval(uhr)
    }
  }, [mandant, jetzt])

  return { anzahl, laeuft, nachreichen: () => jetzt(false) }
}

import { useCallback, useEffect, useRef, useState } from 'react'
import { useQueryClient } from '@tanstack/react-query'
import { toast } from 'sonner'
import { Link, useLocation } from '@/app/routing/typed-router'
import { Button } from '@/components/ui/button'
import { Callout, CalloutDescription, CalloutTitle } from '@/components/ui/callout'
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
} from '@/components/ui/dialog'
import { useAuth } from '@/hooks/useAuth'
import { useBenachrichtigungen } from '@/lib/api/betrieb'
import {
  DIENST_ANKUENDIGUNGEN_KEY,
  type DienstAnkuendigung,
  darfZurKenntnisNehmen,
  nehmeZurKenntnis,
  useOffeneDienstAnkuendigungen,
} from '@/lib/api/dienst-ankuendigungen'

export const DIENST_ANKUENDIGUNGEN_PFAD = '/personal/dienst-ankuendigungen'

/** Einmal je Anmeldung: der Schluessel lebt im sessionStorage und traegt die Nutzerkennung. */
export const gezeigtSchluessel = (sub: string): string => `valeo-dienst-ankuendigung-gezeigt:${sub}`

const datum = (wert: string): string => new Date(wert).toLocaleDateString('de-DE')
const monat = (wert: string): string =>
  new Date(wert).toLocaleDateString('de-DE', { month: 'long', year: 'numeric' })
const zahl = (wert: number | null, einheit: string | null): string =>
  wert === null ? '–' : `${wert.toLocaleString('de-DE')}${einheit ? ` ${einheit}` : ''}`

function fehlertext(fehler: unknown): string {
  const detail = (fehler as { response?: { data?: { detail?: unknown } } })?.response?.data?.detail
  return typeof detail === 'string' ? detail : 'Kenntnisnahme fehlgeschlagen'
}

/**
 * Hinweis auf nicht zur Kenntnis genommene Dienstankuendigungen (geaenderte Lohnparameter).
 *
 * - Balken oben im Rahmen der Anwendung, solange etwas offen ist; rueckwirkend = Warnung.
 * - Beim ersten Aufruf nach der Anmeldung oeffnet sich einmal ein Dialog mit den Einzelheiten; wer die Rolle hat,
 *   nimmt dort zur Kenntnis (derselbe Serverweg wie die Maske), alle anderen sehen die Angaben.
 *
 * Der Server liefert die Ankuendigungen nur an die Rollen, die sie betreffen (Personal, Finanzen); alle anderen
 * erhalten eine leere Liste und sehen nichts. Auf der Kenntnisnahme-Maske selbst schweigt der Hinweis.
 */
export function DienstAnkuendigungHinweis(): JSX.Element | null {
  const { pathname } = useLocation()
  const { user } = useAuth()
  const queryClient = useQueryClient()
  const benachrichtigungen = useBenachrichtigungen()
  const offen = (benachrichtigungen.data ?? []).filter((a) => !a.gelesen)
  const aufMaske = pathname.startsWith(DIENST_ANKUENDIGUNGEN_PFAD)
  const [dialogOffen, setDialogOffen] = useState(false)

  // Wer auf der Maske zur Kenntnis genommen hat, soll beim Verlassen keinen veralteten Balken sehen.
  const warAufMaske = useRef(aufMaske)
  const { refetch } = benachrichtigungen
  useEffect(() => {
    if (warAufMaske.current && !aufMaske) void refetch()
    warAufMaske.current = aufMaske
  }, [aufMaske, refetch])

  useEffect(() => {
    if (!user?.sub || aufMaske || offen.length === 0) return
    const schluessel = gezeigtSchluessel(user.sub)
    if (sessionStorage.getItem(schluessel)) return
    sessionStorage.setItem(schluessel, new Date().toISOString())
    setDialogOffen(true)
  }, [user?.sub, aufMaske, offen.length])

  const aktualisieren = useCallback(async () => {
    await Promise.all([
      queryClient.invalidateQueries({ queryKey: ['benachrichtigungen'] }),
      queryClient.invalidateQueries({ queryKey: DIENST_ANKUENDIGUNGEN_KEY }),
    ])
  }, [queryClient])

  if (offen.length === 0 || aufMaske) return null

  const rueckwirkend = offen.some((a) => a.typ === 'warning')
  const titel = offen.length === 1 ? offen[0].titel : `${offen.length} geänderte Lohnparameter`
  return (
    <>
      <Callout
        variant={rueckwirkend ? 'warning' : 'info'}
        className="rounded-none border-x-0 border-t-0 px-4 py-2"
        data-testid="dienst-ankuendigung-hinweis"
      >
        <CalloutTitle>{titel}</CalloutTitle>
        <CalloutDescription>
          {rueckwirkend ? 'Mindestens eine Änderung gilt rückwirkend. ' : ''}
          Bitte prüfen und zur Kenntnis nehmen:{' '}
          <button type="button" className="font-medium underline" onClick={() => setDialogOffen(true)}>
            Einzelheiten
          </button>
          {' · '}
          <Link to={DIENST_ANKUENDIGUNGEN_PFAD} className="font-medium underline">
            Dienstankündigungen öffnen
          </Link>
        </CalloutDescription>
      </Callout>
      <DienstAnkuendigungDialog
        offen={dialogOffen}
        onOpenChange={setDialogOffen}
        darfKenntnisNehmen={darfZurKenntnisNehmen(user)}
        onGeaendert={aktualisieren}
      />
    </>
  )
}

interface DialogProps {
  offen: boolean
  onOpenChange: (offen: boolean) => void
  darfKenntnisNehmen: boolean
  onGeaendert: () => Promise<void>
}

function DienstAnkuendigungDialog({ offen, onOpenChange, darfKenntnisNehmen, onGeaendert }: DialogProps): JSX.Element {
  const { data, isLoading, isError } = useOffeneDienstAnkuendigungen(offen)
  const [ausstehend, setAusstehend] = useState<Set<string>>(() => new Set())
  const laufend = useRef(new Set<string>())

  const kenntnisNehmen = useCallback(
    async (ankuendigung: DienstAnkuendigung) => {
      if (laufend.current.has(ankuendigung.id)) return
      laufend.current.add(ankuendigung.id)
      setAusstehend(new Set(laufend.current))
      try {
        await nehmeZurKenntnis(ankuendigung.id)
        await onGeaendert()
        toast.success(`Zur Kenntnis genommen: ${ankuendigung.titel}`)
      } catch (fehler) {
        toast.error(fehlertext(fehler))
      } finally {
        laufend.current.delete(ankuendigung.id)
        setAusstehend(new Set(laufend.current))
      }
    },
    [onGeaendert],
  )

  const liste = data ?? []
  return (
    <Dialog open={offen} onOpenChange={onOpenChange}>
      <DialogContent className="max-w-2xl" data-testid="dienst-ankuendigung-dialog">
        <DialogHeader>
          <DialogTitle>Geänderte Lohnparameter</DialogTitle>
          <DialogDescription>
            {darfKenntnisNehmen
              ? 'Bitte prüfen und für den Mandanten zur Kenntnis nehmen. Die Übergabe an den Steuerberater bleibt bis dahin gesperrt.'
              : 'Zur Kenntnis nehmen kann das Personalwesen. Die Übergabe an den Steuerberater bleibt bis dahin gesperrt.'}
          </DialogDescription>
        </DialogHeader>
        {isLoading ? <p className="text-sm text-muted-foreground">Wird geladen …</p> : null}
        {isError ? <p className="text-sm text-status-error">Die Einzelheiten konnten nicht geladen werden.</p> : null}
        {!isLoading && !isError && liste.length === 0 ? (
          <p className="text-sm text-muted-foreground">Alle Änderungen sind zur Kenntnis genommen.</p>
        ) : null}
        <ul className="max-h-[60vh] space-y-3 overflow-y-auto">
          {liste.map((a) => (
            <li key={a.id} className="rounded-md border p-3" data-testid="dienst-ankuendigung-eintrag">
              <div className="flex items-start justify-between gap-3">
                <div className="space-y-1">
                  <p className="font-medium">{a.titel}</p>
                  <p className="text-sm">
                    {zahl(a.wert_alt, a.einheit)} → <span className="font-medium">{zahl(a.wert_neu, a.einheit)}</span>
                  </p>
                  <p className="text-sm text-muted-foreground">
                    gültig ab {datum(a.gueltig_ab)} · angewendet ab Abrechnung {monat(a.anwendbar_ab_periode)}
                  </p>
                  {a.rueckwirkend ? (
                    <p className="text-sm text-status-warning">
                      Rückwirkend{a.rueckrechnung_grundlage ? ` – ${a.rueckrechnung_grundlage}` : ''}
                    </p>
                  ) : null}
                  <p className="text-2xs uppercase tracking-wide text-muted-foreground">{a.quelle_fundstelle}</p>
                </div>
                {darfKenntnisNehmen ? (
                  <Button size="sm" disabled={ausstehend.has(a.id)} onClick={() => void kenntnisNehmen(a)}>
                    {ausstehend.has(a.id) ? 'Wird gespeichert …' : 'Zur Kenntnis nehmen'}
                  </Button>
                ) : null}
              </div>
            </li>
          ))}
        </ul>
        <DialogFooter>
          <Button variant="outline" onClick={() => onOpenChange(false)}>
            Später
          </Button>
        </DialogFooter>
      </DialogContent>
    </Dialog>
  )
}

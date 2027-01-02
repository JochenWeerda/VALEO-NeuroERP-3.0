import { Link, useLocation } from '@/app/routing/typed-router'
import { Callout, CalloutDescription, CalloutTitle } from '@/components/ui/callout'
import { useBenachrichtigungen } from '@/lib/api/betrieb'

export const DIENST_ANKUENDIGUNGEN_PFAD = '/personal/dienst-ankuendigungen'

/**
 * Hinweis im Rahmen der Anwendung, solange der Mandant geaenderte Lohnparameter nicht zur Kenntnis genommen hat.
 *
 * Der Server liefert die Ankuendigungen nur an die Rollen, die sie betreffen (Personal, Finanzen); alle anderen
 * erhalten eine leere Liste und sehen nichts. Rueckwirkende Aenderungen erscheinen als Warnung.
 */
export function DienstAnkuendigungHinweis(): JSX.Element | null {
  const { pathname } = useLocation()
  const { data } = useBenachrichtigungen()
  const offen = (data ?? []).filter((a) => !a.gelesen)
  if (offen.length === 0 || pathname.startsWith(DIENST_ANKUENDIGUNGEN_PFAD)) return null

  const rueckwirkend = offen.some((a) => a.typ === 'warning')
  const titel = offen.length === 1 ? offen[0].titel : `${offen.length} geänderte Lohnparameter`
  return (
    <Callout
      variant={rueckwirkend ? 'warning' : 'info'}
      className="rounded-none border-x-0 border-t-0 px-4 py-2"
      data-testid="dienst-ankuendigung-hinweis"
    >
      <CalloutTitle>{titel}</CalloutTitle>
      <CalloutDescription>
        {rueckwirkend ? 'Mindestens eine Änderung gilt rückwirkend. ' : ''}
        Bitte prüfen und zur Kenntnis nehmen:{' '}
        <Link to={DIENST_ANKUENDIGUNGEN_PFAD} className="font-medium underline">
          Dienstankündigungen öffnen
        </Link>
      </CalloutDescription>
    </Callout>
  )
}

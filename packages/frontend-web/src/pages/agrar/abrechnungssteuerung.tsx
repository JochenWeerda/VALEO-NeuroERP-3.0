import { lazy, Suspense } from 'react'
import { useSearchParams } from '@/app/routing/typed-router'

const HarvestControls = lazy(() => import('@/features/screen-studio/HarvestControls')
  .then(module => ({ default: module.HarvestControls })))

/**
 * EW-07: Fachroute der Abrechnungssteuerung (Maske `agrar/harvest-controls`) - Vertragsregel anlegen und freigeben,
 * Messnachweis bestaetigen, Berechnung pruefen und freigeben. Aus der Ernte-Abrechnung mit vorbelegter Annahme erreichbar.
 */
export default function Page(): JSX.Element {
  const [searchParams] = useSearchParams()
  const annahme = searchParams.get('acceptance_id') ?? undefined
  return (
    <div className="space-y-4 p-3 md:p-6" data-testid="screen-agrar/abrechnungssteuerung">
      <Suspense fallback={<p>Abrechnungssteuerung wird geladen…</p>}>
        <HarvestControls acceptanceId={annahme} />
      </Suspense>
    </div>
  )
}

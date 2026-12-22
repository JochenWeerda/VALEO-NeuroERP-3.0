import { lazy, Suspense } from 'react'
import type { SpecializedComponentProps } from '../types'
import { DomainContractBoundary } from '../intake/domain-runtime'

const KasseSurface = lazy(() => import('./kasse-surface'))
const Kundenanzeige = lazy(() => import('./kundenanzeige').then((m) => ({ default: m.Kundenanzeige })))

/** Nur der feste native Kassenvertrag darf die Verkaufsoberflaeche mounten. */
export function PosWorkbench({ contract, plan }: SpecializedComponentProps): JSX.Element {
  if (plan && contract.id === 'pos/customer-display' && plan.specialized?.type === 'pos_workbench'
    && plan.specialized.id === contract.id) {
    // Reine Anzeige am zweiten Bildschirm: keine Felder, keine Aktionen, nichts vom Server.
    return <Suspense fallback={<p role="status">Kundenanzeige wird geladen…</p>}><Kundenanzeige /></Suspense>
  }
  if (!plan || contract.id !== 'pos/terminal' || plan.specialized?.type !== 'pos_workbench'
    || plan.specialized.id !== contract.id || (plan.screenId !== contract.id && !plan.screenId.startsWith('tenant/'))) {
    return <p role="alert">Kasse ist nicht verfügbar.</p>
  }
  return (
    <DomainContractBoundary plan={plan} fields={['nummer', 'gesamt', 'rueckgeld']}>
      <Suspense fallback={<p role="status">Kasse wird geladen…</p>}>
        <KasseSurface plan={plan} />
      </Suspense>
    </DomainContractBoundary>
  )
}

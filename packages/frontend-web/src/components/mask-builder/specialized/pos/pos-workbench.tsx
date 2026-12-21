import { lazy, Suspense } from 'react'
import type { SpecializedComponentProps } from '../types'
import { DomainContractBoundary } from '../intake/domain-runtime'

const KasseSurface = lazy(() => import('./kasse-surface'))

/** Nur der feste native Kassenvertrag darf die Verkaufsoberflaeche mounten. */
export function PosWorkbench({ contract, plan }: SpecializedComponentProps): JSX.Element {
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

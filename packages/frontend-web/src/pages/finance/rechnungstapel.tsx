import { UniversalNativeCockpitPage } from '@/components/mask-builder/UniversalNativeCockpitPage'
import { seg, useMaskRowCommands } from '@/components/mask-builder/runtime/useMaskRowCommands'

const SCREEN_ID = 'finance/rechnungstapel'

/** Rechnungsstapel: Pruefen, Freigeben (Vier-Augen), Ausfuehren und Zeilen-Wiederholung ueber die Maskenkommandos. */
export default function RechnungstapelPage(): JSX.Element {
  const handleAction = useMaskRowCommands({
    screenId: SCREEN_ID,
    commands: {
      validate: row => `/api/v1/billing-batches/${seg(row.id)}/actions/validate`,
      release: row => `/api/v1/billing-batches/${seg(row.id)}/actions/release`,
      execute: row => `/api/v1/billing-batches/${seg(row.id)}/actions/execute`,
      retry: row => `/api/v1/billing-batches/lines/${seg(row.id)}/actions/retry`,
    },
    navigation: { open_source: row => row.source_route, open_evidence: row => row.evidence_route },
    reasonPrompt: 'Grund (Audit):',
    successTitle: 'Rechnungstapel aktualisiert',
  })
  return <UniversalNativeCockpitPage screenId={SCREEN_ID} testId="rechnungstapel"
    permissions={['billing.batch.write']} onAction={(key, row) => { void handleAction(key, row) }} />
}

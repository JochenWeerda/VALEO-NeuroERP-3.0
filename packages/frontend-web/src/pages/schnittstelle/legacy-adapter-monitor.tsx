import { UniversalNativeCockpitPage } from '@/components/mask-builder/UniversalNativeCockpitPage'
import { seg, useMaskRowCommands } from '@/components/mask-builder/runtime/useMaskRowCommands'

const SCREEN_ID = 'schnittstelle/legacy-adapter-monitor'

/** Altsystem-Adapter: Staging, Abstimmung und Pilotfreigabe ueber die Maskenkommandos; Produktivbuchung bleibt gesperrt. */
export default function LegacyAdapterMonitorPage(): JSX.Element {
  const handleAction = useMaskRowCommands({
    screenId: SCREEN_ID,
    commands: Object.fromEntries((['stage', 'reconcile', 'approve'] as const).map(key =>
      [key, (row: Record<string, unknown>) => `/api/v1/legacy-interface-adapters/batches/${seg(row.id)}/actions/${key}`])),
    reasonPrompt: 'Begruendung (Audit):',
    successTitle: 'Adapter-Batch aktualisiert',
  })
  return (
    <UniversalNativeCockpitPage
      screenId={SCREEN_ID}
      testId="legacy-adapter-monitor"
      permissions={['integration.legacy-adapter.read']}
      onAction={(key, row) => { void handleAction(key, row) }}
    />
  )
}

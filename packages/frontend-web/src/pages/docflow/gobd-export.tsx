import { UniversalNativeCockpitPage } from '@/components/mask-builder/UniversalNativeCockpitPage'
import { useMaskRowCommands } from '@/components/mask-builder/runtime/useMaskRowCommands'

const SCREEN_ID = 'docflow/gobd-export'

function belegnummer(row: Record<string, unknown>): string {
  return String(row.doc_number ?? row.doc ?? row.id ?? '')
}

/** GoBD-Paket je Vorgang; ``found: false`` ist eine fachliche Ablehnung, kein Erfolg. */
export default function GobdExportPage(): JSX.Element {
  const handleAction = useMaskRowCommands({
    screenId: SCREEN_ID,
    commands: { export_gobd: () => '/api/v1/docflow/evidence/gobd-export' },
    payload: (_key, row) => (belegnummer(row) ? { doc: belegnummer(row) } : null),
    rowKey: belegnummer,
    rejection: data => {
      const antwort = data as { found?: boolean; detail?: string } | null
      return antwort?.found === false ? (antwort.detail ?? 'Export nicht moeglich') : null
    },
    reasonPrompt: false,
    successTitle: 'GoBD-Paket erzeugt',
  })
  return (
    <UniversalNativeCockpitPage
      screenId={SCREEN_ID}
      testId="docflow-gobd-export"
      permissions={['docflow.gobd.export']}
      onAction={(key, row) => { void handleAction(key, row) }}
    />
  )
}

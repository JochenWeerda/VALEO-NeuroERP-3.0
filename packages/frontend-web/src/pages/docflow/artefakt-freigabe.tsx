import { UniversalNativeCockpitPage } from '@/components/mask-builder/UniversalNativeCockpitPage'
import { seg, useMaskRowCommands } from '@/components/mask-builder/runtime/useMaskRowCommands'

const SCREEN_ID = 'docflow/artefakt-freigabe'

/** Artefakt-Freigabe: Freigeben und Archivieren als Maskenaktion; der Zielstatus folgt aus der Aktion. */
export default function ArtefaktFreigabePage(): JSX.Element {
  const artefakt = (row: Record<string, unknown>) => seg(row.artifact_id ?? row.id)
  const handleAction = useMaskRowCommands({
    screenId: SCREEN_ID,
    commands: {
      freigeben: row => `/api/v1/docflow/evidence/artifacts/${artefakt(row)}/actions/freigeben`,
      archivieren: row => `/api/v1/docflow/evidence/artifacts/${artefakt(row)}/actions/archivieren`,
    },
    rowKey: row => String(row.artifact_id ?? row.id ?? ''),
    reasonPrompt: false,
    successTitle: 'Artefakt aktualisiert',
  })
  return (
    <UniversalNativeCockpitPage
      screenId={SCREEN_ID}
      testId="docflow-artefakt-freigabe"
      permissions={['docflow.artifact.write']}
      onAction={(key, row) => { void handleAction(key, row) }}
    />
  )
}

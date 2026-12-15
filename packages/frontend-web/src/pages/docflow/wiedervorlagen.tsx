import { UniversalNativeCockpitPage } from '@/components/mask-builder/UniversalNativeCockpitPage'
import { seg, useMaskRowCommands } from '@/components/mask-builder/runtime/useMaskRowCommands'

const SCREEN_ID = 'docflow/wiedervorlagen'

export default function DocflowWiedervorlagenPage(): JSX.Element {
  const handleAction = useMaskRowCommands({
    screenId: SCREEN_ID,
    commands: { complete: row => `/api/v1/docflow/evidence/followups/${seg(row.id ?? row.followup_id)}/complete` },
    rowKey: row => String(row.id ?? row.followup_id ?? ''),
    reasonPrompt: false,
    successTitle: 'Wiedervorlage erledigt',
  })
  return (
    <UniversalNativeCockpitPage
      screenId={SCREEN_ID}
      testId="docflow-wiedervorlagen"
      permissions={['docflow.followup.write']}
      onAction={(key, row) => { void handleAction(key, row) }}
    />
  )
}

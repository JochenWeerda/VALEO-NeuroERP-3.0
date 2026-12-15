import { UniversalNativeCockpitPage } from '@/components/mask-builder/UniversalNativeCockpitPage'
import { seg, useMaskRowCommands } from '@/components/mask-builder/runtime/useMaskRowCommands'

const SCREEN_ID = 'crm/bestell-inbox'

/** Bestell-Inbox: Bestaetigen und Verwerfen ueber die deklarierten Wege der ScreenDefinition. */
export default function BestellInboxPage(): JSX.Element {
  const handleAction = useMaskRowCommands({
    screenId: SCREEN_ID,
    commands: {
      bestaetigen: row => `/api/v1/crm/bestell-inbox/${seg(row.id)}/bestaetigen`,
      verwerfen: row => `/api/v1/crm/bestell-inbox/${seg(row.id)}/verwerfen`,
    },
    payload: key => (key === 'verwerfen' && !window.confirm('Eintrag wirklich verwerfen?') ? null : {}),
    reasonPrompt: false,
    successTitle: 'Bestell-Inbox aktualisiert',
  })
  return (
    <UniversalNativeCockpitPage
      screenId={SCREEN_ID}
      testId="crm-bestell-inbox"
      permissions={['crm.bestell_inbox.write']}
      onAction={(key, row) => { void handleAction(key, row) }}
    />
  )
}

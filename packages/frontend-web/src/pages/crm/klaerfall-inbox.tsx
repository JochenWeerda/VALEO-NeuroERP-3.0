import { UniversalNativeCockpitPage } from '@/components/mask-builder/UniversalNativeCockpitPage'
import { seg, useMaskRowCommands } from '@/components/mask-builder/runtime/useMaskRowCommands'

const SCREEN_ID = 'crm/klaerfall-inbox'

/** Klaerfall-Inbox: Zuordnen (Kundennummer) und Verwerfen; der Bearbeiter kommt serverseitig aus dem Token. */
export default function KlaerfallInboxPage(): JSX.Element {
  const handleAction = useMaskRowCommands({
    screenId: SCREEN_ID,
    commands: {
      assign: row => `/api/v1/crm/kim/capture-inbox/${seg(row.id)}/assign`,
      dismiss: row => `/api/v1/crm/kim/capture-inbox/${seg(row.id)}/dismiss`,
    },
    payload: key => {
      if (key === 'assign') {
        const kundenNr = window.prompt('Kundennummer fuer die Zuordnung:')?.trim()
        return kundenNr ? { kundenNr } : null
      }
      return window.confirm('Klaerfall wirklich verwerfen?') ? {} : null
    },
    reasonPrompt: false,
    successTitle: 'Klaerfall aktualisiert',
  })
  return (
    <UniversalNativeCockpitPage
      screenId={SCREEN_ID}
      testId="crm-klaerfall-inbox"
      permissions={['crm.capture_inbox.write']}
      onAction={(key, row) => { void handleAction(key, row) }}
    />
  )
}

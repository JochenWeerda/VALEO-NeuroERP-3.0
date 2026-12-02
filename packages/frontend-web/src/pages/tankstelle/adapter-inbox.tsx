import { UniversalNativeCockpitPage } from '@/components/mask-builder/UniversalNativeCockpitPage'
import { seg, useMaskRowCommands } from '@/components/mask-builder/runtime/useMaskRowCommands'
import { useToast } from '@/hooks/use-toast'

const SCREEN_ID = 'tankstelle/adapter-inbox'

export default function TankAdapterInboxPage(): JSX.Element {
  const { toast } = useToast()
  /** ``retry`` nimmt optional ein korrigiertes Payload; ungueltiges JSON bricht mit Hinweis ab. */
  function eingaben(actionKey: string): Record<string, unknown> | null {
    if (actionKey !== 'retry') return {}
    const corrected = window.prompt('Korrigiertes Payload als JSON (leer = unveraendert):')?.trim()
    if (!corrected) return {}
    try {
      return { corrected_payload: JSON.parse(corrected) as unknown }
    } catch {
      toast({ title: 'Ungueltiges JSON', description: 'Das korrigierte Payload ist kein JSON-Objekt.', variant: 'destructive' })
      return null
    }
  }
  const handleAction = useMaskRowCommands({
    screenId: SCREEN_ID,
    commands: {
      validate: row => `/api/v1/tank-adapter/intake/${seg(row.id)}/actions/validate`,
      process: row => `/api/v1/tank-adapter/intake/${seg(row.id)}/actions/process`,
      retry: row => `/api/v1/tank-adapter/intake/${seg(row.id)}/actions/retry`,
    },
    navigation: { open_source: row => `/tankstelle/adapter-inbox?focus=${seg(row.id)}` },
    payload: eingaben,
    reasonPrompt: 'Grund (Audit):',
    successTitle: 'Tankanlagen-Eingang aktualisiert',
  })
  return <UniversalNativeCockpitPage screenId={SCREEN_ID} testId="tank-adapter-inbox" permissions={['tank.adapter.write']}
    onAction={(key, row) => { void handleAction(key, row) }} />
}

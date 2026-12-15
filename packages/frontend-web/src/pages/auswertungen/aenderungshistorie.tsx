import { UniversalNativeCockpitPage } from '@/components/mask-builder/UniversalNativeCockpitPage'
import { apiClient } from '@/lib/api-client'
import { useToast } from '@/hooks/use-toast'

const SCREEN_ID = 'auswertungen/aenderungshistorie'

export default function AenderungshistoriePage(): JSX.Element {
  const { toast } = useToast()

  async function handleAction(actionKey: string): Promise<void> {
    if (actionKey !== 'validate_chain') return
    try {
      const { data } = await apiClient.get<{ valid: boolean; checked: number }>('/api/v1/audit/trail/validate')
      toast({
        title: data.valid ? 'Audit-Kette gueltig' : 'Audit-Kette fehlerhaft',
        description: `${data.checked} Eintraege geprueft.`,
        variant: data.valid ? 'default' : 'destructive',
      })
    } catch (error) {
      toast({ title: 'Pruefung fehlgeschlagen', description: error instanceof Error ? error.message : 'Unbekannter Fehler', variant: 'destructive' })
    }
  }

  return (
    <UniversalNativeCockpitPage
      screenId={SCREEN_ID}
      testId="aenderungshistorie"
      permissions={['audit.read']}
      onAction={handleAction}
    />
  )
}

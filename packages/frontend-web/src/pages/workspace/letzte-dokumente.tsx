import { useRef } from 'react'
import { useQueryClient } from '@tanstack/react-query'
import { UniversalNativeCockpitPage } from '@/components/mask-builder/UniversalNativeCockpitPage'
import { apiClient } from '@/lib/api-client'
import { useToast } from '@/hooks/use-toast'

const SCREEN_ID = 'workspace/letzte-dokumente'

export default function LetzteDokumentePage(): JSX.Element {
  const { toast } = useToast()
  const queryClient = useQueryClient()
  const laufend = useRef(new Set<string>())

  async function handleAction(actionKey: string, row: Record<string, unknown>): Promise<void> {
    if (actionKey === 'open') {
      const route = String(row.route ?? '')
      if (route.startsWith('/') && !route.startsWith('//')) window.location.assign(route)
      return
    }
    if (actionKey !== 'remove') return
    const id = String(row.id ?? '')
    if (!id || laufend.current.has(id)) return
    laufend.current.add(id)
    try {
      // Derselbe Weg wie in der ScreenDefinition (DELETE /recent-documents/{id}), den auch die CLI ruft.
      await apiClient.delete(`/api/v1/recent-documents/${encodeURIComponent(id)}`)
      await queryClient.invalidateQueries({ predicate: query => query.queryKey[0] === SCREEN_ID || query.queryKey[1] === SCREEN_ID })
      toast({ title: 'Eintrag entfernt', description: 'Das Dokument wurde nur aus Ihrer persoenlichen Historie entfernt.' })
    } catch (error) {
      toast({ title: 'Entfernen fehlgeschlagen', description: error instanceof Error ? error.message : 'Unbekannter Fehler', variant: 'destructive' })
    } finally {
      laufend.current.delete(id)
    }
  }

  return (
    <UniversalNativeCockpitPage
      screenId={SCREEN_ID}
      testId="letzte-dokumente"
      permissions={['workspace.recent-documents.read']}
      onAction={(key, row) => { void handleAction(key, row) }}
    />
  )
}

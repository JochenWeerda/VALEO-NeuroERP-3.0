import { useRef } from 'react'
import { useQueryClient } from '@tanstack/react-query'
import { UniversalNativeCockpitPage } from '@/components/mask-builder/UniversalNativeCockpitPage'
import { apiClient } from '@/lib/api-client'
import { seg, useMaskRowCommands } from '@/components/mask-builder/runtime/useMaskRowCommands'
import { useToast } from '@/hooks/use-toast'

const SCREEN_ID = 'lager/inventur-nebenlaeufe'

export default function InventurNebenlaeufePage(): JSX.Element {
  const queryClient = useQueryClient()
  const { toast } = useToast()
  const createKeys = useRef(new Map<string, string>())
  // Statuswechsel ueber die Maskenkommandos, die auch CLI und MCP rufen (Begruendung, Wiederholungsschutz je Zeile).
  const statuswechsel = useMaskRowCommands({
    screenId: SCREEN_ID,
    commands: Object.fromEntries((['review', 'approve', 'apply'] as const).map(key =>
      [key, (row: Record<string, unknown>) => `/api/v1/inventory/auxiliary/batches/${seg(row.id)}/actions/${key}`])),
    reasonPrompt: 'Grund fuer den Statuswechsel (Audit):',
    successTitle: 'Inventur-Nebenlauf aktualisiert',
  })

  async function handleAction(actionKey: string, row: Record<string, unknown>): Promise<void> {
    if (actionKey === 'open_source') {
      const route = String(row.source_route ?? '')
      if (route.startsWith('/')) window.location.assign(route)
      return
    }
    if (actionKey === 'print') {
      window.print()
      return
    }
    const batchType = actionKey === 'create_count_sheet' ? 'count_sheet'
      : actionKey === 'create_control' ? 'control_run'
        : actionKey === 'create_valuation' ? 'preliminary_valuation'
          : actionKey === 'create_opening' ? 'opening_balance' : undefined
    if (batchType) {
      const countId = window.prompt('Inventur-ID:')?.trim()
      if (!countId) return
      const reason = window.prompt('Grund / Zweck (Audit):')?.trim()
      if (!reason || reason.length < 5 || reason.length > 500) return
      try {
        let confirmation: { title: string; description?: string } = { title: 'Inventur-Nebenlauf erzeugt' }
        let revision: string | undefined
        if (batchType === 'count_sheet') {
          const { data } = await apiClient.get<{ inventory_count_id: string; revision: string }>(
            `/api/v1/inventory/auxiliary/counts/${encodeURIComponent(countId)}/count-sheet-snapshot`,
          )
          if (data.inventory_count_id !== countId || !/^[a-f0-9]{64}$/.test(data.revision)) {
            throw new Error('Der Inventurstand ist ungültig. Bitte erneut laden.')
          }
          revision = data.revision
        }
        if (batchType === 'opening_balance') {
          const { data } = await apiClient.post<{ id?: string }>('/api/v1/inventory/auxiliary/batches', {
            inventory_count_id: countId, batch_type: batchType, reason,
          })
          if (!data?.id) throw new Error('Bestandsvortrag wurde nicht bestätigt.')
        } else {
          const intent = JSON.stringify([actionKey, countId, revision, reason])
          const key = createKeys.current.get(intent) ?? crypto.randomUUID()
          createKeys.current.set(intent, key)
          const response = await apiClient.post<{ success: boolean; error?: string; actionKey?: string; mode?: string
            affectedIds?: string[]; summary?: string }>(
            `/api/v1/inventory/auxiliary/actions/${actionKey}`, {
              inventory_count_id: countId, ...(revision ? { expected_revision: revision } : {}),
              _auditReason: reason, _idempotencyKey: key,
            },
          )
          if (response.data?.success !== true) throw new Error(response.data?.error || 'Inventur-Nebenlauf abgelehnt.')
          if (batchType === 'count_sheet') {
            const { actionKey: confirmedAction, mode, affectedIds, summary } = response.data
            if (confirmedAction !== actionKey || mode !== 'execute' || !Array.isArray(affectedIds)
              || affectedIds.length !== 1 || typeof affectedIds[0] !== 'string' || !affectedIds[0].trim()) {
              throw new Error('Zählliste nicht eindeutig bestätigt. Bitte den Nebenlauf prüfen.')
            }
            confirmation = {
              title: summary === 'Zaehlliste bereits erzeugt' ? 'Zählliste bereits vorhanden'
                : summary === 'Zaehlliste erzeugt' ? 'Zählliste erzeugt' : 'Zählliste bestätigt',
              description: `Zähllisten-ID: ${affectedIds[0]}`,
            }
          }
          createKeys.current.delete(intent)
        }
        await queryClient.invalidateQueries({ queryKey: [SCREEN_ID] })
        toast(confirmation)
      } catch (error) {
        toast({ title: batchType === 'count_sheet' ? 'Zählliste nicht bestätigt' : 'Erzeugung fehlgeschlagen', description: error instanceof Error ? error.message : 'Unbekannter Fehler', variant: 'destructive' })
      }
      return
    }
    await statuswechsel(actionKey, row)
  }

  return <UniversalNativeCockpitPage screenId={SCREEN_ID} testId="inventur-nebenlaeufe"
    permissions={['inventory.aux.write']} onAction={handleAction} />
}

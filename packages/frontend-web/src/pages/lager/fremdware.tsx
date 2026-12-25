import { useState } from 'react'
import { Plus } from 'lucide-react'
import { Button } from '@/components/ui/button'
import { UniversalNativeCockpitPage } from '@/components/mask-builder/UniversalNativeCockpitPage'
import { EmpfangsscheinDialog } from '@/pages/lager/empfangsschein-dialog'
import { seg, useMaskRowCommands } from '@/components/mask-builder/runtime/useMaskRowCommands'

const SCREEN_ID = 'lager/fremdware'

/** Eingaben der Maskenkommandos (Ziellager bzw. Restmenge); ``null`` bricht ab. */
function eingaben(actionKey: string, row: Record<string, unknown>): Record<string, unknown> | null {
  if (actionKey === 'transfer') {
    const warehouseId = window.prompt('Ziellager:', String(row.warehouse_id ?? ''))?.trim()
    if (!warehouseId) return null
    const location = window.prompt('Lagerort:', String(row.lagerort ?? ''))
    if (location === null) return null
    return { warehouse_id: warehouseId, location: location.trim() || null }
  }
  if (actionKey === 'complete') {
    const remaining = window.prompt('Restmenge nach Auslagerung:', '0')?.trim()
    const quantity = Number(remaining)
    if (remaining == null || remaining === '' || !Number.isFinite(quantity) || quantity < 0) return null
    return { remaining_quantity: quantity }
  }
  return {}
}

export default function FremdwarePage(): JSX.Element {
  const [erfassen, setErfassen] = useState(false)
  const handleAction = useMaskRowCommands({
    screenId: SCREEN_ID,
    commands: {
      transfer: row => `/api/v1/foreign-goods/${seg(row.id)}/actions/transfer`,
      complete: row => `/api/v1/foreign-goods/${seg(row.id)}/actions/complete`,
    },
    navigation: { open_source: row => row.source_route },
    local: { print: () => { window.print() } },
    payload: eingaben,
    reasonPrompt: 'Grund (Audit):',
    successTitle: 'Fremdware aktualisiert',
  })
  return (
    <>
      <div className="flex justify-end px-4 pt-3 md:px-8">
        <Button type="button" onClick={() => setErfassen(true)} data-testid="empfangsschein-erfassen">
          <Plus className="mr-1 h-4 w-4" aria-hidden="true" />Empfangsschein erfassen
        </Button>
      </div>
      <UniversalNativeCockpitPage
        screenId={SCREEN_ID}
        testId="fremdware"
        permissions={['inventory.foreign-goods.write']}
        onAction={(key, row) => { void handleAction(key, row) }}
      />
      {/* Nur offen einhaengen: die Lagerabfrage des Dialogs laeuft erst, wenn erfasst wird. */}
      {erfassen && <EmpfangsscheinDialog open screenId={SCREEN_ID} onClose={() => setErfassen(false)} />}
    </>
  )
}
